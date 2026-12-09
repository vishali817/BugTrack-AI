"""
API Views for BugTrack AI Issues, Comments, Attachments, and Audit History.

Endpoints:
  GET    /api/v1/projects/{project_id}/issues/             - List issues (paginated, filtered, searchable)
  POST   /api/v1/projects/{project_id}/issues/             - Create issue (any project member)
  GET    /api/v1/projects/{project_id}/issues/{issue_id}/  - Issue detail (project members)
  PATCH  /api/v1/projects/{project_id}/issues/{issue_id}/  - Update issue (CanModifyIssue policy)
  GET    /api/v1/projects/{project_id}/issues/{issue_id}/history/ - Chronological audit log
  GET    /api/v1/issues/{issue_id}/                        - Direct issue detail (project members)
  PATCH  /api/v1/issues/{issue_id}/                        - Direct issue update
  GET    /api/v1/issues/{issue_id}/history/                - Direct issue history

  # Comments
  GET    /api/v1/projects/{project_id}/issues/{issue_id}/comments/ - List comments (paginated)
  POST   /api/v1/projects/{project_id}/issues/{issue_id}/comments/ - Create comment
  PATCH  /api/v1/projects/{project_id}/issues/{issue_id}/comments/{comment_id}/ - Edit comment (author only)
  DELETE /api/v1/projects/{project_id}/issues/{issue_id}/comments/{comment_id}/ - Delete comment (author/admin)

  # Attachments
  GET    /api/v1/projects/{project_id}/issues/{issue_id}/attachments/ - List attachment metadata
  POST   /api/v1/projects/{project_id}/issues/{issue_id}/attachments/ - Upload attachment (multipart/form-data)
  GET    /api/v1/projects/{project_id}/issues/{issue_id}/attachments/{attachment_id}/ - Get attachment metadata
  DELETE /api/v1/projects/{project_id}/issues/{issue_id}/attachments/{attachment_id}/ - Delete attachment (uploader/admin)
  GET    /api/v1/projects/{project_id}/issues/{issue_id}/attachments/{attachment_id}/download/ - Secure file download
"""

from django.core.exceptions import ValidationError as DjangoValidationError, PermissionDenied as DjangoPermissionDenied
from django.db.models import Q
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework import status, permissions
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.common.pagination import StandardResultsSetPagination
from apps.issues.models import (
    Issue,
    IssueStatus,
    IssuePriority,
    IssueSeverity,
    IssueCategory,
    Comment,
    Attachment,
)
from apps.issues.serializers import (
    IssueListSerializer,
    IssueDetailSerializer,
    IssueCreateSerializer,
    IssueUpdateSerializer,
    IssueHistorySerializer,
    CommentSerializer,
    CommentCreateSerializer,
    CommentUpdateSerializer,
    AttachmentSerializer,
    AttachmentUploadSerializer,
)
from apps.issues.services.issue_service import IssueService
from apps.issues.services.comment_service import CommentService
from apps.issues.services.attachment_service import AttachmentService, _get_storage
from apps.projects.models import Project, ProjectMembership

# Allowed query parameters for sorting issues to prevent arbitrary SQL injection
ALLOWED_ORDERING_FIELDS = {
    'created_at', '-created_at',
    'updated_at', '-updated_at',
    'priority', '-priority',
    'status', '-status',
    'title', '-title',
    'issue_key', '-issue_key',
}


def _get_project_for_member(project_id, user):
    """
    Ensure the project exists and the user is an active member.
    Returns 404 (not 403) for non-members to prevent tenant enumeration.
    """
    project = get_object_or_404(Project, pk=project_id)
    if not ProjectMembership.objects.filter(project=project, user=user).exists():
        raise NotFound("Project not found.")
    return project


def _get_issue_for_member(issue_id, user, project_id=None):
    """
    Resolve issue and verify membership in the issue's parent project.
    """
    issue = get_object_or_404(Issue.objects.select_related('project', 'reporter', 'assignee'), pk=issue_id)
    if project_id and str(issue.project_id) != str(project_id):
        raise NotFound("Issue not found in this project.")
    if not ProjectMembership.objects.filter(project=issue.project, user=user).exists():
        raise NotFound("Issue not found.")
    return issue


