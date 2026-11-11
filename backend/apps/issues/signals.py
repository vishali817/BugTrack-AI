"""
Django signals for BugTrack AI Issues app.

Registers pre_delete / post_delete signals to clean up physical attachment
files when attachments, issues, or projects are deleted.

All physical deletions are strictly scheduled via transaction.on_commit()
so that database transaction rollbacks NEVER permanently delete files.
A connection-scoped deduplication registry prevents duplicate callbacks
for the same attachment file during cascade deletions.

Signals are connected in IssuesConfig.ready() (apps.py).
"""

import logging
from django.db import connection, transaction
from django.db.models.signals import pre_delete, post_delete
from django.dispatch import receiver

logger = logging.getLogger(__name__)


def schedule_attachment_cleanup(paths: list[str], source_desc: str = "") -> None:
    """
    Schedule physical deletion of attachment files after the surrounding
    transaction commits.

    Guarantees:
      1. Zero premature deletion: Physical cleanup only executes if the DB
         transaction commits successfully. On rollback, files are preserved.
      2. Deduplication: Paths already scheduled within the current transaction
         are not scheduled a second time.
      3. Safe error handling: Storage failures are caught and logged without
         raising uncaught exceptions.
    """
    if not paths:
        return

    # Reset tracking if not currently inside an active atomic block
    if not connection.in_atomic_block:
        connection._scheduled_attachment_cleanups = set()
    elif not hasattr(connection, '_scheduled_attachment_cleanups'):
        connection._scheduled_attachment_cleanups = set()

    unique_paths = set(p for p in paths if p)
    paths_to_schedule = [
        p for p in unique_paths if p not in connection._scheduled_attachment_cleanups
    ]

    if not paths_to_schedule:
        return

    # Mark as scheduled in the current transaction
    connection._scheduled_attachment_cleanups.update(paths_to_schedule)

    def _on_commit_cleanup():
        if hasattr(connection, '_scheduled_attachment_cleanups'):
            connection._scheduled_attachment_cleanups.difference_update(paths_to_schedule)

        from apps.issues.services.attachment_service import _safe_delete, _get_storage
        storage = _get_storage()
        cleaned = 0
        for path in paths_to_schedule:
            try:
                if _safe_delete(storage, path):
                    cleaned += 1
            except Exception as exc:  # pragma: no cover
                logger.error(
                    "Unexpected storage failure deleting attachment file %r: %s",
                    path,
                    exc,
                )

        logger.info(
            "Transaction committed: cleaned up %d/%d attachment file(s) for %s",
            cleaned,
            len(paths_to_schedule),
            source_desc,
        )

    transaction.on_commit(_on_commit_cleanup)


# ---------------------------------------------------------------------------
# Issue Cascade Signals
# ---------------------------------------------------------------------------

@receiver(pre_delete, sender='issues.Issue')
def cache_issue_attachment_paths(sender, instance, **kwargs):
    """
    Before an Issue is deleted (which cascades DB Attachment rows),
    capture all associated file paths onto the instance so they can be
    safely deleted after commit.
    """
    instance._attachment_paths_cache = list(
        instance.attachments.values_list('file_path', flat=True)
    )


@receiver(post_delete, sender='issues.Issue')
def cleanup_issue_attachments_on_delete(sender, instance, **kwargs):
    """
    After an Issue is deleted, schedule physical file deletion on transaction commit.
    """
    paths = getattr(instance, '_attachment_paths_cache', [])
    if paths:
        schedule_attachment_cleanup(paths, source_desc=f"deleted issue {instance.pk}")


# ---------------------------------------------------------------------------
# Project Cascade Signals
# ---------------------------------------------------------------------------

@receiver(pre_delete, sender='projects.Project')
def cache_project_attachment_paths(sender, instance, **kwargs):
    """
    Before a Project is deleted (which cascades Issues and Attachments),
    capture all file paths belonging to any issue in this project.
    """
    from apps.issues.models import Attachment
    instance._attachment_paths_cache = list(
        Attachment.objects.filter(issue__project=instance).values_list('file_path', flat=True)
    )


@receiver(post_delete, sender='projects.Project')
def cleanup_project_attachments_on_delete(sender, instance, **kwargs):
    """
    After a Project is deleted, schedule physical file deletion on transaction commit.
    """
    paths = getattr(instance, '_attachment_paths_cache', [])
    if paths:
        schedule_attachment_cleanup(paths, source_desc=f"deleted project {instance.pk}")


# ---------------------------------------------------------------------------
# Single Attachment Signal
# ---------------------------------------------------------------------------

@receiver(post_delete, sender='issues.Attachment')
def cleanup_attachment_file_on_delete(sender, instance, **kwargs):
    """
    After an individual Attachment record is deleted, schedule physical file
    cleanup on transaction commit.
    """
    if instance.file_path:
        schedule_attachment_cleanup(
            [instance.file_path],
            source_desc=f"deleted attachment {instance.pk}",
        )
