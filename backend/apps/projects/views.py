"""
Project and Membership API Views for BugTrack AI.

Implements the approved REST API specification:
  GET    /api/v1/projects/                           - List user's projects
  POST   /api/v1/projects/                           - Create project (authenticated)
  GET    /api/v1/projects/{project_id}/              - Retrieve project (members only)
  PATCH  /api/v1/projects/{project_id}/              - Update project (admin only)
  DELETE /api/v1/projects/{project_id}/              - Delete project (admin only)
  GET    /api/v1/projects/{project_id}/members/      - List members (members only)
  POST   /api/v1/projects/{project_id}/members/      - Add member (admin only)
  GET    /api/v1/projects/{project_id}/members/{user_id}/ - Get member detail (members only)
  PATCH  /api/v1/projects/{project_id}/members/{user_id}/ - Update role (admin only)
  DELETE /api/v1/projects/{project_id}/members/{user_id}/ - Remove member (admin only)
"""

from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from rest_framework import status, permissions
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.projects.models import Project, ProjectMembership
from apps.projects.permissions import IsProjectAdmin, IsProjectMember
from apps.projects.serializers import (
    ProjectSerializer,
    ProjectListSerializer,
    ProjectMembershipSerializer,
    ProjectMembershipCreateSerializer,
    ProjectMembershipUpdateSerializer,
)
from apps.projects.services import ProjectService

User = get_user_model()


def _get_project_for_member(project_id, user):
    """
    Return the Project if the user is a member, otherwise raise 404.

    Returning 404 (instead of 403) prevents leaking the existence of projects
    that the requesting user has no access to — standard practice in multi-tenant apps.
    """
    project = get_object_or_404(Project, pk=project_id)
    if not ProjectMembership.objects.filter(project=project, user=user).exists():
        from rest_framework.exceptions import NotFound
        raise NotFound("Project not found.")
    return project


def _get_project_for_admin(project_id, user):
    """Return the Project if the user is an ADMIN member, else 403/404."""
    from apps.projects.models import ProjectRole
    project = get_object_or_404(Project, pk=project_id)
    membership = ProjectMembership.objects.filter(project=project, user=user).first()
    if not membership:
        from rest_framework.exceptions import NotFound
        raise NotFound("Project not found.")
    if membership.role != ProjectRole.ADMIN:
        raise PermissionDenied("You do not have Administrator permissions for this project.")
    return project


# ---------------------------------------------------------------------------
# Project List / Create
# ---------------------------------------------------------------------------

class ProjectListCreateView(APIView):
    """
    GET  /api/v1/projects/ — Returns all projects the authenticated user belongs to.
    POST /api/v1/projects/ — Creates a new project; creator is auto-assigned ADMIN.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        # Fetch only projects the user is a member of
        projects = Project.objects.filter(
            memberships__user=request.user
        ).order_by('-created_at')
        serializer = ProjectListSerializer(projects, many=True, context={'request': request})
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = ProjectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        vd = serializer.validated_data
        project = ProjectService.create_project(
            name=vd['name'],
            key=vd['key'],
            description=vd.get('description', ''),
            creator=request.user,
        )
        return Response(
            ProjectSerializer(project, context={'request': request}).data,
            status=status.HTTP_201_CREATED
        )


# ---------------------------------------------------------------------------
# Project Retrieve / Update / Delete
# ---------------------------------------------------------------------------

class ProjectRetrieveUpdateDestroyView(APIView):
    """
    GET    /api/v1/projects/{project_id}/ — Project detail (any member).
    PATCH  /api/v1/projects/{project_id}/ — Update name/description (admin only).
    DELETE /api/v1/projects/{project_id}/ — Delete project + cascade (admin only).
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, project_id):
        project = _get_project_for_member(project_id, request.user)
        serializer = ProjectSerializer(project, context={'request': request})
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request, project_id):
        project = _get_project_for_admin(project_id, request.user)
        serializer = ProjectSerializer(project, data=request.data, partial=True, context={'request': request})
        serializer.is_valid(raise_exception=True)

        vd = serializer.validated_data
        # Key changes are not permitted after creation (would invalidate all issue_keys).
        if 'key' in vd and vd['key'] != project.key:
            raise ValidationError({'key': "Project key cannot be changed after creation."})

        for attr, value in vd.items():
            setattr(project, attr, value)
        project.save()

        return Response(ProjectSerializer(project, context={'request': request}).data, status=status.HTTP_200_OK)

    def delete(self, request, project_id):
        project = _get_project_for_admin(project_id, request.user)
        project_key = project.key
        project.delete()  # Cascades: memberships, issues, labels, etc.
        return Response(
            {'detail': f"Project '{project_key}' has been permanently deleted."},
            status=status.HTTP_200_OK
        )


# ---------------------------------------------------------------------------
# Member List / Add
# ---------------------------------------------------------------------------

class ProjectMembersListCreateView(APIView):
    """
    GET  /api/v1/projects/{project_id}/members/ — List all members (any member).
    POST /api/v1/projects/{project_id}/members/ — Add a member (admin only).
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, project_id):
        project = _get_project_for_member(project_id, request.user)
        memberships = project.memberships.select_related('user').order_by('joined_at')
        serializer = ProjectMembershipSerializer(memberships, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request, project_id):
        project = _get_project_for_admin(project_id, request.user)
        serializer = ProjectMembershipCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user_to_add = serializer.get_user()
        role = serializer.validated_data['role']

        membership = ProjectService.add_member(project=project, user=user_to_add, role=role)
        return Response(
            ProjectMembershipSerializer(membership).data,
            status=status.HTTP_201_CREATED
        )


# ---------------------------------------------------------------------------
# Member Retrieve / Update Role / Remove
# ---------------------------------------------------------------------------

class ProjectMemberDetailView(APIView):
    """
    GET    /api/v1/projects/{project_id}/members/{user_id}/ — Membership detail (any member).
    PATCH  /api/v1/projects/{project_id}/members/{user_id}/ — Change role (admin only).
    DELETE /api/v1/projects/{project_id}/members/{user_id}/ — Remove member (admin only).
    """
    permission_classes = [permissions.IsAuthenticated]

    def _get_membership(self, project_id, user_id, requesting_user, require_admin=False):
        """Shared lookup with optional admin guard."""
        if require_admin:
            project = _get_project_for_admin(project_id, requesting_user)
        else:
            project = _get_project_for_member(project_id, requesting_user)

        target_user = get_object_or_404(User, pk=user_id)
        membership = get_object_or_404(ProjectMembership, project=project, user=target_user)
        return project, target_user, membership

    def get(self, request, project_id, user_id):
        _, _, membership = self._get_membership(project_id, user_id, request.user)
        serializer = ProjectMembershipSerializer(membership)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request, project_id, user_id):
        project, target_user, _ = self._get_membership(
            project_id, user_id, request.user, require_admin=True
        )
        serializer = ProjectMembershipUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        membership = ProjectService.update_member_role(
            project=project,
            user=target_user,
            new_role=serializer.validated_data['role']
        )
        return Response(ProjectMembershipSerializer(membership).data, status=status.HTTP_200_OK)

    def delete(self, request, project_id, user_id):
        project, target_user, _ = self._get_membership(
            project_id, user_id, request.user, require_admin=True
        )
        ProjectService.remove_member(project=project, user=target_user)
        return Response(
            {'detail': f"Member '{target_user.email}' removed from project."},
            status=status.HTTP_200_OK
        )
