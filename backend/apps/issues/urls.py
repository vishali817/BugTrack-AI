"""
URL routes for Issue management and audit history.

Mounted at /api/v1/ by root config/urls.py.
Provides direct /api/v1/issues/... access endpoints.
"""

from django.urls import path
from apps.issues.views import IssueDetailView, IssueHistoryListView

app_name = 'issues'

urlpatterns = [
    path('issues/<uuid:issue_id>/', IssueDetailView.as_view(), name='issue-detail'),
    path('issues/<uuid:issue_id>/history/', IssueHistoryListView.as_view(), name='issue-history'),
]
