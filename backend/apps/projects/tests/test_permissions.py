"""
Tests for Project-level Role-Based Access Control (RBAC) permission classes.
Verifies Administrator, Developer, and Reporter permissions.
"""

import pytest
from unittest.mock import MagicMock
from django.contrib.auth import get_user_model
from apps.projects.models import Project, ProjectMembership, ProjectRole
from apps.projects.permissions import (
    IsProjectAdmin,
    IsProjectDeveloper,
    IsProjectMember,
    CanModifyIssue
)
from apps.issues.models import Issue, IssueStatus, IssuePriority, IssueSeverity

User = get_user_model()

@pytest.fixture
def users(db):
    admin = User.objects.create_user(email="admin@test.com", username="admin_user", password="Password123!")
    dev = User.objects.create_user(email="dev@test.com", username="dev_user", password="Password123!")
    reporter = User.objects.create_user(email="rep@test.com", username="rep_user", password="Password123!")
    outsider = User.objects.create_user(email="out@test.com", username="out_user", password="Password123!")
    return {'admin': admin, 'dev': dev, 'reporter': reporter, 'outsider': outsider}

@pytest.fixture
def project(db, users):
    proj = Project.objects.create(key="PRJ", name="Permission Project", created_by=users['admin'])
    ProjectMembership.objects.create(project=proj, user=users['admin'], role=ProjectRole.ADMIN)
    ProjectMembership.objects.create(project=proj, user=users['dev'], role=ProjectRole.DEVELOPER)
    ProjectMembership.objects.create(project=proj, user=users['reporter'], role=ProjectRole.REPORTER)
    return proj

@pytest.fixture
def issue(db, project, users):
    return Issue.objects.create(
        project=project,
        issue_key="PRJ-1",
        title="Initial Bug Report",
        description="Detailed description",
        reporter=users['reporter'],
        status=IssueStatus.OPEN,
        priority=IssuePriority.MEDIUM,
        severity=IssueSeverity.MODERATE
    )

@pytest.mark.django_db
class TestProjectPermissions:

    def test_is_project_admin(self, project, users):
        perm = IsProjectAdmin()
        req_admin = MagicMock(user=users['admin'])
        req_dev = MagicMock(user=users['dev'])
        req_reporter = MagicMock(user=users['reporter'])
        req_outsider = MagicMock(user=users['outsider'])

        assert perm.has_object_permission(req_admin, None, project) is True
        assert perm.has_object_permission(req_dev, None, project) is False
        assert perm.has_object_permission(req_reporter, None, project) is False
        assert perm.has_object_permission(req_outsider, None, project) is False

    def test_is_project_developer(self, project, users):
        perm = IsProjectDeveloper()
        req_admin = MagicMock(user=users['admin'])
        req_dev = MagicMock(user=users['dev'])
        req_reporter = MagicMock(user=users['reporter'])
        req_outsider = MagicMock(user=users['outsider'])

        assert perm.has_object_permission(req_admin, None, project) is True
        assert perm.has_object_permission(req_dev, None, project) is True
        assert perm.has_object_permission(req_reporter, None, project) is False
        assert perm.has_object_permission(req_outsider, None, project) is False

    def test_is_project_member(self, project, users):
        perm = IsProjectMember()
        req_admin = MagicMock(user=users['admin'])
        req_dev = MagicMock(user=users['dev'])
        req_reporter = MagicMock(user=users['reporter'])
        req_outsider = MagicMock(user=users['outsider'])

        assert perm.has_object_permission(req_admin, None, project) is True
        assert perm.has_object_permission(req_dev, None, project) is True
        assert perm.has_object_permission(req_reporter, None, project) is True
        assert perm.has_object_permission(req_outsider, None, project) is False

    def test_can_modify_issue_reporter_rules(self, issue, users):
        perm = CanModifyIssue()

        # Reporter editing own open issue title/description: ALLOWED
        req_rep_valid = MagicMock(user=users['reporter'], data={'title': 'Updated Title'})
        assert perm.has_object_permission(req_rep_valid, None, issue) is True

        # Reporter attempting to alter status/priority: DENIED
        req_rep_invalid = MagicMock(user=users['reporter'], data={'status': 'RESOLVED'})
        assert perm.has_object_permission(req_rep_invalid, None, issue) is False

        # Reporter attempting to edit after closed: DENIED
        issue.status = IssueStatus.CLOSED
        issue.save()
        assert perm.has_object_permission(req_rep_valid, None, issue) is False

        # Developer can update status even when closed: ALLOWED
        req_dev = MagicMock(user=users['dev'], data={'status': 'OPEN'})
        assert perm.has_object_permission(req_dev, None, issue) is True
