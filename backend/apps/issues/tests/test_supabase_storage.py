"""
Tests for Supabase Storage (S3-compatible) attachment backend integration.

All S3 operations are mocked in-memory; no real Supabase credentials or network
requests are required.
"""

import io
import re
from unittest.mock import patch

from botocore.config import Config
from botocore.exceptions import ClientError
from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction
from django.test import TransactionTestCase, override_settings
from rest_framework import status
from rest_framework.test import APIClient

from apps.common.storage import (
    LocalFileSystemStorageService,
    MAX_FILE_SIZE_BYTES,
    SupabaseS3StorageService,
)
from apps.issues.models import Attachment, Issue
from apps.issues.services import attachment_service
from apps.projects.models import Project, ProjectMembership, ProjectRole

User = get_user_model()

VALID_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n"
    b"\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
    b"\x00\x00\x00\x0cIDATx\x9cc`\x00\x00\x00\x02\x00\x01\xe2!\xbc3"
    b"\x00\x00\x00\x00IEND\xaeB`\x82"
)


class FakeStreamingBody(io.BytesIO):
    """Minimal botocore StreamingBody replacement supporting chunked reads and close."""

    def read(self, amt=None):
        return super().read(amt)


class InMemoryS3Client:
    """Thread-safe-enough in-memory double for the subset of boto3 S3 calls used."""

    def __init__(self):
        self.objects = {}
        self.put_calls = []
        self.get_calls = []
        self.delete_calls = []

    def put_object(self, **kwargs):
        self.put_calls.append(kwargs)
        bucket = kwargs["Bucket"]
        key = kwargs["Key"]
        body = kwargs["Body"]
        data = body.read() if hasattr(body, "read") else bytes(body)
        self.objects[(bucket, key)] = {
            "data": data,
            "content_type": kwargs.get("ContentType"),
        }
        return {"ETag": '"fake-etag"'}

    def get_object(self, **kwargs):
        self.get_calls.append(kwargs)
        bucket = kwargs["Bucket"]
        key = kwargs["Key"]
        entry = self.objects.get((bucket, key))
        if entry is None:
            raise ClientError(
                {
                    "Error": {
                        "Code": "NoSuchKey",
                        "Message": "The specified key does not exist.",
                    }
                },
                "GetObject",
            )
        return {"Body": FakeStreamingBody(entry["data"])}

    def delete_object(self, **kwargs):
        self.delete_calls.append(kwargs)
        bucket = kwargs["Bucket"]
        key = kwargs["Key"]
        self.objects.pop((bucket, key), None)
        return {}


class SupabaseStorageConfigurationTests(TransactionTestCase):
    """Verify boto3 client construction, settings validation, and storage factory."""

    @override_settings(
        ATTACHMENT_STORAGE_BACKEND="supabase_s3",
        SUPABASE_S3_BUCKET_NAME="bugtrack-ai-attachments",
        SUPABASE_S3_ENDPOINT_URL="https://exampleproj.supabase.co/storage/v1/s3",
        SUPABASE_S3_REGION="us-east-1",
        SUPABASE_S3_ACCESS_KEY_ID="test-access-key",
        SUPABASE_S3_SECRET_ACCESS_KEY="test-secret-key",
    )
    def test_boto3_client_configured_with_s3v4_and_path_addressing(self):
        with patch("boto3.client") as mock_boto_client:
            service = attachment_service.create_storage_backend()

        self.assertIsInstance(service, SupabaseS3StorageService)
        mock_boto_client.assert_called_once()
        args, kwargs = mock_boto_client.call_args
        self.assertEqual(args, ("s3",))
        self.assertEqual(
            kwargs["endpoint_url"],
            "https://exampleproj.supabase.co/storage/v1/s3",
        )
        self.assertEqual(kwargs["region_name"], "us-east-1")
        self.assertEqual(kwargs["aws_access_key_id"], "test-access-key")
        self.assertEqual(kwargs["aws_secret_access_key"], "test-secret-key")
        config = kwargs["config"]
        self.assertIsInstance(config, Config)
        self.assertEqual(config.signature_version, "s3v4")
        self.assertEqual(config.s3, {"addressing_style": "path"})

    @override_settings(ATTACHMENT_STORAGE_BACKEND="local")
    def test_factory_returns_local_storage_by_default(self):
        service = attachment_service.create_storage_backend()
        self.assertIsInstance(service, LocalFileSystemStorageService)

    @override_settings(ATTACHMENT_STORAGE_BACKEND="r2")
    def test_factory_rejects_unsupported_backend(self):
        with self.assertRaises(ImproperlyConfigured):
            attachment_service.create_storage_backend()

    @override_settings(
        ATTACHMENT_STORAGE_BACKEND="supabase_s3",
        SUPABASE_S3_BUCKET_NAME="bugtrack-ai-attachments",
        SUPABASE_S3_ENDPOINT_URL="",
        SUPABASE_S3_REGION="us-east-1",
        SUPABASE_S3_ACCESS_KEY_ID="test-access-key",
        SUPABASE_S3_SECRET_ACCESS_KEY="test-secret-key",
    )
    def test_missing_supabase_endpoint_raises_improperly_configured(self):
        with self.assertRaises(ImproperlyConfigured):
            SupabaseS3StorageService()

    @override_settings(
        ATTACHMENT_STORAGE_BACKEND="supabase_s3",
        SUPABASE_S3_BUCKET_NAME="",
        SUPABASE_S3_ENDPOINT_URL="https://exampleproj.supabase.co/storage/v1/s3",
        SUPABASE_S3_REGION="us-east-1",
        SUPABASE_S3_ACCESS_KEY_ID="test-access-key",
        SUPABASE_S3_SECRET_ACCESS_KEY="test-secret-key",
    )
    def test_missing_supabase_bucket_raises_improperly_configured(self):
        with self.assertRaises(ImproperlyConfigured):
            SupabaseS3StorageService()


