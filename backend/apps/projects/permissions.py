"""
Project-level Role-Based Access Control (RBAC) permission classes for BugTrack AI.
Enforces permissions on Project and Issue operations based on ProjectMembership roles:
- ADMIN: Full control over project, members, settings, and issues.
- DEVELOPER: View, create, assign, and update issues (status, priority, severity).
- REPORTER: View accessible issues, create issues, add comments, and upload permitted attachments.
"""

from rest_framework import permissions
from apps.projects.models import ProjectMembership, ProjectRole

class IsProjectAdmin(permissions.BasePermission):
    """
    Allows access only to Project Administrators.
    """
    message = "You do not have Administrator permissions for this project."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        project_id = view.kwargs.get('project_id') or view.kwargs.get('pk')
        if not project_id:
            return True

        return ProjectMembership.objects.filter(
            project_id=project_id,
            user=request.user,
            role=ProjectRole.ADMIN
        ).exists()

    def has_object_permission(self, request, view, obj):
        project = getattr(obj, 'project', obj)
        return ProjectMembership.objects.filter(
            project=project,
            user=request.user,
            role=ProjectRole.ADMIN
        ).exists()

class IsProjectDeveloper(permissions.BasePermission):
    """
    Allows access to Project Developers and Administrators.
    """
    message = "You must be at least a Developer in this project to perform this action."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        project_id = view.kwargs.get('project_id') or view.kwargs.get('pk')
        if not project_id:
            return True

        return ProjectMembership.objects.filter(
            project_id=project_id,
            user=request.user,
            role__in=[ProjectRole.ADMIN, ProjectRole.DEVELOPER]
        ).exists()

    def has_object_permission(self, request, view, obj):
        project = getattr(obj, 'project', obj)
        return ProjectMembership.objects.filter(
            project=project,
            user=request.user,
            role__in=[ProjectRole.ADMIN, ProjectRole.DEVELOPER]
        ).exists()

class IsProjectMember(permissions.BasePermission):
    """
    Allows access to any valid project member (Admin, Developer, or Reporter).
    """
    message = "You are not a member of this project."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        project_id = view.kwargs.get('project_id') or view.kwargs.get('pk')
        if not project_id:
            return True

        return ProjectMembership.objects.filter(
            project_id=project_id,
            user=request.user
        ).exists()

    def has_object_permission(self, request, view, obj):
        project = getattr(obj, 'project', obj)
        return ProjectMembership.objects.filter(
            project=project,
            user=request.user
        ).exists()

class CanModifyIssue(permissions.BasePermission):
    """
    Enforces issue editing permissions:
    - Admins and Developers can update all fields (status, priority, assignee, etc.)
    - Reporters can only edit the title and description of issues they personally reported,
      and only while the issue is still in OPEN status.
    """
    message = "You do not have permission to modify this issue."

    def has_object_permission(self, request, view, obj):
        if not request.user or not request.user.is_authenticated:
            return False

        membership = ProjectMembership.objects.filter(
            project=obj.project,
            user=request.user
        ).first()

        if not membership:
            return False

        if membership.role in [ProjectRole.ADMIN, ProjectRole.DEVELOPER]:
            return True

        if membership.role == ProjectRole.REPORTER:
            # Reporters can edit only their own issues if still OPEN
            if obj.reporter == request.user and obj.status == 'OPEN':
                # Ensure they are not trying to change status, priority, or severity
                disallowed_fields = {'status', 'priority', 'severity', 'assignee', 'assignee_id'}
                if any(field in request.data for field in disallowed_fields):
                    self.message = "Reporters cannot change issue status, priority, severity, or assignee."
                    return False
                return True

        return False
