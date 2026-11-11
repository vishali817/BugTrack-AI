"""
History and Audit Logging Service for BugTrack AI Issues.

Generates immutable audit records in the IssueHistory table.
All mutations are created server-side in response to issue lifecycle events.
Direct user manipulation of history records is disallowed.
"""

from django.db import transaction
from apps.issues.models import Issue, IssueHistory, HistoryEventType


class HistoryService:
    """
    Service responsible for recording issue audit events.
    Must be called within an atomic transaction alongside issue mutations.
    """

    @staticmethod
    def log_creation(issue: Issue, actor) -> IssueHistory:
        """
        Record the initial ISSUE_CREATED event for a newly created issue.
        """
        return IssueHistory.objects.create(
            issue=issue,
            actor=actor,
            event_type=HistoryEventType.ISSUE_CREATED,
            field_name='issue',
            old_value=None,
            new_value=f"Issue {issue.issue_key} created with status '{issue.status}' and priority '{issue.priority}'."
        )

    @staticmethod
    def log_field_change(issue: Issue, actor, field_name: str, old_val, new_val) -> IssueHistory:
        """
        Log an individual field change with the appropriate HistoryEventType.
        """
        old_str = str(old_val) if old_val is not None else None
        new_str = str(new_val) if new_val is not None else None

        if field_name == 'status':
            event_type = HistoryEventType.STATUS_CHANGED
        elif field_name == 'priority':
            event_type = HistoryEventType.PRIORITY_CHANGED
        elif field_name == 'severity':
            event_type = HistoryEventType.SEVERITY_CHANGED
        elif field_name == 'assignee':
            event_type = HistoryEventType.ASSIGNEE_CHANGED
            old_str = old_val.username if hasattr(old_val, 'username') else (str(old_val) if old_val else 'Unassigned')
            new_str = new_val.username if hasattr(new_val, 'username') else (str(new_val) if new_val else 'Unassigned')
        else:
            event_type = HistoryEventType.FIELD_UPDATED

        return IssueHistory.objects.create(
            issue=issue,
            actor=actor,
            event_type=event_type,
            field_name=field_name,
            old_value=old_str,
            new_value=new_str,
        )

    @classmethod
    def log_changes(cls, issue: Issue, actor, changes: dict) -> list[IssueHistory]:
        """
        Record a batch of field changes for an issue.

        Args:
            issue: The Issue instance.
            actor: The User making the change.
            changes: Dict mapping field_name -> (old_value, new_value).
        """
        records = []
        for field_name, (old_val, new_val) in changes.items():
            if old_val != new_val:
                record = cls.log_field_change(issue, actor, field_name, old_val, new_val)
                records.append(record)
        return records

    # ------------------------------------------------------------------ #
    # Comment event logging                                                #
    # ------------------------------------------------------------------ #

    @staticmethod
    def log_comment_added(issue: Issue, actor, comment) -> IssueHistory:
        """Record a COMMENT_ADDED event when a new comment is posted."""
        return IssueHistory.objects.create(
            issue=issue,
            actor=actor,
            event_type=HistoryEventType.COMMENT_ADDED,
            field_name='comment',
            old_value=None,
            new_value=str(comment.id),
        )

    @staticmethod
    def log_comment_modified(issue: Issue, actor, old_content: str, new_content: str) -> IssueHistory:
        """Record a COMMENT_MODIFIED event when a comment is edited."""
        return IssueHistory.objects.create(
            issue=issue,
            actor=actor,
            event_type=HistoryEventType.COMMENT_MODIFIED,
            field_name='comment',
            old_value=old_content[:500] if old_content else None,
            new_value=new_content[:500] if new_content else None,
        )

    @staticmethod
    def log_comment_deleted(issue: Issue, actor, comment_content: str) -> IssueHistory:
        """Record a COMMENT_DELETED event when a comment is removed."""
        return IssueHistory.objects.create(
            issue=issue,
            actor=actor,
            event_type=HistoryEventType.COMMENT_DELETED,
            field_name='comment',
            old_value=comment_content[:500] if comment_content else None,
            new_value=None,
        )

    # ------------------------------------------------------------------ #
    # Attachment event logging                                             #
    # ------------------------------------------------------------------ #

    @staticmethod
    def log_attachment_added(issue: Issue, actor, attachment) -> IssueHistory:
        """Record an ATTACHMENT_ADDED event when a file is uploaded."""
        return IssueHistory.objects.create(
            issue=issue,
            actor=actor,
            event_type=HistoryEventType.ATTACHMENT_ADDED,
            field_name='attachment',
            old_value=None,
            new_value=attachment.original_filename,
        )

    @staticmethod
    def log_attachment_deleted(issue: Issue, actor, filename: str) -> IssueHistory:
        """Record an ATTACHMENT_DELETED event when a file is removed."""
        return IssueHistory.objects.create(
            issue=issue,
            actor=actor,
            event_type=HistoryEventType.ATTACHMENT_DELETED,
            field_name='attachment',
            old_value=filename,
            new_value=None,
        )
