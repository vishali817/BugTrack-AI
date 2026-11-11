"""
Issue Domain Service for BugTrack AI.

Handles issue lifecycle operations:
- Creation with atomic sequential issue-key generation via ProjectService
- Updates with state machine transition enforcement and project-level row locking
- Assignee validation (assignee must be an active project member)
- Automatic generation of immutable IssueHistory audit records
"""

from django.db import transaction
from django.contrib.auth import get_user_model
from rest_framework.exceptions import ValidationError, PermissionDenied

from apps.issues.models import (
    Issue,
    IssueStatus,
    IssuePriority,
    IssueSeverity,
    IssueCategory,
)
from apps.issues.services.history_service import HistoryService
from apps.projects.models import Project, ProjectMembership, ProjectRole
from apps.projects.services import ProjectService

User = get_user_model()

# Approved status lifecycle transitions (IssueStatus: OPEN, IN_PROGRESS, RESOLVED, CLOSED)
VALID_STATUS_TRANSITIONS = {
    IssueStatus.OPEN: [IssueStatus.IN_PROGRESS, IssueStatus.RESOLVED, IssueStatus.CLOSED],
    IssueStatus.IN_PROGRESS: [IssueStatus.OPEN, IssueStatus.RESOLVED, IssueStatus.CLOSED],
    IssueStatus.RESOLVED: [IssueStatus.IN_PROGRESS, IssueStatus.CLOSED, IssueStatus.OPEN],
    IssueStatus.CLOSED: [IssueStatus.OPEN],  # Closed issues must be reopened before work resumes
}


class IssueService:
    """
    Business service encapsulating issue lifecycle rules and audit generation.
    All mutating methods run inside atomic database transactions.
    """

    @staticmethod
    def _validate_assignee_membership(project: Project, assignee) -> None:
        """
        Verify that an assigned user is an active member of the project.
        """
        if assignee is not None:
            if not ProjectMembership.objects.filter(project=project, user=assignee).exists():
                raise ValidationError({
                    'assignee': f"User '{assignee.email}' is not a member of project '{project.key}'."
                })

    @staticmethod
    @transaction.atomic
    def create_issue(project: Project, reporter, validated_data: dict) -> Issue:
        """
        Create a new issue within a project with an atomic sequential key.

        Args:
            project: The target Project.
            reporter: The User reporting the issue.
            validated_data: Validated field values from IssueCreateSerializer.

        Returns:
            Issue: The persisted Issue instance with generated key and initial history.
        """
        # Ensure reporter has membership in the project
        membership = ProjectMembership.objects.filter(project=project, user=reporter).first()
        if not membership:
            raise PermissionDenied("You must be a member of this project to create issues.")

        # Validate assignee belongs to the project
        assignee = validated_data.get('assignee')
        if assignee:
            IssueService._validate_assignee_membership(project, assignee)

        # Generate atomic sequential issue key using Phase 3 ProjectService
        issue_key = ProjectService.generate_issue_key(project.id)

        # Extract fields
        issue = Issue.objects.create(
            project=project,
            reporter=reporter,
            issue_key=issue_key,
            title=validated_data['title'].strip(),
            description=validated_data['description'].strip(),
            steps_to_reproduce=validated_data.get('steps_to_reproduce', '').strip(),
            expected_behavior=validated_data.get('expected_behavior', '').strip(),
            actual_behavior=validated_data.get('actual_behavior', '').strip(),
            assignee=assignee,
            status=validated_data.get('status', IssueStatus.OPEN),
            priority=validated_data.get('priority', IssuePriority.MEDIUM),
            severity=validated_data.get('severity', IssueSeverity.MODERATE),
            category=validated_data.get('category', IssueCategory.OTHER),
        )

        # Record initial creation event in audit history
        HistoryService.log_creation(issue, reporter)

        return issue

    @staticmethod
    @transaction.atomic
    def update_issue(issue: Issue, actor, validated_data: dict) -> Issue:
        """
        Update an issue, applying role-based field restrictions, state transitions,
        and recording audit history entries.

        Uses SELECT FOR UPDATE on the issue row to prevent race conditions during concurrent updates.

        Args:
            issue: The Issue instance to update.
            actor: The User making the update.
            validated_data: Dict of validated update fields.

        Returns:
            Issue: The updated Issue instance.
        """
        # Row-level lock on the issue
        locked_issue = Issue.objects.select_for_update().get(pk=issue.pk)

        # Check membership and role permissions
        membership = ProjectMembership.objects.filter(
            project=locked_issue.project, user=actor
        ).first()

        if not membership:
            raise PermissionDenied("You are not a member of this project.")

        # Enforce CanModifyIssue policy
        if membership.role == ProjectRole.REPORTER:
            if locked_issue.reporter != actor:
                raise PermissionDenied("Reporters can only modify issues they personally reported.")
            if locked_issue.status != IssueStatus.OPEN:
                raise PermissionDenied("Reporters can only modify issues while in OPEN status.")
            disallowed_fields = {'status', 'priority', 'severity', 'assignee', 'category'}
            attempted_disallowed = set(validated_data.keys()) & disallowed_fields
            if attempted_disallowed:
                raise PermissionDenied(
                    "Reporters cannot change issue status, priority, severity, or assignee."
                )

        # Validate assignee if being changed
        if 'assignee' in validated_data:
            new_assignee = validated_data['assignee']
            if new_assignee is not None:
                IssueService._validate_assignee_membership(locked_issue.project, new_assignee)

        # Validate status transitions if status is being changed
        if 'status' in validated_data:
            new_status = validated_data['status']
            current_status = locked_issue.status
            if new_status != current_status:
                allowed_next = VALID_STATUS_TRANSITIONS.get(current_status, [])
                if new_status not in allowed_next:
                    allowed_str = ", ".join(f"'{s}'" for s in allowed_next)
                    raise ValidationError({
                        'status': (
                            f"Cannot transition issue status from '{current_status}' to '{new_status}'. "
                            f"Valid transitions from '{current_status}' are: [{allowed_str}]."
                        )
                    })

        # Track changes for audit history
        changes = {}
        fields_to_update = []

        for field_name, new_val in validated_data.items():
            if hasattr(locked_issue, field_name):
                old_val = getattr(locked_issue, field_name)
                if old_val != new_val:
                    changes[field_name] = (old_val, new_val)
                    setattr(locked_issue, field_name, new_val)
                    fields_to_update.append(field_name)

        if fields_to_update:
            fields_to_update.append('updated_at')
            locked_issue.save(update_fields=fields_to_update)
            # Log all changes in IssueHistory
            HistoryService.log_changes(locked_issue, actor, changes)

        return locked_issue
