"""
Integration tests for Issue Comments API and Activity Tracking.

Covers:
  - Comment creation (member roles: Admin, Developer, Reporter)
  - Comment creation validation (empty, whitespace, max length, client override protection)
  - Comment listing & pagination (chronological order, user summary shape)
  - Comment editing & RBAC (author-only updates)
  - Comment deletion & RBAC (author or project admin only)
  - Access control & cross-project isolation (non-members get 404, unauthenticated get 401)
  - Audit logging (COMMENT_ADDED, COMMENT_MODIFIED, COMMENT_DELETED history entries)
"""

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.issues.models import Issue, Comment, IssueHistory, HistoryEventType
from apps.issues.services.issue_service import IssueService
from apps.projects.models import Project, ProjectRole
from apps.projects.services import ProjectService

User = get_user_model()


# ---------------------------------------------------------------------------
# Fixtures & Helpers
# ---------------------------------------------------------------------------

def make_user(email, username, password="TestPass123!"):
    return User.objects.create_user(email=email, username=username, password=password)


def auth_client(user):
    client = APIClient()
    refresh = RefreshToken.for_user(user)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {str(refresh.access_token)}")
    return client


@pytest.fixture
def admin_user(db):
    return make_user("admin_comm@example.com", "admin_comm")


@pytest.fixture
def dev_user(db):
    return make_user("dev_comm@example.com", "dev_comm")


@pytest.fixture
def reporter_user(db):
    return make_user("reporter_comm@example.com", "reporter_comm")


@pytest.fixture
def outsider_user(db):
    return make_user("outsider_comm@example.com", "outsider_comm")


@pytest.fixture
def project(db, admin_user, dev_user, reporter_user):
    proj = ProjectService.create_project(
        name="Comment Tracker",
        key="COMM",
        description="Testing comments",
        creator=admin_user,
    )
    ProjectService.add_member(proj, dev_user, ProjectRole.DEVELOPER)
    ProjectService.add_member(proj, reporter_user, ProjectRole.REPORTER)
    return proj


@pytest.fixture
def other_project(db, outsider_user):
    return ProjectService.create_project(
        name="Other Project",
        key="OTH",
        description="Isolated project",
        creator=outsider_user,
    )


@pytest.fixture
def issue(db, project, admin_user):
    return IssueService.create_issue(
        project=project,
        reporter=admin_user,
        validated_data={
            'title': 'Test Issue for Comments',
            'description': 'Valid issue description for testing comments.',
        }
    )


def url_comments(project_id, issue_id):
    return f"/api/v1/projects/{project_id}/issues/{issue_id}/comments/"


def url_comment_detail(project_id, issue_id, comment_id):
    return f"/api/v1/projects/{project_id}/issues/{issue_id}/comments/{comment_id}/"


# ===========================================================================
# 1. Comment Creation Tests
# ===========================================================================