class ProjectIssuesListCreateView(APIView):
    """
    GET  /api/v1/projects/{project_id}/issues/ - List issues (paginated, filtered, searchable)
    POST /api/v1/projects/{project_id}/issues/ - Create new issue
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, project_id):
        project = _get_project_for_member(project_id, request.user)
        queryset = Issue.objects.filter(project=project).select_related('reporter', 'assignee')

        # 1. Filter by status
        status_param = request.query_params.get('status')
        if status_param:
            if status_param not in IssueStatus.values:
                raise ValidationError({'status': f"Invalid status '{status_param}'."})
            queryset = queryset.filter(status=status_param)

        # 2. Filter by priority
        priority_param = request.query_params.get('priority')
        if priority_param:
            if priority_param not in IssuePriority.values:
                raise ValidationError({'priority': f"Invalid priority '{priority_param}'."})
            queryset = queryset.filter(priority=priority_param)

        # 3. Filter by severity
        severity_param = request.query_params.get('severity')
        if severity_param:
            if severity_param not in IssueSeverity.values:
                raise ValidationError({'severity': f"Invalid severity '{severity_param}'."})
            queryset = queryset.filter(severity=severity_param)

        # 4. Filter by category
        category_param = request.query_params.get('category')
        if category_param:
            if category_param not in IssueCategory.values:
                raise ValidationError({'category': f"Invalid category '{category_param}'."})
            queryset = queryset.filter(category=category_param)

        # 5. Filter by assignee_id
        assignee_id = request.query_params.get('assignee_id')
        if assignee_id:
            queryset = queryset.filter(assignee_id=assignee_id)

        # 6. Filter by reporter_id
        reporter_id = request.query_params.get('reporter_id')
        if reporter_id:
            queryset = queryset.filter(reporter_id=reporter_id)

        # 7. Text Search across title, description, and issue_key
        search = request.query_params.get('search')
        if search:
            search_trimmed = search.strip()
            queryset = queryset.filter(
                Q(title__icontains=search_trimmed) |
                Q(description__icontains=search_trimmed) |
                Q(issue_key__icontains=search_trimmed)
            )

        # 8. Ordering
        ordering = request.query_params.get('ordering', '-created_at')
        if ordering in ALLOWED_ORDERING_FIELDS:
            queryset = queryset.order_by(ordering)
        else:
            queryset = queryset.order_by('-created_at')

        # 9. Pagination
        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = IssueListSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request, project_id):
        project = _get_project_for_member(project_id, request.user)
        serializer = IssueCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        issue = IssueService.create_issue(
            project=project,
            reporter=request.user,
            validated_data=serializer.validated_data
        )

        return Response(IssueDetailSerializer(issue).data, status=status.HTTP_201_CREATED)


class IssueDetailView(APIView):
    """
    GET   /api/v1/projects/{project_id}/issues/{issue_id}/ or /api/v1/issues/{issue_id}/
    PATCH /api/v1/projects/{project_id}/issues/{issue_id}/ or /api/v1/issues/{issue_id}/
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, issue_id, project_id=None):
        issue = _get_issue_for_member(issue_id, request.user, project_id)
        serializer = IssueDetailSerializer(issue)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request, issue_id, project_id=None):
        issue = _get_issue_for_member(issue_id, request.user, project_id)
        serializer = IssueUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        updated_issue = IssueService.update_issue(
            issue=issue,
            actor=request.user,
            validated_data=serializer.validated_data
        )

        return Response(IssueDetailSerializer(updated_issue).data, status=status.HTTP_200_OK)


class IssueHistoryListView(APIView):
    """
    GET /api/v1/projects/{project_id}/issues/{issue_id}/history/ or /api/v1/issues/{issue_id}/history/
    Read-only chronological audit trail. Direct creation/modification is forbidden.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, issue_id, project_id=None):
        issue = _get_issue_for_member(issue_id, request.user, project_id)
        history = issue.history.select_related('actor').order_by('created_at')
        serializer = IssueHistorySerializer(history, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


# ---------------------------------------------------------------------------
# Comment Views
# ---------------------------------------------------------------------------

class IssueCommentsListCreateView(APIView):
    """
    GET  /api/v1/projects/{project_id}/issues/{issue_id}/comments/ - List comments (paginated)
    POST /api/v1/projects/{project_id}/issues/{issue_id}/comments/ - Add comment
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, project_id, issue_id):
        issue = _get_issue_for_member(issue_id, request.user, project_id)
        queryset = issue.comments.select_related('author').order_by('created_at')

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = CommentSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request, project_id, issue_id):
        issue = _get_issue_for_member(issue_id, request.user, project_id)
        serializer = CommentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        comment = CommentService.create_comment(
            issue=issue,
            author=request.user,
            content=serializer.validated_data['content'],
        )
        return Response(CommentSerializer(comment).data, status=status.HTTP_201_CREATED)


