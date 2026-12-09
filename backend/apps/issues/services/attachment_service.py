"""
Attachment Service for BugTrack AI.

Handles file upload, metadata creation, download, and deletion for issue
attachments. Physical file cleanup is deferred to transaction.on_commit()
so that a DB rollback never permanently deletes a file.
"""

import logging
from django.conf import settings
from django.db import transaction
from django.core.exceptions import ImproperlyConfigured, PermissionDenied, ValidationError

from apps.common.storage import (
    AttachmentStorageService,
    LocalFileSystemStorageService,
    SupabaseS3StorageService,
)
from apps.issues.models import Attachment, Issue
from apps.issues.services.history_service import HistoryService
from apps.projects.models import ProjectMembership, ProjectRole

logger = logging.getLogger(__name__)


def create_storage_backend() -> AttachmentStorageService:
    """
    Instantiate the configured attachment storage backend based on settings.
    Supports 'local' (default) and 'supabase_s3'.
    """
    backend = getattr(settings, 'ATTACHMENT_STORAGE_BACKEND', 'local').lower()
    if backend == 'supabase_s3':
        return SupabaseS3StorageService()
    if backend == 'local':
        return LocalFileSystemStorageService()
    raise ImproperlyConfigured(
        f"Unsupported ATTACHMENT_STORAGE_BACKEND '{backend}'. Expected 'local' or 'supabase_s3'."
    )


# Module-level singleton storage service; tests can patch '_storage' directly.
_storage: AttachmentStorageService = create_storage_backend()


def _get_storage() -> AttachmentStorageService:
    """
    Return the active attachment storage backend instance.
    Tests can replace this by patching 'apps.issues.services.attachment_service._storage'.
    """
    return _storage


class AttachmentService:
    """
    Service for creating, downloading, and deleting issue attachments.

    All DB mutations are wrapped in atomic transactions. Physical file
    deletions are scheduled via transaction.on_commit() so they only
    execute after the DB commit succeeds.
    """

    @staticmethod
    def create_attachment(issue: Issue, uploader, file) -> Attachment:
        """
        Validate, store, and register an uploaded file against an issue.

        Steps (all inside one atomic transaction):
          1. Validate MIME type and size via storage service.
          2. Write the file to protected storage.
          3. Create an Attachment DB record.
          4. Record an ATTACHMENT_ADDED history event.

        Returns:
            The created Attachment instance.

        Raises:
            ValidationError: If the file is invalid (type, size).
        """
        storage = _get_storage()

        # Validate before entering the transaction so we don't open a
        # transaction just to reject a bad file.
        storage.validate_file(file)

        saved_path = None
        try:
            with transaction.atomic():
                subfolder = str(issue.project_id)
                saved_path = storage.save(file, subfolder)

                attachment = Attachment.objects.create(
                    issue=issue,
                    uploader=uploader,
                    original_filename=file.name,
                    file_path=saved_path,
                    file_type=getattr(file, 'content_type', 'application/octet-stream'),
                    file_size_bytes=file.size,
                )

                HistoryService.log_attachment_added(issue, uploader, attachment)
        except Exception:
            # If database persistence or history logging fails, clean up the
            # newly created physical file to prevent orphaned files on disk.
            if saved_path:
                _safe_delete(storage, saved_path)
            raise

        return attachment

    @staticmethod
    def delete_attachment(attachment: Attachment, actor, project) -> None:
        """
        Delete an attachment: check permission, remove DB record, then
        schedule physical file deletion on transaction commit.

        RBAC:
          - Uploader can delete their own attachment.
          - Project ADMIN can delete any attachment.

        Raises:
            PermissionDenied: If the actor is not allowed to delete.
        """
        # Permission check
        is_uploader = attachment.uploader_id == actor.pk
        is_admin = ProjectMembership.objects.filter(
            project=project,
            user=actor,
            role=ProjectRole.ADMIN,
        ).exists()

        if not is_uploader and not is_admin:
            raise PermissionDenied(
                "You do not have permission to delete this attachment. "
                "Only the uploader or a project ADMIN can delete attachments."
            )

        filename = attachment.original_filename
        issue = attachment.issue

        with transaction.atomic():
            # Deleting the record triggers cleanup_attachment_file_on_delete signal,
            # which schedules physical file cleanup via transaction.on_commit().
            attachment.delete()
            HistoryService.log_attachment_deleted(issue, actor, filename)

    @staticmethod
    def cleanup_issue_attachments(issue: Issue) -> int:
        """
        Delete all physical attachment files for an issue.
        Called when an issue is deleted (e.g. via signal).

        This runs OUTSIDE any attachment-level transaction because it is
        triggered post-delete. Physical cleanup is best-effort — failures
        are logged but do not raise.

        Returns:
            Number of files successfully deleted.
        """
        storage = _get_storage()
        count = 0
        for attachment in issue.attachments.all():
            if _safe_delete(storage, attachment.file_path):
                count += 1
        return count

    @staticmethod
    def cleanup_project_attachments(project) -> int:
        """
        Delete all physical attachment files for every issue in a project.
        Called when a project is deleted (e.g. via signal).

        Returns:
            Number of files successfully deleted.
        """
        storage = _get_storage()
        count = 0
        attachments = Attachment.objects.filter(issue__project=project)
        for attachment in attachments:
            if _safe_delete(storage, attachment.file_path):
                count += 1
        return count


def _safe_delete(storage: AttachmentStorageService, path: str) -> bool:
    """
    Best-effort physical file deletion. Logs errors but never raises.

    Returns True if the file was deleted, False if it was missing or an
    error occurred.
    """
    try:
        return storage.delete(path)
    except Exception as exc:  # pragma: no cover
        logger.warning("Failed to delete attachment file %r: %s", path, exc)
        return False
