"""
Tests for Cloudflare R2 S3-Compatible Attachment Storage (R2S3StorageService)
and its integration with Attachment API permissions, streaming downloads, and deletion.
"""

import io
import pytest
from unittest.mock import patch
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.common.storage import R2S3StorageService, LocalFileSystemStorageService, MAX_FILE_SIZE_BYTES
from apps.issues.models import Attachment
from apps.issues.services import attachment_service
from apps.issues.services.attachment_service import create_storage_backend
from apps.issues.services.issue_service import IssueService
from apps.projects.models import ProjectRole
from apps.projects.services import ProjectService
from django.contrib.auth import get_user_model

User = get_user_model()


class FakeClientError(Exception):
    """Mimics botocore.exceptions.ClientError for 404/NoSuchKey responses."""

    def __init__(self, code='NoSuchKey', http_status=404):
        super().__init__(f"{code} ({http_status})")
        self.response = {
            'Error': {'Code': code},
            'ResponseMetadata': {'HTTPStatusCode': http_status},
        }


class FakeStreamingBody:
    """Mimics botocore.response.StreamingBody for FileResponse streaming."""

    def __init__(self, data: bytes):
        self._buffer = io.BytesIO(data)
        self.closed = False

    def read(self, amt=None):
        return self._buffer.read(amt)

    def close(self):
        self.closed = True
        self._buffer.close()


class InMemoryR2Client:
    """In-memory S3 client mock capturing ACLs, keys, and binary payloads."""

    def __init__(self):
        self.objects = {}
        self.put_calls = []
        self.delete_calls = []

    def put_object(self, **kwargs):
        self.put_calls.append(kwargs)
        bucket = kwargs['Bucket']
        key = kwargs['Key']
        self.objects[(bucket, key)] = kwargs['Body']
        return {'ETag': '"fake-etag"'}

    def get_object(self, **kwargs):
        bucket = kwargs['Bucket']
        key = kwargs['Key']
        if (bucket, key) not in self.objects:
            raise FakeClientError('NoSuchKey', 404)
        return {'Body': FakeStreamingBody(self.objects[(bucket, key)])}

    def delete_object(self, **kwargs):
        self.delete_calls.append(kwargs)
        bucket = kwargs['Bucket']
        key = kwargs['Key']
        self.objects.pop((bucket, key), None)
        return {}


def auth_client(user):
    client = APIClient()
    refresh = RefreshToken.for_user(user)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {str(refresh.access_token)}")
    return client


@pytest.fixture
def r2_storage():
    fake_client = InMemoryR2Client()
    storage = R2S3StorageService(
        bucket_name='bugtrack-private-attachments',
        endpoint_url='https://example-account.r2.cloudflarestorage.com',
        access_key_id='fake-access-key',
        secret_access_key='fake-secret-key',
        client=fake_client,
    )
    with patch.object(attachment_service, '_storage', storage):
        yield storage, fake_client


@pytest.fixture
def r2_project_setup(db):
    admin = User.objects.create_user(email='r2_admin@example.com', username='r2_admin', password='Password123!')
    dev = User.objects.create_user(email='r2_dev@example.com', username='r2_dev', password='Password123!')
    reporter = User.objects.create_user(email='r2_rep@example.com', username='r2_rep', password='Password123!')
    outsider = User.objects.create_user(email='r2_out@example.com', username='r2_out', password='Password123!')

    project = ProjectService.create_project('R2 Storage Suite', 'RTOO', 'Testing R2', admin)
    ProjectService.add_member(project, dev, ProjectRole.DEVELOPER)
    ProjectService.add_member(project, reporter, ProjectRole.REPORTER)
    issue = IssueService.create_issue(
        project=project,
        reporter=reporter,
        validated_data={'title': 'R2 Attachment Issue', 'description': 'Verify R2 storage operations.'},
    )
    return {
        'admin': admin,
        'dev': dev,
        'reporter': reporter,
        'outsider': outsider,
        'project': project,
        'issue': issue,
    }