@pytest.mark.django_db
class TestCommentCreation:
    def test_admin_can_create_comment(self, project, issue, admin_user):
        client = auth_client(admin_user)
        payload = {"content": "Admin feedback on defect."}
        response = client.post(url_comments(project.id, issue.id), payload, format="json")

        assert response.status_code == 201
        data = response.data
        assert data["content"] == "Admin feedback on defect."
        assert data["author"]["username"] == admin_user.username
        assert data["issue_id"] == issue.id

        # Verify IssueHistory event
        history = IssueHistory.objects.filter(
            issue=issue, event_type=HistoryEventType.COMMENT_ADDED
        ).first()
        assert history is not None
        assert history.actor == admin_user
        assert history.new_value == str(data["id"])

    def test_developer_can_create_comment(self, project, issue, dev_user):
        client = auth_client(dev_user)
        payload = {"content": "Developer looking into reproduction steps."}
        response = client.post(url_comments(project.id, issue.id), payload, format="json")

        assert response.status_code == 201
        assert response.data["author"]["username"] == dev_user.username

    def test_reporter_can_create_comment(self, project, issue, reporter_user):
        client = auth_client(reporter_user)
        payload = {"content": "Reporter clarifying steps."}
        response = client.post(url_comments(project.id, issue.id), payload, format="json")

        assert response.status_code == 201
        assert response.data["author"]["username"] == reporter_user.username

    def test_nonmember_cannot_create_comment(self, project, issue, outsider_user):
        client = auth_client(outsider_user)
        payload = {"content": "Outsider comment attempt."}
        response = client.post(url_comments(project.id, issue.id), payload, format="json")

        assert response.status_code == 404

    def test_unauthenticated_cannot_create_comment(self, project, issue):
        client = APIClient()
        payload = {"content": "Anonymous comment attempt."}
        response = client.post(url_comments(project.id, issue.id), payload, format="json")

        assert response.status_code == 401

    def test_empty_content_rejected(self, project, issue, dev_user):
        client = auth_client(dev_user)
        response = client.post(url_comments(project.id, issue.id), {"content": ""}, format="json")

        assert response.status_code == 400
        assert "content" in str(response.data)

    def test_whitespace_only_content_rejected(self, project, issue, dev_user):
        client = auth_client(dev_user)
        response = client.post(url_comments(project.id, issue.id), {"content": "   \n\t  "}, format="json")

        assert response.status_code == 400
        assert "content" in str(response.data)

    def test_content_exceeding_max_length_rejected(self, project, issue, dev_user):
        client = auth_client(dev_user)
        huge_content = "x" * 5001
        response = client.post(url_comments(project.id, issue.id), {"content": huge_content}, format="json")

        assert response.status_code == 400
        assert "content" in str(response.data)

    def test_client_cannot_override_author(self, project, issue, dev_user, admin_user):
        client = auth_client(dev_user)
        payload = {"content": "Sneaky spoof attempt.", "author": str(admin_user.id)}
        response = client.post(url_comments(project.id, issue.id), payload, format="json")

        assert response.status_code == 201
        # Author must remain the authenticated dev_user
        assert response.data["author"]["username"] == dev_user.username


# ===========================================================================
# 2. Comment Listing Tests
# ===========================================================================

@pytest.mark.django_db
class TestCommentListing:
    def test_list_comments_chronological_order(self, project, issue, admin_user, dev_user):
        Comment.objects.create(issue=issue, author=admin_user, content="First comment")
        Comment.objects.create(issue=issue, author=dev_user, content="Second comment")

        client = auth_client(dev_user)
        response = client.get(url_comments(project.id, issue.id))

        assert response.status_code == 200
        results = response.data["results"]
        assert len(results) == 2
        assert results[0]["content"] == "First comment"
        assert results[1]["content"] == "Second comment"

    def test_nonmember_cannot_list_comments(self, project, issue, outsider_user):
        client = auth_client(outsider_user)
        response = client.get(url_comments(project.id, issue.id))

        assert response.status_code == 404

    def test_cross_project_isolation(self, project, other_project, issue, dev_user):
        # Attempt to access issue under a different project
        client = auth_client(dev_user)
        response = client.get(url_comments(other_project.id, issue.id))

        assert response.status_code == 404


# ===========================================================================
# 3. Comment Editing Tests
# ===========================================================================

