"""
GitHub Repository Connection and External Issue Reference models for BugTrack AI.
"""

from django.db import models
from apps.common.models import TimeStampedModel

class GitHubRepoConnection(TimeStampedModel):
    """
    Project-level connection binding an internal project to a GitHub repository.
    Enforces repository-level uniqueness and symmetric Fernet token encryption at rest.
    """
    project = models.OneToOneField(
        'projects.Project',
        on_delete=models.CASCADE,
        related_name='github_connection'
    )
    repo_owner = models.CharField(max_length=100)
    repo_name = models.CharField(max_length=100)
    encrypted_token = models.TextField(help_text="Fernet encrypted GitHub access token")
    last_synced_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'github_repo_connections'
        verbose_name = 'GitHub Repository Connection'
        verbose_name_plural = 'GitHub Repository Connections'

    def __str__(self):
        return f"{self.project.key} <-> {self.repo_owner}/{self.repo_name}"

class ExternalIssueReference(TimeStampedModel):
    """
    Links a BugTrack AI issue to an external issue (e.g. GitHub Issue).
    Enforces repository-level composite uniqueness:
    UNIQUE(repo_connection_id, external_issue_id)
    UNIQUE(repo_connection_id, external_issue_number)
    """
    repo_connection = models.ForeignKey(
        GitHubRepoConnection,
        on_delete=models.CASCADE,
        related_name='external_issues'
    )
    issue = models.OneToOneField(
        'issues.Issue',
        on_delete=models.CASCADE,
        related_name='github_reference'
    )
    provider = models.CharField(max_length=20, default='GITHUB')
    external_issue_id = models.BigIntegerField(
        help_text="Unique remote GitHub issue ID (e.g. 192837465)"
    )
    external_issue_number = models.PositiveIntegerField(
        help_text="Sequential repository issue number (e.g. #42)"
    )
    external_url = models.URLField(max_length=500)
    imported_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'external_issue_references'
        verbose_name = 'External Issue Reference'
        verbose_name_plural = 'External Issue References'
        unique_together = [
            ('repo_connection', 'external_issue_id'),
            ('repo_connection', 'external_issue_number'),
        ]
        ordering = ['-imported_at']

    def __str__(self):
        return f"{self.issue.issue_key} -> {self.provider} #{self.external_issue_number}"
