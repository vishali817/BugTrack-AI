"""
Integration tests for Issue Attachments API, Secure Storage, and Physical File Lifecycle.

Covers:
  - Attachment upload (MIME validation, size limits, original filename preservation, file_path protection)
  - Attachment metadata retrieval & listing
  - Secure file download (authorized streaming, Content-Disposition, non-member 404)
  - Ownership & ADMIN deletion RBAC
  - Physical file cleanup on single attachment deletion
  - Physical file cleanup on issue cascade deletion
  - Physical file cleanup on project cascade deletion
  - Rollback safety (no orphaned files on upload failure, no premature deletion on delete failure)
  - Storage deletion graceful fallback
  - Cross-project isolation
"""

import io
import os
import pytest
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.common.storage import LocalFileSystemStorageService, MAX_FILE_SIZE_BYTES
from apps.issues.models import Issue, Attachment, IssueHistory, HistoryEventType
from apps.issues.services import attachment_service
from apps.issues.services.attachment_service import AttachmentService, _safe_delete
from apps.issues.services.issue_service import IssueService
from apps.projects.models import Project, ProjectRole
from apps.projects.services import ProjectService

User = get_user_model()


# ---------------------------------------------------------------------------
# Fixtures & Helpers
# ---------------------------------------------------------------------------

def make_user(email, username, password="TestPass123!"):
    return User.objects.create_user(email=email, username=username, password=password)


def auth_client(user):
    client = APIClient()
    refresh = RefreshToken.for_user(user)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {str(refresh.access_token)}")
    return client


@pytest.fixture
def temp_storage(tmp_path, settings):
    """Provides isolated local storage for attachment tests."""
    storage_root = tmp_path / "protected_attachments"
    storage_root.mkdir(parents=True, exist_ok=True)
    settings.PROTECTED_ATTACHMENTS_ROOT = storage_root
    storage_instance = LocalFileSystemStorageService(base_root=str(storage_root))

    with patch.object(attachment_service, "_storage", storage_instance):
        yield storage_instance


@pytest.fixture
def admin_user(db):
    return make_user("admin_att@example.com", "admin_att")


@pytest.fixture
def dev_user(db):
    return make_user("dev_att@example.com", "dev_att")


@pytest.fixture
def reporter_user(db):
    return make_user("reporter_att@example.com", "reporter_att")


@pytest.fixture
def outsider_user(db):
    return make_user("outsider_att@example.com", "outsider_att")


@pytest.fixture
def project(db, admin_user, dev_user, reporter_user):
    proj = ProjectService.create_project(
        name="Attachment Tracker",
        key="ATT",
        description="Testing attachments",
        creator=admin_user,
    )
    ProjectService.add_member(proj, dev_user, ProjectRole.DEVELOPER)
    ProjectService.add_member(proj, reporter_user, ProjectRole.REPORTER)
    return proj


@pytest.fixture
def other_project(db, outsider_user):
    return ProjectService.create_project(
        name="Other Project",
        key="OTH",
        description="Isolated project",
        creator=outsider_user,
    )


@pytest.fixture
def issue(db, project, admin_user):
    return IssueService.create_issue(
        project=project,
        reporter=admin_user,
        validated_data={
            'title': 'Test Issue for Attachments',
            'description': 'Valid issue description for testing attachments.',
        }
    )


def create_sample_file(name="screenshot.png", content=b"\x89PNG\r\n\x1a\nfakeimagebytes", content_type="image/png"):
    return SimpleUploadedFile(name, content, content_type=content_type)


def url_attachments(project_id, issue_id):
    return f"/api/v1/projects/{project_id}/issues/{issue_id}/attachments/"


def url_attachment_detail(project_id, issue_id, attachment_id):
    return f"/api/v1/projects/{project_id}/issues/{issue_id}/attachments/{attachment_id}/"


def url_attachment_download(project_id, issue_id, attachment_id):
    return f"/api/v1/projects/{project_id}/issues/{issue_id}/attachments/{attachment_id}/download/"


# ===========================================================================
# 1. Attachment Upload Tests
# ===========================================================================