@pytest.mark.django_db(transaction=True)
class TestR2AttachmentStorage:

    def test_factory_selects_local_or_r2_and_validates_config(self, settings, tmp_path):
        settings.ATTACHMENT_STORAGE_BACKEND = 'local'
        settings.PROTECTED_ATTACHMENTS_ROOT = tmp_path / 'local_root'
        assert isinstance(create_storage_backend(), LocalFileSystemStorageService)

        settings.ATTACHMENT_STORAGE_BACKEND = 'r2'
        settings.R2_BUCKET_NAME = ''
        settings.R2_ENDPOINT_URL = ''
        settings.R2_ACCESS_KEY_ID = ''
        settings.R2_SECRET_ACCESS_KEY = ''
        with pytest.raises(ImproperlyConfigured):
            create_storage_backend()

    def test_r2_upload_private_uuid_key_and_no_credential_exposure(self, r2_storage, r2_project_setup):
        storage, fake_client = r2_storage
        project = r2_project_setup['project']
        issue = r2_project_setup['issue']
        reporter = r2_project_setup['reporter']

        client = auth_client(reporter)
        png_bytes = b'\x89PNG\r\n\x1a\nr2-image-payload'
        uploaded = SimpleUploadedFile('diagnostic.png', png_bytes, content_type='image/png')

        url = f'/api/v1/projects/{project.id}/issues/{issue.id}/attachments/'
        response = client.post(url, {'file': uploaded}, format='multipart')

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data['original_filename'] == 'diagnostic.png'
        assert 'file_path' not in response.data
        assert 'bugtrack-private-attachments' not in str(response.data)

        # Verify object stored privately in R2 under UUID key
        assert len(fake_client.put_calls) == 1
        put_call = fake_client.put_calls[0]
        assert put_call['Bucket'] == 'bugtrack-private-attachments'
        assert 'ACL' not in put_call  # Must never set public-read ACL
        assert put_call['Key'].startswith(f'{project.id}/')
        assert put_call['Key'].endswith('.png')
        assert put_call['Body'] == png_bytes

    def test_r2_upload_enforces_validation_and_10mb_limit(self, r2_storage, r2_project_setup):
        _, fake_client = r2_storage
        project = r2_project_setup['project']
        issue = r2_project_setup['issue']
        client = auth_client(r2_project_setup['reporter'])
        url = f'/api/v1/projects/{project.id}/issues/{issue.id}/attachments/'

        # Forged executable renamed as PNG
        forged = SimpleUploadedFile('evil.png', b'MZ\x90\x00fake-exe', content_type='image/png')
        res_forged = client.post(url, {'file': forged}, format='multipart')
        assert res_forged.status_code == status.HTTP_400_BAD_REQUEST
        assert len(fake_client.put_calls) == 0

        # Oversized (> 10 MB)
        oversized = SimpleUploadedFile('huge.txt', b'a' * (MAX_FILE_SIZE_BYTES + 1), content_type='text/plain')
        res_big = client.post(url, {'file': oversized}, format='multipart')
        assert res_big.status_code == status.HTTP_400_BAD_REQUEST
        assert len(fake_client.put_calls) == 0

    def test_r2_authenticated_streaming_download_and_permissions(self, r2_storage, r2_project_setup):
        project = r2_project_setup['project']
        issue = r2_project_setup['issue']
        reporter = r2_project_setup['reporter']
        dev = r2_project_setup['dev']
        outsider = r2_project_setup['outsider']

        payload = b'Line 1: Crash dump\nLine 2: Trace\n'
        att = Attachment.objects.create(
            issue=issue,
            uploader=reporter,
            original_filename='trace"log.txt',
            file_path=attachment_service._get_storage().save(
                SimpleUploadedFile('trace"log.txt', payload, content_type='text/plain'),
                subfolder=str(project.id),
            ),
            file_type='text/plain',
            file_size_bytes=len(payload),
        )

        dl_url = f'/api/v1/projects/{project.id}/issues/{issue.id}/attachments/{att.id}/download/'

        # Authorized member downloads streamed bytes
        res_dev = auth_client(dev).get(dl_url)
        assert res_dev.status_code == status.HTTP_200_OK
        assert b''.join(res_dev.streaming_content) == payload
        assert 'filename="tracelog.txt"' in res_dev['Content-Disposition']

        # Non-member rejected with 404
        res_out = auth_client(outsider).get(dl_url)
        assert res_out.status_code == status.HTTP_404_NOT_FOUND

        # Missing object in R2 returns 404
        _, fake_client = r2_storage
        fake_client.objects.clear()
        res_missing = auth_client(dev).get(dl_url)
        assert res_missing.status_code == status.HTTP_404_NOT_FOUND

    def test_r2_deletion_rbac_and_on_commit_cleanup(self, r2_storage, r2_project_setup):
        _, fake_client = r2_storage
        project = r2_project_setup['project']
        issue = r2_project_setup['issue']
        reporter = r2_project_setup['reporter']
        dev = r2_project_setup['dev']
        admin = r2_project_setup['admin']

        uploaded = SimpleUploadedFile('notes.txt', b'important log data', content_type='text/plain')
        upload_url = f'/api/v1/projects/{project.id}/issues/{issue.id}/attachments/'
        create_res = auth_client(reporter).post(upload_url, {'file': uploaded}, format='multipart')
        assert create_res.status_code == status.HTTP_201_CREATED
        att_id = create_res.data['id']
        att = Attachment.objects.get(pk=att_id)
        obj_key = att.file_path

        del_url = f'/api/v1/projects/{project.id}/issues/{issue.id}/attachments/{att_id}/'

        # Non-uploader developer cannot delete
        res_dev_del = auth_client(dev).delete(del_url)
        assert res_dev_del.status_code == status.HTTP_403_FORBIDDEN
        assert ('bugtrack-private-attachments', obj_key) in fake_client.objects

        # Project admin can delete and object is removed from R2 on commit
        res_admin_del = auth_client(admin).delete(del_url)
        assert res_admin_del.status_code == status.HTTP_204_NO_CONTENT
        assert ('bugtrack-private-attachments', obj_key) not in fake_client.objects
        assert any(call['Key'] == obj_key for call in fake_client.delete_calls)

    def test_r2_rejects_path_traversal_keys(self, r2_storage):
        storage, _ = r2_storage
        with pytest.raises(FileNotFoundError):
            storage.open_file('../../etc/passwd')