class SupabaseStorageIntegrationTests(TransactionTestCase):
    """End-to-end attachment API tests backed by mocked Supabase S3 storage."""

    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(
            email="admin-supa@example.com",
            username="admin_supa",
            password="StrongPassword123!",
        )
        self.developer = User.objects.create_user(
            email="dev-supa@example.com",
            username="dev_supa",
            password="StrongPassword123!",
        )
        self.reporter = User.objects.create_user(
            email="rep-supa@example.com",
            username="rep_supa",
            password="StrongPassword123!",
        )
        self.outsider = User.objects.create_user(
            email="outsider-supa@example.com",
            username="outsider_supa",
            password="StrongPassword123!",
        )
        self.project = Project.objects.create(
            key="SUPA",
            name="Supabase Storage Project",
            created_by=self.admin,
        )
        ProjectMembership.objects.create(
            project=self.project, user=self.admin, role=ProjectRole.ADMIN
        )
        ProjectMembership.objects.create(
            project=self.project, user=self.developer, role=ProjectRole.DEVELOPER
        )
        ProjectMembership.objects.create(
            project=self.project, user=self.reporter, role=ProjectRole.REPORTER
        )
        self.issue = Issue.objects.create(
            issue_key="SUPA-1",
            title="Attachment upload bug",
            description="Testing private S3 attachment flow",
            project=self.project,
            reporter=self.reporter,
        )

        self.fake_s3 = InMemoryS3Client()
        self.storage = SupabaseS3StorageService(
            bucket_name="bugtrack-ai-attachments",
            endpoint_url="https://exampleproj.supabase.co/storage/v1/s3",
            region_name="us-east-1",
            access_key_id="fake-access",
            secret_access_key="fake-secret",
            client=self.fake_s3,
        )
        self.list_url = f"/api/v1/projects/{self.project.id}/issues/{self.issue.id}/attachments/"

    def test_private_upload_uuid_key_and_no_public_acl_or_path_leak(self):
        self.client.force_authenticate(user=self.reporter)
        upload = SimpleUploadedFile(
            "screenshot.png",
            VALID_PNG_BYTES,
            content_type="image/png",
        )

        with patch.object(attachment_service, "_storage", self.storage):
            response = self.client.post(
                self.list_url,
                {"file": upload},
                format="multipart",
            )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.json()
        self.assertEqual(data["original_filename"], "screenshot.png")
        self.assertNotIn("file_path", data)
        self.assertNotIn("bugtrack-ai-attachments", str(data))
        self.assertNotIn("fake-secret", str(data))

        self.assertEqual(len(self.fake_s3.put_calls), 1)
        put_kwargs = self.fake_s3.put_calls[0]
        self.assertEqual(put_kwargs["Bucket"], "bugtrack-ai-attachments")
        self.assertNotIn("ACL", put_kwargs)
        key = put_kwargs["Key"]
        self.assertRegex(
            key,
            rf"^{self.project.id}/[0-9a-f]{{32}}\.png$",
        )

        attachment = Attachment.objects.get(id=data["id"])
        self.assertEqual(attachment.file_path, key)

    def test_rejects_oversized_and_forged_executable_uploads_without_s3_writes(self):
        self.client.force_authenticate(user=self.developer)

        oversized = SimpleUploadedFile(
            "too-large.txt",
            b"a" * (MAX_FILE_SIZE_BYTES + 1),
            content_type="text/plain",
        )
        forged_exe = SimpleUploadedFile(
            "evil.png",
            b"MZ\x90\x00\x03\x00\x00\x00",
            content_type="image/png",
        )

        with patch.object(attachment_service, "_storage", self.storage):
            r_oversized = self.client.post(
                self.list_url, {"file": oversized}, format="multipart"
            )
            r_exe = self.client.post(
                self.list_url, {"file": forged_exe}, format="multipart"
            )

        self.assertEqual(r_oversized.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(r_exe.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(len(self.fake_s3.put_calls), 0)
        self.assertEqual(Attachment.objects.count(), 0)

    def test_authenticated_streaming_download_permissions_and_missing_object(self):
        self.client.force_authenticate(user=self.reporter)
        upload = SimpleUploadedFile(
            "evidence.png",
            VALID_PNG_BYTES,
            content_type="image/png",
        )
        with patch.object(attachment_service, "_storage", self.storage):
            upload_res = self.client.post(
                self.list_url, {"file": upload}, format="multipart"
            )
            self.assertEqual(upload_res.status_code, status.HTTP_201_CREATED)
            attachment_id = upload_res.json()["id"]
            download_url = f"{self.list_url}{attachment_id}/download/"

            # Project member downloads streamed file
            self.client.force_authenticate(user=self.developer)
            dl_res = self.client.get(download_url)
            self.assertEqual(dl_res.status_code, status.HTTP_200_OK)
            streamed = b"".join(dl_res.streaming_content)
            self.assertEqual(streamed, VALID_PNG_BYTES)
            self.assertIn("attachment;", dl_res["Content-Disposition"])
            self.assertIn("evidence.png", dl_res["Content-Disposition"])

            # Non-member cannot download
            self.client.force_authenticate(user=self.outsider)
            outsider_res = self.client.get(download_url)
            self.assertEqual(outsider_res.status_code, status.HTTP_404_NOT_FOUND)

            # Unauthenticated user rejected
            self.client.force_authenticate(user=None)
            anon_res = self.client.get(download_url)
            self.assertEqual(anon_res.status_code, status.HTTP_401_UNAUTHORIZED)

            # Missing object in S3 returns 404 safely
            attachment = Attachment.objects.get(id=attachment_id)
            self.fake_s3.objects.pop(
                ("bugtrack-ai-attachments", attachment.file_path), None
            )
            self.client.force_authenticate(user=self.admin)
            missing_res = self.client.get(download_url)
            self.assertEqual(missing_res.status_code, status.HTTP_404_NOT_FOUND)

    def test_deletion_rbac_commits_and_removes_s3_object(self):
        self.client.force_authenticate(user=self.reporter)
        upload = SimpleUploadedFile(
            "report.png",
            VALID_PNG_BYTES,
            content_type="image/png",
        )
        with patch.object(attachment_service, "_storage", self.storage):
            upload_res = self.client.post(
                self.list_url, {"file": upload}, format="multipart"
            )
            attachment_id = upload_res.json()["id"]
            attachment = Attachment.objects.get(id=attachment_id)
            detail_url = f"{self.list_url}{attachment_id}/"

            # Non-uploader developer cannot delete
            self.client.force_authenticate(user=self.developer)
            forbidden_res = self.client.delete(detail_url)
            self.assertEqual(forbidden_res.status_code, status.HTTP_403_FORBIDDEN)
            self.assertIn(
                ("bugtrack-ai-attachments", attachment.file_path),
                self.fake_s3.objects,
            )

            # Non-member outsider gets 404
            self.client.force_authenticate(user=self.outsider)
            outsider_res = self.client.delete(detail_url)
            self.assertEqual(outsider_res.status_code, status.HTTP_404_NOT_FOUND)

            # Admin delete commits and removes S3 object via on_commit
            self.client.force_authenticate(user=self.admin)
            delete_res = self.client.delete(detail_url)
            self.assertEqual(delete_res.status_code, status.HTTP_204_NO_CONTENT)
            self.assertNotIn(
                ("bugtrack-ai-attachments", attachment.file_path),
                self.fake_s3.objects,
            )
            self.assertEqual(Attachment.objects.filter(id=attachment_id).count(), 0)

    def test_deletion_rollback_preserves_s3_object(self):
        self.client.force_authenticate(user=self.reporter)
        upload = SimpleUploadedFile(
            "rollback-report.png",
            VALID_PNG_BYTES,
            content_type="image/png",
        )
        with patch.object(attachment_service, "_storage", self.storage):
            upload_res = self.client.post(
                self.list_url, {"file": upload}, format="multipart"
            )
            attachment_id = upload_res.json()["id"]
            attachment = Attachment.objects.get(id=attachment_id)

            try:
                with transaction.atomic():
                    attachment_service.AttachmentService.delete_attachment(
                        attachment=attachment,
                        actor=self.admin,
                        project=self.project,
                    )
                    raise RuntimeError("Simulated DB error")
            except RuntimeError:
                pass

            self.assertTrue(Attachment.objects.filter(id=attachment_id).exists())
            self.assertIn(
                ("bugtrack-ai-attachments", attachment.file_path),
                self.fake_s3.objects,
            )

    def test_traversal_object_keys_rejected(self):
        unsafe_keys = [
            "",
            "../secret.txt",
            "proj/../../secret.txt",
            "/etc/passwd",
            "\\windows\\system32\\cmd.exe",
            "proj/..",
        ]
        for key in unsafe_keys:
            with self.assertRaises(FileNotFoundError):
                self.storage._normalize_key(key)
            with self.assertRaises(FileNotFoundError):
                self.storage.open_file(key)
            self.assertFalse(self.storage.delete(key))
        self.assertEqual(len(self.fake_s3.get_calls), 0)
        self.assertEqual(len(self.fake_s3.delete_calls), 0)
