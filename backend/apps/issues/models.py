"""
Issue, Label, Comment, Attachment, and History models for BugTrack AI.
"""

from django.db import models
from django.conf import settings
from apps.common.models import TimeStampedModel, UUIDModel

class IssueStatus(models.TextChoices):
    OPEN = 'OPEN', 'Open'
    IN_PROGRESS = 'IN_PROGRESS', 'In Progress'
    RESOLVED = 'RESOLVED', 'Resolved'
    CLOSED = 'CLOSED', 'Closed'

class IssuePriority(models.TextChoices):
    LOW = 'LOW', 'Low'
    MEDIUM = 'MEDIUM', 'Medium'
    HIGH = 'HIGH', 'High'
    CRITICAL = 'CRITICAL', 'Critical'

class IssueSeverity(models.TextChoices):
    MINOR = 'MINOR', 'Minor'
    MODERATE = 'MODERATE', 'Moderate'
    MAJOR = 'MAJOR', 'Major'
    CRITICAL = 'CRITICAL', 'Critical'

class IssueCategory(models.TextChoices):
    UI_FRONTEND = 'UI_FRONTEND', 'UI / Frontend'
    BACKEND_API = 'BACKEND_API', 'Backend / API'
    DATABASE = 'DATABASE', 'Database'
    PERFORMANCE = 'PERFORMANCE', 'Performance'
    SECURITY = 'SECURITY', 'Security'
    OTHER = 'OTHER', 'Other'

class HistoryEventType(models.TextChoices):
    ISSUE_CREATED = 'ISSUE_CREATED', 'Issue Created'
    STATUS_CHANGED = 'STATUS_CHANGED', 'Status Changed'
    PRIORITY_CHANGED = 'PRIORITY_CHANGED', 'Priority Changed'
    SEVERITY_CHANGED = 'SEVERITY_CHANGED', 'Severity Changed'
    ASSIGNEE_CHANGED = 'ASSIGNEE_CHANGED', 'Assignee Changed'
    FIELD_UPDATED = 'FIELD_UPDATED', 'Field Updated'
    COMMENT_ADDED = 'COMMENT_ADDED', 'Comment Added'
    COMMENT_MODIFIED = 'COMMENT_MODIFIED', 'Comment Modified'
    COMMENT_DELETED = 'COMMENT_DELETED', 'Comment Deleted'
    ATTACHMENT_ADDED = 'ATTACHMENT_ADDED', 'Attachment Added'
    ATTACHMENT_DELETED = 'ATTACHMENT_DELETED', 'Attachment Deleted'

class Label(TimeStampedModel):
    """Project-scoped label taxonomy."""
    project = models.ForeignKey(
        'projects.Project',
        on_delete=models.CASCADE,
        related_name='labels'
    )
    name = models.CharField(max_length=50)
    color_hex = models.CharField(max_length=7, default='#6366F1')

    class Meta:
        db_table = 'labels'
        verbose_name = 'Label'
        verbose_name_plural = 'Labels'
        unique_together = ('project', 'name')
        ordering = ['name']

    def __str__(self):
        return f"{self.project.key}::{self.name}"

class Issue(TimeStampedModel):
    """
    Core defect/issue entity.
    Enforces project-scoped unique issue keys: UNIQUE(project_id, issue_key).
    Priority and Severity remain separate concepts.
    """
    issue_key = models.CharField(
        max_length=30,
        db_index=True,
        help_text="Project-scoped formatted key, e.g. 'CORE-101'"
    )
    title = models.CharField(max_length=255, db_index=True)
    description = models.TextField()
    steps_to_reproduce = models.TextField(blank=True)
    expected_behavior = models.TextField(blank=True)
    actual_behavior = models.TextField(blank=True)

    project = models.ForeignKey(
        'projects.Project',
        on_delete=models.CASCADE,
        related_name='issues'
    )
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='reported_issues'
    )
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_issues'
    )

    status = models.CharField(
        max_length=20,
        choices=IssueStatus.choices,
        default=IssueStatus.OPEN,
        db_index=True
    )
    priority = models.CharField(
        max_length=20,
        choices=IssuePriority.choices,
        default=IssuePriority.MEDIUM,
        db_index=True
    )
    severity = models.CharField(
        max_length=20,
        choices=IssueSeverity.choices,
        default=IssueSeverity.MODERATE,
        db_index=True
    )
    category = models.CharField(
        max_length=50,
        choices=IssueCategory.choices,
        default=IssueCategory.OTHER,
        db_index=True
    )

    labels = models.ManyToManyField(
        Label,
        through='IssueLabel',
        related_name='issues',
        blank=True
    )

    class Meta:
        db_table = 'issues'
        verbose_name = 'Issue'
        verbose_name_plural = 'Issues'
        unique_together = ('project', 'issue_key')
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.issue_key}] {self.title}"

class IssueLabel(UUIDModel):
    """Explicit through table linking Issues and Labels."""
    issue = models.ForeignKey(Issue, on_delete=models.CASCADE)
    label = models.ForeignKey(Label, on_delete=models.CASCADE)

    class Meta:
        db_table = 'issue_labels'
        unique_together = ('issue', 'label')

class Comment(TimeStampedModel):
    """Chronological discussion thread for an issue."""
    issue = models.ForeignKey(
        Issue,
        on_delete=models.CASCADE,
        related_name='comments'
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='issue_comments'
    )
    content = models.TextField()

    class Meta:
        db_table = 'comments'
        verbose_name = 'Comment'
        verbose_name_plural = 'Comments'
        ordering = ['created_at']

    def __str__(self):
        return f"Comment by {self.author.username} on {self.issue.issue_key}"

class Attachment(TimeStampedModel):
    """Metadata for uploaded files linked to an issue."""
    issue = models.ForeignKey(
        Issue,
        on_delete=models.CASCADE,
        related_name='attachments'
    )
    uploader = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='uploaded_attachments'
    )
    original_filename = models.CharField(max_length=255)
    file_path = models.CharField(max_length=500, help_text="Relative storage path")
    file_type = models.CharField(max_length=100)
    file_size_bytes = models.PositiveIntegerField()

    class Meta:
        db_table = 'attachments'
        verbose_name = 'Attachment'
        verbose_name_plural = 'Attachments'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.original_filename} ({self.issue.issue_key})"

class IssueHistory(TimeStampedModel):
    """
    Immutable audit log capturing all lifecycle changes to an issue.
    """
    issue = models.ForeignKey(
        Issue,
        on_delete=models.CASCADE,
        related_name='history'
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='triggered_history_events'
    )
    event_type = models.CharField(
        max_length=30,
        choices=HistoryEventType.choices,
        db_index=True
    )
    field_name = models.CharField(max_length=50, blank=True)
    old_value = models.TextField(blank=True, null=True)
    new_value = models.TextField(blank=True, null=True)

    class Meta:
        db_table = 'issue_history'
        verbose_name = 'Issue History Entry'
        verbose_name_plural = 'Issue History Entries'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.issue.issue_key} - {self.event_type} by {self.actor.username if self.actor else 'System'}"