@pytest.mark.django_db
class TestAttachmentUpload:
    def test_upload_valid_png_file(self, project, issue, dev_user, temp_storage):
        client = auth_client(dev_user)
        upload_file = create_sample_file("error_log.png", b"\x89PNG\r\n\x1a\nvalid_png_content", "image/png")

        response = client.post(
            url_attachments(project.id, issue.id),
            {"file": upload_file},
            format="multipart",
        )

        assert response.status_code == 201
        data = response.data
        assert data["original_filename"] == "error_log.png"
        assert data["file_type"] == "image/png"
        assert data["uploader"]["username"] == dev_user.username
        assert data["issue_id"] == issue.id

        # Internal file_path MUST NEVER be leaked in API response
        assert "file_path" not in data

        # Physical file must exist on disk
        attachment = Attachment.objects.get(pk=data["id"])
        full_path = temp_storage.retrieve_path(attachment.file_path)
        assert os.path.exists(full_path)

        # Audit history event created
        history = IssueHistory.objects.filter(
            issue=issue, event_type=HistoryEventType.ATTACHMENT_ADDED
        ).first()
        assert history is not None
        assert history.actor == dev_user
        assert history.new_value == "error_log.png"

    def test_upload_valid_pdf_file(self, project, issue, reporter_user, temp_storage):
        client = auth_client(reporter_user)
        upload_file = create_sample_file("report.pdf", b"%PDF-1.4 sample pdf content", "application/pdf")

        response = client.post(
            url_attachments(project.id, issue.id),
            {"file": upload_file},
            format="multipart",
        )

        assert response.status_code == 201
        assert response.data["original_filename"] == "report.pdf"

    def test_upload_executable_renamed_as_png_with_forged_mime_rejected(self, project, issue, dev_user, temp_storage):
        """
        Security check: An executable file disguised with .png extension and
        sent with forged 'image/png' Content-Type header must be rejected
        by deep magic signature inspection.
        """
        client = auth_client(dev_user)
        # Executable binary starting with DOS/PE signature MZ
        forged_file = create_sample_file("malicious.png", b"MZ\x90\x00\x03\x00\x00\x00fake_pe_binary", "image/png")

        response = client.post(
            url_attachments(project.id, issue.id),
            {"file": forged_file},
            format="multipart",
        )

        assert response.status_code == 400
        assert "file" in str(response.data)

    def test_upload_arbitrary_text_renamed_as_png_with_forged_mime_rejected(self, project, issue, dev_user, temp_storage):
        """
        Security check: Arbitrary text file renamed as .png with forged image/png
        header must be rejected because it lacks genuine PNG magic bytes.
        """
        client = auth_client(dev_user)
        forged_file = create_sample_file("fake.png", b"Plain text content masquerading as PNG", "image/png")

        response = client.post(
            url_attachments(project.id, issue.id),
            {"file": forged_file},
            format="multipart",
        )

        assert response.status_code == 400
        assert "file" in str(response.data)

    def test_upload_mismatched_extension_rejected(self, project, issue, dev_user, temp_storage):
        """
        Security check: PNG content provided with .pdf extension must be rejected.
        """
        client = auth_client(dev_user)
        mismatched_file = create_sample_file("test.pdf", b"\x89PNG\r\n\x1a\nfakeimagebytes", "image/png")

        response = client.post(
            url_attachments(project.id, issue.id),
            {"file": mismatched_file},
            format="multipart",
        )

        assert response.status_code == 400
        assert "file" in str(response.data)

    def test_upload_exceeding_max_file_size_rejected(self, project, issue, dev_user, temp_storage):
        client = auth_client(dev_user)
        oversized_content = b"x" * (MAX_FILE_SIZE_BYTES + 1024)
        huge_file = create_sample_file("huge.png", oversized_content, "image/png")

        response = client.post(
            url_attachments(project.id, issue.id),
            {"file": huge_file},
            format="multipart",
        )

        assert response.status_code == 400
        assert "file" in str(response.data)

    def test_nonmember_cannot_upload_attachment(self, project, issue, outsider_user, temp_storage):
        client = auth_client(outsider_user)
        upload_file = create_sample_file()

        response = client.post(
            url_attachments(project.id, issue.id),
            {"file": upload_file},
            format="multipart",
        )

        assert response.status_code == 404

    def test_unauthenticated_cannot_upload_attachment(self, project, issue, temp_storage):
        client = APIClient()
        upload_file = create_sample_file()

        response = client.post(
            url_attachments(project.id, issue.id),
            {"file": upload_file},
            format="multipart",
        )

        assert response.status_code == 401


# ===========================================================================
# 2. Attachment Listing & Metadata Tests
# ===========================================================================

@pytest.mark.django_db
class TestAttachmentListing:
    def test_list_attachments_metadata(self, project, issue, dev_user, temp_storage):
        att = AttachmentService.create_attachment(issue, dev_user, create_sample_file("diag.png"))

        client = auth_client(dev_user)
        response = client.get(url_attachments(project.id, issue.id))

        assert response.status_code == 200
        results = response.data["results"]
        assert len(results) == 1
        assert results[0]["id"] == str(att.id)
        assert results[0]["original_filename"] == "diag.png"
        assert "file_path" not in results[0]

    def test_retrieve_attachment_detail_metadata(self, project, issue, dev_user, temp_storage):
        att = AttachmentService.create_attachment(issue, dev_user, create_sample_file("info.txt", b"details", "text/plain"))

        client = auth_client(dev_user)
        response = client.get(url_attachment_detail(project.id, issue.id, att.id))

        assert response.status_code == 200
        assert response.data["original_filename"] == "info.txt"
        assert response.data["file_type"] == "text/plain"
        assert "file_path" not in response.data

    def test_nonmember_cannot_list_attachments(self, project, issue, outsider_user):
        client = auth_client(outsider_user)
        response = client.get(url_attachments(project.id, issue.id))

        assert response.status_code == 404

    def test_cross_project_isolation(self, project, other_project, issue, dev_user, temp_storage):
        att = AttachmentService.create_attachment(issue, dev_user, create_sample_file())

        client = auth_client(dev_user)
        # Attempt to access through another project
        response = client.get(url_attachment_detail(other_project.id, issue.id, att.id))

        assert response.status_code == 404