@pytest.mark.django_db
class TestCommentUpdate:
    def test_author_can_edit_own_comment(self, project, issue, dev_user):
        comment = Comment.objects.create(issue=issue, author=dev_user, content="Initial text")

        client = auth_client(dev_user)
        payload = {"content": "Updated text with additional information."}
        response = client.patch(
            url_comment_detail(project.id, issue.id, comment.id),
            payload,
            format="json",
        )

        assert response.status_code == 200
        assert response.data["content"] == "Updated text with additional information."

        # Verify audit history
        history = IssueHistory.objects.filter(
            issue=issue, event_type=HistoryEventType.COMMENT_MODIFIED
        ).first()
        assert history is not None
        assert history.actor == dev_user
        assert history.old_value == "Initial text"
        assert history.new_value == "Updated text with additional information."

    def test_non_author_developer_cannot_edit_others_comment(self, project, issue, admin_user, dev_user):
        comment = Comment.objects.create(issue=issue, author=admin_user, content="Admin note")

        client = auth_client(dev_user)
        payload = {"content": "Developer trying to edit admin note."}
        response = client.patch(
            url_comment_detail(project.id, issue.id, comment.id),
            payload,
            format="json",
        )

        assert response.status_code == 403
        comment.refresh_from_db()
        assert comment.content == "Admin note"

    def test_admin_cannot_edit_others_comment(self, project, issue, dev_user, admin_user):
        # Spec rule: only the original author can edit comment content
        comment = Comment.objects.create(issue=issue, author=dev_user, content="Developer note")

        client = auth_client(admin_user)
        payload = {"content": "Admin trying to edit dev comment."}
        response = client.patch(
            url_comment_detail(project.id, issue.id, comment.id),
            payload,
            format="json",
        )

        assert response.status_code == 403

    def test_empty_edit_content_rejected(self, project, issue, dev_user):
        comment = Comment.objects.create(issue=issue, author=dev_user, content="Initial text")

        client = auth_client(dev_user)
        response = client.patch(
            url_comment_detail(project.id, issue.id, comment.id),
            {"content": "   "},
            format="json",
        )

        assert response.status_code == 400


# ===========================================================================
# 4. Comment Deletion Tests
# ===========================================================================

@pytest.mark.django_db
class TestCommentDeletion:
    def test_author_can_delete_own_comment(self, project, issue, dev_user):
        comment = Comment.objects.create(issue=issue, author=dev_user, content="Comment to remove")

        client = auth_client(dev_user)
        response = client.delete(url_comment_detail(project.id, issue.id, comment.id))

        assert response.status_code == 204
        assert not Comment.objects.filter(pk=comment.id).exists()

        # Verify audit history
        history = IssueHistory.objects.filter(
            issue=issue, event_type=HistoryEventType.COMMENT_DELETED
        ).first()
        assert history is not None
        assert history.actor == dev_user
        assert history.old_value == "Comment to remove"

    def test_admin_can_delete_any_comment(self, project, issue, dev_user, admin_user):
        comment = Comment.objects.create(issue=issue, author=dev_user, content="Developer comment")

        client = auth_client(admin_user)
        response = client.delete(url_comment_detail(project.id, issue.id, comment.id))

        assert response.status_code == 204
        assert not Comment.objects.filter(pk=comment.id).exists()

        history = IssueHistory.objects.filter(
            issue=issue, event_type=HistoryEventType.COMMENT_DELETED
        ).first()
        assert history is not None
        assert history.actor == admin_user

    def test_developer_cannot_delete_others_comment(self, project, issue, admin_user, dev_user):
        comment = Comment.objects.create(issue=issue, author=admin_user, content="Admin comment")

        client = auth_client(dev_user)
        response = client.delete(url_comment_detail(project.id, issue.id, comment.id))

        assert response.status_code == 403
        assert Comment.objects.filter(pk=comment.id).exists()

    def test_reporter_cannot_delete_others_comment(self, project, issue, dev_user, reporter_user):
        comment = Comment.objects.create(issue=issue, author=dev_user, content="Dev comment")

        client = auth_client(reporter_user)
        response = client.delete(url_comment_detail(project.id, issue.id, comment.id))

        assert response.status_code == 403
        assert Comment.objects.filter(pk=comment.id).exists()

    def test_nonmember_cannot_delete_comment(self, project, issue, dev_user, outsider_user):
        comment = Comment.objects.create(issue=issue, author=dev_user, content="Dev comment")

        client = auth_client(outsider_user)
        response = client.delete(url_comment_detail(project.id, issue.id, comment.id))

        assert response.status_code == 404
        assert Comment.objects.filter(pk=comment.id).exists()
