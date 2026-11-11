"""
Project and Membership models for BugTrack AI.
"""

from django.db import models
from django.conf import settings
from apps.common.models import TimeStampedModel

class ProjectRole(models.TextChoices):
    ADMIN = 'ADMIN', 'Project Administrator'
    DEVELOPER = 'DEVELOPER', 'Developer'
    REPORTER = 'REPORTER', 'Reporter'

class Project(TimeStampedModel):
    """
    Project entity representing an isolated workspace boundary.
    The project key (e.g. 'CORE') is universally unique across the platform
    as an explicit, Jira-style product architectural decision.
    """
    key = models.CharField(
        max_length=10,
        unique=True,
        db_index=True,
        help_text="Universally unique uppercase project key prefix (e.g., 'CORE', 'AUTH')."
    )
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='created_projects'
    )
    issue_counter = models.PositiveIntegerField(
        default=0,
        help_text="Monotonically increasing counter used to generate sequential issue keys (e.g. CORE-1, CORE-2). "
                  "Incremented atomically via SELECT FOR UPDATE inside a transaction."
    )

    class Meta:
        db_table = 'projects'
        verbose_name = 'Project'
        verbose_name_plural = 'Projects'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name} [{self.key}]"

    def save(self, *args, **kwargs):
        # Always store project key in uppercase
        if self.key:
            self.key = self.key.strip().upper()
        super().save(*args, **kwargs)

class ProjectMembership(TimeStampedModel):
    """
    Explicit membership junction linking Users to Projects with granular roles.
    Enforces UNIQUE(project_id, user_id).
    """
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name='memberships'
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='project_memberships'
    )
    role = models.CharField(
        max_length=20,
        choices=ProjectRole.choices,
        default=ProjectRole.DEVELOPER,
        db_index=True
    )
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'project_memberships'
        verbose_name = 'Project Membership'
        verbose_name_plural = 'Project Memberships'
        unique_together = ('project', 'user')
        ordering = ['-joined_at']

    def __str__(self):
        return f"{self.user.username} -> {self.project.key} ({self.role})"