# ===========================================================================
# 3. Attachment Download Tests
# ===========================================================================

@pytest.mark.django_db
class TestAttachmentDownload:
    def test_authorized_member_can_download_file(self, project, issue, dev_user, temp_storage):
        content_bytes = b"Important diagnostic data"
        att = AttachmentService.create_attachment(
            issue,
            dev_user,
            create_sample_file("trace.txt", content_bytes, "text/plain"),
        )

        client = auth_client(dev_user)
        response = client.get(url_attachment_download(project.id, issue.id, att.id))

        assert response.status_code == 200
        # Verify content streamed matches uploaded binary exactly
        downloaded_bytes = b"".join(response.streaming_content)
        assert downloaded_bytes == content_bytes
        assert 'attachment; filename="trace.txt"' in response["Content-Disposition"]

    def test_nonmember_cannot_download_file(self, project, issue, dev_user, outsider_user, temp_storage):
        att = AttachmentService.create_attachment(issue, dev_user, create_sample_file())

        client = auth_client(outsider_user)
        response = client.get(url_attachment_download(project.id, issue.id, att.id))

        assert response.status_code == 404

    def test_unauthenticated_cannot_download_file(self, project, issue, dev_user, temp_storage):
        att = AttachmentService.create_attachment(issue, dev_user, create_sample_file())

        client = APIClient()
        response = client.get(url_attachment_download(project.id, issue.id, att.id))

        assert response.status_code == 401

    def test_missing_file_on_storage_returns_404(self, project, issue, dev_user, temp_storage):
        att = AttachmentService.create_attachment(issue, dev_user, create_sample_file())
        # Delete file from disk behind the scenes
        full_path = temp_storage.retrieve_path(att.file_path)
        os.remove(full_path)

        client = auth_client(dev_user)
        response = client.get(url_attachment_download(project.id, issue.id, att.id))

        assert response.status_code == 404


# ===========================================================================
# 4. Attachment Deletion & RBAC Tests
# ===========================================================================

@pytest.mark.django_db(transaction=True)
class TestAttachmentDeletion:
    def test_uploader_can_delete_own_attachment(self, project, issue, dev_user, temp_storage):
        att = AttachmentService.create_attachment(issue, dev_user, create_sample_file("dev.png"))
        full_path = temp_storage.retrieve_path(att.file_path)
        assert os.path.exists(full_path)

        client = auth_client(dev_user)
        response = client.delete(url_attachment_detail(project.id, issue.id, att.id))

        assert response.status_code == 204
        assert not Attachment.objects.filter(pk=att.id).exists()
        # Physical file must be removed
        assert not os.path.exists(full_path)

        # Audit history event created
        history = IssueHistory.objects.filter(
            issue=issue, event_type=HistoryEventType.ATTACHMENT_DELETED
        ).first()
        assert history is not None
        assert history.actor == dev_user
        assert history.old_value == "dev.png"

    def test_admin_can_delete_any_attachment(self, project, issue, dev_user, admin_user, temp_storage):
        att = AttachmentService.create_attachment(issue, dev_user, create_sample_file("dev.png"))
        full_path = temp_storage.retrieve_path(att.file_path)

        client = auth_client(admin_user)
        response = client.delete(url_attachment_detail(project.id, issue.id, att.id))

        assert response.status_code == 204
        assert not Attachment.objects.filter(pk=att.id).exists()
        assert not os.path.exists(full_path)

    def test_non_uploader_developer_cannot_delete_attachment(self, project, issue, admin_user, dev_user, temp_storage):
        att = AttachmentService.create_attachment(issue, admin_user, create_sample_file("admin.png"))

        client = auth_client(dev_user)
        response = client.delete(url_attachment_detail(project.id, issue.id, att.id))

        assert response.status_code == 403
        assert Attachment.objects.filter(pk=att.id).exists()

    def test_reporter_cannot_delete_others_attachment(self, project, issue, dev_user, reporter_user, temp_storage):
        att = AttachmentService.create_attachment(issue, dev_user, create_sample_file("dev.png"))

        client = auth_client(reporter_user)
        response = client.delete(url_attachment_detail(project.id, issue.id, att.id))

        assert response.status_code == 403
        assert Attachment.objects.filter(pk=att.id).exists()