class CommentDetailView(APIView):
    """
    PATCH  /api/v1/projects/{project_id}/issues/{issue_id}/comments/{comment_id}/ - Edit comment (author only)
    DELETE /api/v1/projects/{project_id}/issues/{issue_id}/comments/{comment_id}/ - Delete comment (author or project admin)
    """
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, project_id, issue_id, comment_id):
        issue = _get_issue_for_member(issue_id, request.user, project_id)
        comment = get_object_or_404(Comment, pk=comment_id, issue=issue)

        serializer = CommentUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            updated = CommentService.update_comment(
                comment=comment,
                actor=request.user,
                new_content=serializer.validated_data['content'],
            )
        except DjangoPermissionDenied as exc:
            raise PermissionDenied(str(exc))

        return Response(CommentSerializer(updated).data, status=status.HTTP_200_OK)

    def delete(self, request, project_id, issue_id, comment_id):
        issue = _get_issue_for_member(issue_id, request.user, project_id)
        comment = get_object_or_404(Comment, pk=comment_id, issue=issue)

        try:
            CommentService.delete_comment(
                comment=comment,
                actor=request.user,
                project=issue.project,
            )
        except DjangoPermissionDenied as exc:
            raise PermissionDenied(str(exc))

        return Response(status=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Attachment Views
# ---------------------------------------------------------------------------

class IssueAttachmentsListCreateView(APIView):
    """
    GET  /api/v1/projects/{project_id}/issues/{issue_id}/attachments/ - List attachment metadata
    POST /api/v1/projects/{project_id}/issues/{issue_id}/attachments/ - Upload attachment
    """
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request, project_id, issue_id):
        issue = _get_issue_for_member(issue_id, request.user, project_id)
        attachments = issue.attachments.select_related('uploader').order_by('-created_at')

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(attachments, request)
        serializer = AttachmentSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request, project_id, issue_id):
        issue = _get_issue_for_member(issue_id, request.user, project_id)
        serializer = AttachmentUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        uploaded_file = serializer.validated_data['file']
        try:
            attachment = AttachmentService.create_attachment(
                issue=issue,
                uploader=request.user,
                file=uploaded_file,
            )
        except DjangoValidationError as exc:
            msg = exc.messages if hasattr(exc, 'messages') else str(exc)
            raise ValidationError({'file': msg})

        return Response(AttachmentSerializer(attachment).data, status=status.HTTP_201_CREATED)


class AttachmentDetailView(APIView):
    """
    GET    /api/v1/projects/{project_id}/issues/{issue_id}/attachments/{attachment_id}/ - Retrieve metadata
    DELETE /api/v1/projects/{project_id}/issues/{issue_id}/attachments/{attachment_id}/ - Delete attachment (uploader or admin)
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, project_id, issue_id, attachment_id):
        issue = _get_issue_for_member(issue_id, request.user, project_id)
        attachment = get_object_or_404(
            Attachment.objects.select_related('uploader'),
            pk=attachment_id,
            issue=issue,
        )
        return Response(AttachmentSerializer(attachment).data, status=status.HTTP_200_OK)

    def delete(self, request, project_id, issue_id, attachment_id):
        issue = _get_issue_for_member(issue_id, request.user, project_id)
        attachment = get_object_or_404(Attachment, pk=attachment_id, issue=issue)

        try:
            AttachmentService.delete_attachment(
                attachment=attachment,
                actor=request.user,
                project=issue.project,
            )
        except DjangoPermissionDenied as exc:
            raise PermissionDenied(str(exc))

        return Response(status=status.HTTP_204_NO_CONTENT)


class AttachmentDownloadView(APIView):
    """
    GET /api/v1/projects/{project_id}/issues/{issue_id}/attachments/{attachment_id}/download/
    Streams attachment binary to authorized project members via FileResponse.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, project_id, issue_id, attachment_id):
        issue = _get_issue_for_member(issue_id, request.user, project_id)
        attachment = get_object_or_404(Attachment, pk=attachment_id, issue=issue)

        storage = _get_storage()
        try:
            file_stream = storage.open_file(attachment.file_path)
        except FileNotFoundError:
            raise NotFound("Attachment file could not be found on storage.")

        safe_filename = (
            attachment.original_filename.replace('"', '').replace('\r', '').replace('\n', '')
        )
        response = FileResponse(
            file_stream,
            content_type=attachment.file_type or 'application/octet-stream',
        )
        response['Content-Disposition'] = f'attachment; filename="{safe_filename}"'
        return response
