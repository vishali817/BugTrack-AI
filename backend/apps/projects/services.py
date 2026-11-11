"""
Project Service Layer for BugTrack AI.

Encapsulates business logic for project creation, membership management,
and sequential issue-key generation. Keeps views thin and testable.
"""

from django.db import transaction, IntegrityError
from django.contrib.auth import get_user_model
from rest_framework.exceptions import ValidationError, PermissionDenied

from apps.projects.models import Project, ProjectMembership, ProjectRole

User = get_user_model()


class ProjectService:
    """
    Service class for Project and Membership business operations.
    All mutating methods that touch multiple tables run inside atomic transactions.
    """

    # ------------------------------------------------------------------ #
    # Project CRUD                                                         #
    # ------------------------------------------------------------------ #

    @staticmethod
    @transaction.atomic
    def create_project(name: str, key: str, description: str, creator) -> Project:
        """
        Create a project and automatically assign the creator as ADMIN.

        The key is uppercased before saving (the model's save() also does this,
        but we do it here too so the check is deterministic before hitting the DB).

        Raises:
            ValidationError: if the project key already exists.
        """
        normalized_key = key.strip().upper()
        if Project.objects.filter(key=normalized_key).exists():
            raise ValidationError(
                {'key': f"A project with key '{normalized_key}' already exists."}
            )

        project = Project.objects.create(
            name=name.strip(),
            key=normalized_key,
            description=description.strip() if description else '',
            created_by=creator,
        )

        # Creator always gets ADMIN membership automatically.
        ProjectMembership.objects.create(
            project=project,
            user=creator,
            role=ProjectRole.ADMIN,
        )

        return project

    # ------------------------------------------------------------------ #
    # Membership management                                                #
    # ------------------------------------------------------------------ #

    @staticmethod
    @transaction.atomic
    def add_member(project: Project, user, role: str) -> ProjectMembership:
        """
        Add a user to the project with the given role.

        Raises:
            ValidationError: if the user is already a member.
            ValidationError: if the role is not a valid ProjectRole.
        """
        if role not in ProjectRole.values:
            raise ValidationError({'role': f"'{role}' is not a valid role. Choose from {ProjectRole.values}."})

        try:
            membership = ProjectMembership.objects.create(
                project=project,
                user=user,
                role=role,
            )
        except IntegrityError:
            raise ValidationError(
                {'user': f"User '{user.email}' is already a member of project '{project.key}'."}
            )

        return membership

    @staticmethod
    @transaction.atomic
    def update_member_role(project: Project, user, new_role: str) -> ProjectMembership:
        """
        Change the role of an existing project member.

        Uses SELECT FOR UPDATE on the project row to serialize membership role
        modifications, preventing concurrent requests from demoting the last admin.

        Raises:
            ValidationError: if the user is not a project member.
            ValidationError: if the new role is invalid.
            PermissionDenied: if the change would remove the last admin.
        """
        if new_role not in ProjectRole.values:
            raise ValidationError({'role': f"'{new_role}' is not a valid role."})

        # Row lock on the project ensures serialized membership updates and prevents race conditions
        Project.objects.select_for_update().get(pk=project.id)

        try:
            membership = ProjectMembership.objects.get(project=project, user=user)
        except ProjectMembership.DoesNotExist:
            raise ValidationError({'user': f"User '{user.email}' is not a member of project '{project.key}'."})

        # Last-admin guard: prevent demoting the only admin.
        if membership.role == ProjectRole.ADMIN and new_role != ProjectRole.ADMIN:
            admin_count = ProjectMembership.objects.filter(
                project=project, role=ProjectRole.ADMIN
            ).count()
            if admin_count <= 1:
                raise PermissionDenied(
                    "Cannot demote the last administrator. Assign another admin first."
                )

        membership.role = new_role
        membership.save(update_fields=['role', 'updated_at'])
        return membership

    @staticmethod
    @transaction.atomic
    def remove_member(project: Project, user) -> None:
        """
        Remove a member from the project.

        Uses SELECT FOR UPDATE on the project row to serialize membership removals,
        preventing concurrent requests from removing the last admin.

        Raises:
            ValidationError: if the user is not a member.
            PermissionDenied: if removing this user would leave the project without an admin.
        """
        # Row lock on the project ensures serialized membership removals and prevents race conditions
        Project.objects.select_for_update().get(pk=project.id)

        try:
            membership = ProjectMembership.objects.get(project=project, user=user)
        except ProjectMembership.DoesNotExist:
            raise ValidationError({'user': f"User '{user.email}' is not a member of project '{project.key}'."})

        # Last-admin guard: prevent removing the only admin.
        if membership.role == ProjectRole.ADMIN:
            admin_count = ProjectMembership.objects.filter(
                project=project, role=ProjectRole.ADMIN
            ).count()
            if admin_count <= 1:
                raise PermissionDenied(
                    "Cannot remove the last administrator of a project. Assign another admin first."
                )

        membership.delete()

    # ------------------------------------------------------------------ #
    # Sequential Issue Key Generation                                     #
    # ------------------------------------------------------------------ #

    @staticmethod
    @transaction.atomic
    def generate_issue_key(project_id) -> str:
        """
        Generate the next sequential issue key for a project.

        Uses SELECT FOR UPDATE to lock the project row, preventing duplicate
        keys under concurrent requests. The counter is incremented and
        immediately saved before the lock is released.

        Example: For project key 'CORE', returns 'CORE-1', 'CORE-2', …

        Args:
            project_id: UUID of the project (accepts str or UUID).

        Returns:
            str: The formatted issue key, e.g. 'CORE-42'.

        Raises:
            Project.DoesNotExist: if the project does not exist.
        """
        # Row-level lock — only one transaction at a time can increment
        # the counter for this specific project. All others queue behind it.
        project = Project.objects.select_for_update().get(pk=project_id)
        project.issue_counter += 1
        project.save(update_fields=['issue_counter'])
        return f"{project.key}-{project.issue_counter}"