# ===========================================================================
# 5. Physical File Cleanup Cascade & Rollback Tests
# ===========================================================================

@pytest.mark.django_db(transaction=True)
class TestPhysicalFileCleanup:
    def test_issue_deletion_cleans_up_all_physical_attachments(self, project, issue, dev_user, temp_storage):
        att1 = AttachmentService.create_attachment(issue, dev_user, create_sample_file("f1.png"))
        att2 = AttachmentService.create_attachment(issue, dev_user, create_sample_file("f2.png"))

        path1 = temp_storage.retrieve_path(att1.file_path)
        path2 = temp_storage.retrieve_path(att2.file_path)
        assert os.path.exists(path1)
        assert os.path.exists(path2)

        # Delete issue inside committed transaction
        with transaction.atomic():
            issue.delete()

        # Both physical files must be removed from disk via on_commit signals
        assert not os.path.exists(path1)
        assert not os.path.exists(path2)

    def test_project_deletion_cleans_up_all_physical_attachments(self, project, issue, dev_user, temp_storage):
        att = AttachmentService.create_attachment(issue, dev_user, create_sample_file("proj_file.png"))
        path = temp_storage.retrieve_path(att.file_path)
        assert os.path.exists(path)

        # Delete the whole project inside committed transaction
        with transaction.atomic():
            project.delete()

        # Physical file must be removed by the cascade cleanup
        assert not os.path.exists(path)

    def test_issue_deletion_rollback_preserves_physical_files(self, project, issue, dev_user, temp_storage):
        """
        Transactional safety: If an issue deletion transaction rolls back,
        the physical files must NOT be deleted.
        """
        att = AttachmentService.create_attachment(issue, dev_user, create_sample_file("preserve_issue.png"))
        path = temp_storage.retrieve_path(att.file_path)
        assert os.path.exists(path)

        issue_id = issue.id
        att_id = att.id

        try:
            with transaction.atomic():
                issue.delete()
                # Simulate mid-transaction failure causing rollback
                raise RuntimeError("Simulated transaction failure during issue delete")
        except RuntimeError:
            pass

        # Issue and attachment still exist in database due to rollback
        assert Issue.objects.filter(pk=issue_id).exists()
        assert Attachment.objects.filter(pk=att_id).exists()

        # Physical file MUST still exist on disk because on_commit never fired
        assert os.path.exists(path)

    def test_project_deletion_rollback_preserves_physical_files(self, project, issue, dev_user, temp_storage):
        """
        Transactional safety: If a project deletion transaction rolls back,
        the physical files must NOT be deleted.
        """
        att = AttachmentService.create_attachment(issue, dev_user, create_sample_file("preserve_proj.png"))
        path = temp_storage.retrieve_path(att.file_path)
        assert os.path.exists(path)

        project_id = project.id
        issue_id = issue.id
        att_id = att.id

        try:
            with transaction.atomic():
                project.delete()
                # Simulate mid-transaction failure causing rollback
                raise RuntimeError("Simulated transaction failure during project delete")
        except RuntimeError:
            pass

        # Project, issue, and attachment still exist in database due to rollback
        assert Project.objects.filter(pk=project_id).exists()
        assert Issue.objects.filter(pk=issue_id).exists()
        assert Attachment.objects.filter(pk=att_id).exists()

        # Physical file MUST still exist on disk because on_commit never fired
        assert os.path.exists(path)

    def test_upload_rollback_removes_physical_file(self, project, issue, dev_user, temp_storage):
        """
        If storage.save succeeds but database insertion or transaction fails,
        the newly saved physical file must be cleaned up to avoid orphans.
        """
        upload_file = create_sample_file("rollback_test.png")

        # Force an error during Attachment.objects.create
        with patch.object(Attachment.objects, "create", side_effect=RuntimeError("Simulated DB error")):
            with pytest.raises(RuntimeError, match="Simulated DB error"):
                AttachmentService.create_attachment(issue, dev_user, upload_file)

        # Verify no files were left orphaned in the project's subfolder
        project_dir = os.path.join(temp_storage.base_root, str(project.id))
        if os.path.exists(project_dir):
            files = os.listdir(project_dir)
            assert len(files) == 0

    def test_storage_safe_delete_handles_nonexistent_file_gracefully(self, temp_storage):
        # Should return False without raising an error
        result = _safe_delete(temp_storage, "nonexistent/path/file.png")
        assert result is False

    def test_storage_safe_delete_handles_exception_gracefully(self, temp_storage):
        with patch.object(temp_storage, "delete", side_effect=OSError("Disk hardware error")):
            result = _safe_delete(temp_storage, "some/path.png")
            assert result is False
