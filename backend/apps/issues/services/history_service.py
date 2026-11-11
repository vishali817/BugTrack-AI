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
