"""
URL routes for Project and Membership APIs.

Mounted at /api/v1/projects/ by the root config/urls.py router.
"""

from django.urls import path
from apps.projects.views import (
    ProjectListCreateView,
    ProjectRetrieveUpdateDestroyView,
    ProjectMembersListCreateView,
    ProjectMemberDetailView,
)
from apps.issues.views import (
    ProjectIssuesListCreateView,
    IssueDetailView,
    IssueHistoryListView,
    IssueCommentsListCreateView,
    CommentDetailView,
    IssueAttachmentsListCreateView,
    AttachmentDetailView,
    AttachmentDownloadView,
)

app_name = 'projects'

urlpatterns = [
    # Project CRUD
    path('', ProjectListCreateView.as_view(), name='project-list-create'),
    path('<uuid:project_id>/', ProjectRetrieveUpdateDestroyView.as_view(), name='project-detail'),

    # Membership management
    path('<uuid:project_id>/members/', ProjectMembersListCreateView.as_view(), name='project-members'),
    path('<uuid:project_id>/members/<uuid:user_id>/', ProjectMemberDetailView.as_view(), name='project-member-detail'),

    # Project-scoped Issues
    path('<uuid:project_id>/issues/', ProjectIssuesListCreateView.as_view(), name='project-issues-list-create'),
    path('<uuid:project_id>/issues/<uuid:issue_id>/', IssueDetailView.as_view(), name='project-issue-detail'),
    path('<uuid:project_id>/issues/<uuid:issue_id>/history/', IssueHistoryListView.as_view(), name='project-issue-history'),

    # Project-scoped Comments
    path('<uuid:project_id>/issues/<uuid:issue_id>/comments/', IssueCommentsListCreateView.as_view(), name='project-issue-comments'),
    path('<uuid:project_id>/issues/<uuid:issue_id>/comments/<uuid:comment_id>/', CommentDetailView.as_view(), name='project-comment-detail'),

    # Project-scoped Attachments
    path('<uuid:project_id>/issues/<uuid:issue_id>/attachments/', IssueAttachmentsListCreateView.as_view(), name='project-issue-attachments'),
    path('<uuid:project_id>/issues/<uuid:issue_id>/attachments/<uuid:attachment_id>/', AttachmentDetailView.as_view(), name='project-attachment-detail'),
    path('<uuid:project_id>/issues/<uuid:issue_id>/attachments/<uuid:attachment_id>/download/', AttachmentDownloadView.as_view(), name='project-attachment-download'),
]
