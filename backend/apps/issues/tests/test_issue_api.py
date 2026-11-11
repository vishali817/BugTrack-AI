"""
Integration tests for Issue Lifecycle, Management, State Transitions, and Audit History.

Covers:
  A. Issue creation (members, validation, sequential key, initial history, assignee membership check)
  B. Issue listing and retrieval (membership isolation, cross-project protection, pagination)
  C. Issue updates and RBAC (CanModifyIssue policy: Admin, Developer, Reporter own-open rules)
  D. Status lifecycle state machine (valid transitions, invalid transition rejection)
  E. Filtering, search, and ordering
  F. IssueHistory audit records (immutability, accurate tracking of changes)
  G. Concurrency safety (concurrent issue creation with zero duplicate keys)
"""

import threading
import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.issues.models import (
    Issue,
    IssueStatus,
    IssuePriority,
    IssueSeverity,
    IssueCategory,
    IssueHistory,
    HistoryEventType,
)
from apps.issues.services.issue_service import IssueService
from apps.projects.models import Project, ProjectMembership, ProjectRole
from apps.projects.services import ProjectService

User = get_user_model()


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def api_client():
    return APIClient()


def make_user(email, username, password="TestPass123!"):
    return User.objects.create_user(email=email, username=username, password=password)


def auth_client(user):
    client = APIClient()
    refresh = RefreshToken.for_user(user)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {str(refresh.access_token)}")
    return client


@pytest.fixture
def admin_user(db):
    return make_user("admin_iss@example.com", "admin_iss")


@pytest.fixture
def dev_user(db):
    return make_user("dev_iss@example.com", "dev_iss")


@pytest.fixture
def reporter_user(db):
    return make_user("reporter_iss@example.com", "reporter_iss")


@pytest.fixture
def outsider_user(db):
    return make_user("outsider_iss@example.com", "outsider_iss")


@pytest.fixture
def project(db, admin_user, dev_user, reporter_user):
    proj = ProjectService.create_project(
        name="BugTracker Core",
        key="BTC",
        description="Core issue tracker",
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
        description="Other project",
        creator=outsider_user,
    )


# Helper URLs
def url_issues(project_id):
    return f"/api/v1/projects/{project_id}/issues/"


def url_issue_detail(project_id, issue_id):
    return f"/api/v1/projects/{project_id}/issues/{issue_id}/"


def url_direct_issue(issue_id):
    return f"/api/v1/issues/{issue_id}/"


def url_issue_history(project_id, issue_id):
    return f"/api/v1/projects/{project_id}/issues/{issue_id}/history/"


# ===========================================================================
# A. Issue Creation Tests
# ===========================================================================

@pytest.mark.django_db
class TestIssueCreation:

    def test_admin_can_create_issue(self, admin_user, project):
        client = auth_client(admin_user)
        payload = {
            "title": "Database connection pool timeout",
            "description": "PostgreSQL connection pool exhausted under burst traffic.",
            "priority": "HIGH",
            "severity": "MAJOR",
            "category": "DATABASE",
        }
        resp = client.post(url_issues(project.id), payload, format='json')
        assert resp.status_code == 201
        data = resp.json()
        assert data['issue_key'] == 'BTC-1'
        assert data['title'] == payload['title']
        assert data['status'] == 'OPEN'
        assert data['reporter']['email'] == admin_user.email
        assert data['history_count'] == 1

        # Verify initial history record
        issue = Issue.objects.get(pk=data['id'])
        history = issue.history.first()
        assert history.event_type == HistoryEventType.ISSUE_CREATED
        assert history.actor == admin_user

    def test_developer_can_create_issue(self, dev_user, project):
        client = auth_client(dev_user)
        resp = client.post(url_issues(project.id), {
            "title": "API validation error on empty payload",
            "description": "JSON parsing fails without graceful 400 response.",
        }, format='json')
        assert resp.status_code == 201
        assert resp.json()['issue_key'] == 'BTC-1'

    def test_reporter_can_create_issue(self, reporter_user, project):
        client = auth_client(reporter_user)
        resp = client.post(url_issues(project.id), {
            "title": "UI modal backdrop clicks unresponsive",
            "description": "Clicking outside modal does not dismiss dialog.",
        }, format='json')
        assert resp.status_code == 201
        assert resp.json()['reporter']['email'] == reporter_user.email

    def test_nonmember_cannot_create_issue(self, outsider_user, project):
        client = auth_client(outsider_user)
        resp = client.post(url_issues(project.id), {
            "title": "Unauthorized attempt",
            "description": "Non-member creating issue.",
        }, format='json')
        assert resp.status_code == 404

    def test_unauthenticated_cannot_create_issue(self, api_client, project):
        resp = api_client.post(url_issues(project.id), {
            "title": "Anon attempt",
            "description": "No auth token.",
        }, format='json')
        assert resp.status_code == 401

    def test_sequential_issue_keys(self, admin_user, project):
        client = auth_client(admin_user)
        r1 = client.post(url_issues(project.id), {"title": "Issue One", "description": "Desc 1"}, format='json')
        r2 = client.post(url_issues(project.id), {"title": "Issue Two", "description": "Desc 2"}, format='json')
        r3 = client.post(url_issues(project.id), {"title": "Issue Three", "description": "Desc 3"}, format='json')

        assert r1.json()['issue_key'] == 'BTC-1'
        assert r2.json()['issue_key'] == 'BTC-2'
        assert r3.json()['issue_key'] == 'BTC-3'

    def test_client_cannot_forge_issue_key(self, admin_user, project):
        client = auth_client(admin_user)
        resp = client.post(url_issues(project.id), {
            "title": "Forged key attempt",
            "description": "Trying to set custom key.",
            "issue_key": "FORGED-999",
        }, format='json')
        assert resp.status_code == 201
        assert resp.json()['issue_key'] == 'BTC-1'  # Server-generated key overrides

    def test_title_too_short_rejected(self, admin_user, project):
        client = auth_client(admin_user)
        resp = client.post(url_issues(project.id), {"title": "AB", "description": "Valid desc"}, format='json')
        assert resp.status_code == 400

    def test_description_required(self, admin_user, project):
        client = auth_client(admin_user)
        resp = client.post(url_issues(project.id), {"title": "Valid title", "description": ""}, format='json')
        assert resp.status_code == 400

    def test_assignee_must_be_project_member(self, admin_user, outsider_user, project):
        client = auth_client(admin_user)
        resp = client.post(url_issues(project.id), {
            "title": "Issue with outsider assignee",
            "description": "Assigning someone not in project.",
            "assignee_id": str(outsider_user.id),
        }, format='json')
        assert resp.status_code == 400
        assert "not a member" in str(resp.json())

    def test_assignee_valid_member_succeeds(self, admin_user, dev_user, project):
        client = auth_client(admin_user)
        resp = client.post(url_issues(project.id), {
            "title": "Issue with valid assignee",
            "description": "Assigning active developer.",
            "assignee_id": str(dev_user.id),
        }, format='json')
        assert resp.status_code == 201
        assert resp.json()['assignee']['email'] == dev_user.email


# ===========================================================================
# B. Issue Listing and Retrieval Tests
# ===========================================================================

@pytest.mark.django_db
class TestIssueListingAndRetrieval:

    def test_list_issues_as_member(self, reporter_user, admin_user, project):
        IssueService.create_issue(project, admin_user, {"title": "Issue 1", "description": "Desc 1"})
        IssueService.create_issue(project, admin_user, {"title": "Issue 2", "description": "Desc 2"})

        client = auth_client(reporter_user)
        resp = client.get(url_issues(project.id))
        assert resp.status_code == 200
        data = resp.json()
        assert data['count'] == 2
        assert len(data['results']) == 2

    def test_nonmember_cannot_list_issues(self, outsider_user, project):
        client = auth_client(outsider_user)
        resp = client.get(url_issues(project.id))
        assert resp.status_code == 404

    def test_cross_project_isolation(self, admin_user, outsider_user, project, other_project):
        IssueService.create_issue(project, admin_user, {"title": "Proj 1 Issue", "description": "Desc"})
        IssueService.create_issue(other_project, outsider_user, {"title": "Proj 2 Issue", "description": "Desc"})

        admin_client = auth_client(admin_user)
        resp = admin_client.get(url_issues(project.id))
        assert resp.status_code == 200
        assert resp.json()['count'] == 1
        assert resp.json()['results'][0]['issue_key'].startswith('BTC-')

        # Cannot list other project
        assert admin_client.get(url_issues(other_project.id)).status_code == 404

    def test_retrieve_issue_detail_project_scoped(self, dev_user, admin_user, project):
        issue = IssueService.create_issue(project, admin_user, {
            "title": "Detailed Bug",
            "description": "Full description with steps",
            "steps_to_reproduce": "1. Login\n2. Click button",
            "expected_behavior": "Modal opens",
            "actual_behavior": "Page crashes",
        })

        client = auth_client(dev_user)
        resp = client.get(url_issue_detail(project.id, issue.id))
        assert resp.status_code == 200
        data = resp.json()
        assert data['issue_key'] == 'BTC-1'
        assert data['steps_to_reproduce'] == "1. Login\n2. Click button"
        assert data['project_key'] == 'BTC'

    def test_retrieve_issue_detail_direct_endpoint(self, reporter_user, admin_user, project):
        issue = IssueService.create_issue(project, admin_user, {"title": "Direct Bug", "description": "Desc"})
        client = auth_client(reporter_user)
        resp = client.get(url_direct_issue(issue.id))
        assert resp.status_code == 200
        assert resp.json()['issue_key'] == 'BTC-1'

    def test_direct_endpoint_nonmember_404(self, outsider_user, admin_user, project):
        issue = IssueService.create_issue(project, admin_user, {"title": "Secret Bug", "description": "Desc"})
        client = auth_client(outsider_user)
        resp = client.get(url_direct_issue(issue.id))
        assert resp.status_code == 404


# ===========================================================================
# C. Issue Updates and RBAC Tests
# ===========================================================================

@pytest.mark.django_db
class TestIssueUpdatesAndRBAC:

    def test_admin_can_update_all_fields(self, admin_user, dev_user, project):
        issue = IssueService.create_issue(project, admin_user, {"title": "Initial", "description": "Desc"})
        client = auth_client(admin_user)
        resp = client.patch(url_issue_detail(project.id, issue.id), {
            "title": "Updated Title",
            "priority": "CRITICAL",
            "severity": "CRITICAL",
            "assignee_id": str(dev_user.id),
        }, format='json')
        assert resp.status_code == 200
        data = resp.json()
        assert data['title'] == "Updated Title"
        assert data['priority'] == "CRITICAL"
        assert data['severity'] == "CRITICAL"
        assert data['assignee']['email'] == dev_user.email

    def test_developer_can_update_fields(self, dev_user, admin_user, project):
        issue = IssueService.create_issue(project, admin_user, {"title": "Initial", "description": "Desc"})
        client = auth_client(dev_user)
        resp = client.patch(url_issue_detail(project.id, issue.id), {
            "priority": "HIGH",
        }, format='json')
        assert resp.status_code == 200
        assert resp.json()['priority'] == "HIGH"

    def test_reporter_can_update_own_open_issue_title_and_description(self, reporter_user, project):
        issue = IssueService.create_issue(project, reporter_user, {
            "title": "Reporter Bug",
            "description": "Original text",
        })
        client = auth_client(reporter_user)
        resp = client.patch(url_issue_detail(project.id, issue.id), {
            "title": "Clarified Title",
            "description": "More detailed text",
        }, format='json')
        assert resp.status_code == 200
        assert resp.json()['title'] == "Clarified Title"
        assert resp.json()['description'] == "More detailed text"

    def test_reporter_cannot_change_priority_or_severity(self, reporter_user, project):
        issue = IssueService.create_issue(project, reporter_user, {"title": "My Bug", "description": "Desc"})
        client = auth_client(reporter_user)
        resp = client.patch(url_issue_detail(project.id, issue.id), {
            "priority": "CRITICAL",
        }, format='json')
        assert resp.status_code == 403

    def test_reporter_cannot_change_status(self, reporter_user, project):
        issue = IssueService.create_issue(project, reporter_user, {"title": "My Bug", "description": "Desc"})
        client = auth_client(reporter_user)
        resp = client.patch(url_issue_detail(project.id, issue.id), {
            "status": "RESOLVED",
        }, format='json')
        assert resp.status_code == 403

    def test_reporter_cannot_update_others_issue(self, reporter_user, admin_user, project):
        issue = IssueService.create_issue(project, admin_user, {"title": "Admin Bug", "description": "Desc"})
        client = auth_client(reporter_user)
        resp = client.patch(url_issue_detail(project.id, issue.id), {
            "title": "Hacked Title",
        }, format='json')
        assert resp.status_code == 403

    def test_reporter_cannot_update_own_issue_when_in_progress(self, reporter_user, admin_user, project):
        issue = IssueService.create_issue(project, reporter_user, {"title": "My Bug", "description": "Desc"})
        IssueService.update_issue(issue, admin_user, {"status": IssueStatus.IN_PROGRESS})

        client = auth_client(reporter_user)
        resp = client.patch(url_issue_detail(project.id, issue.id), {
            "title": "Trying to edit after in-progress",
        }, format='json')
        assert resp.status_code == 403

    def test_unassign_user(self, admin_user, dev_user, project):
        issue = IssueService.create_issue(project, admin_user, {
            "title": "Assigned bug",
            "description": "Desc",
            "assignee": dev_user
        })
        client = auth_client(admin_user)
        resp = client.patch(url_issue_detail(project.id, issue.id), {
            "assignee_id": None,
        }, format='json')
        assert resp.status_code == 200
        assert resp.json()['assignee'] is None


# ===========================================================================
# D. Status Lifecycle State Machine Tests
# ===========================================================================

@pytest.mark.django_db
class TestStatusTransitions:

    def test_open_to_in_progress_transition(self, dev_user, admin_user, project):
        issue = IssueService.create_issue(project, admin_user, {"title": "Bug", "description": "Desc"})
        client = auth_client(dev_user)
        resp = client.patch(url_issue_detail(project.id, issue.id), {"status": "IN_PROGRESS"}, format='json')
        assert resp.status_code == 200
        assert resp.json()['status'] == 'IN_PROGRESS'

    def test_in_progress_to_resolved_transition(self, dev_user, admin_user, project):
        issue = IssueService.create_issue(project, admin_user, {"title": "Bug", "description": "Desc", "status": "IN_PROGRESS"})
        client = auth_client(dev_user)
        resp = client.patch(url_issue_detail(project.id, issue.id), {"status": "RESOLVED"}, format='json')
        assert resp.status_code == 200
        assert resp.json()['status'] == 'RESOLVED'

    def test_resolved_to_closed_transition(self, admin_user, project):
        issue = IssueService.create_issue(project, admin_user, {"title": "Bug", "description": "Desc", "status": "RESOLVED"})
        client = auth_client(admin_user)
        resp = client.patch(url_issue_detail(project.id, issue.id), {"status": "CLOSED"}, format='json')
        assert resp.status_code == 200
        assert resp.json()['status'] == 'CLOSED'

    def test_closed_to_open_reopen_transition(self, admin_user, project):
        issue = IssueService.create_issue(project, admin_user, {"title": "Bug", "description": "Desc", "status": "CLOSED"})
        client = auth_client(admin_user)
        resp = client.patch(url_issue_detail(project.id, issue.id), {"status": "OPEN"}, format='json')
        assert resp.status_code == 200
        assert resp.json()['status'] == 'OPEN'

    def test_invalid_closed_to_resolved_transition_rejected(self, admin_user, project):
        issue = IssueService.create_issue(project, admin_user, {"title": "Bug", "description": "Desc", "status": "CLOSED"})
        client = auth_client(admin_user)
        resp = client.patch(url_issue_detail(project.id, issue.id), {"status": "RESOLVED"}, format='json')
        assert resp.status_code == 400
        assert "Cannot transition issue status from 'CLOSED' to 'RESOLVED'" in str(resp.json())

    def test_invalid_closed_to_in_progress_transition_rejected(self, admin_user, project):
        issue = IssueService.create_issue(project, admin_user, {"title": "Bug", "description": "Desc", "status": "CLOSED"})
        client = auth_client(admin_user)
        resp = client.patch(url_issue_detail(project.id, issue.id), {"status": "IN_PROGRESS"}, format='json')
        assert resp.status_code == 400

    def test_same_status_is_noop(self, admin_user, project):
        issue = IssueService.create_issue(project, admin_user, {"title": "Bug", "description": "Desc", "status": "OPEN"})
        client = auth_client(admin_user)
        resp = client.patch(url_issue_detail(project.id, issue.id), {"status": "OPEN"}, format='json')
        assert resp.status_code == 200
        assert resp.json()['status'] == 'OPEN'


# ===========================================================================
# E. Filtering, Searching, and Ordering Tests
# ===========================================================================

@pytest.mark.django_db
class TestFilteringAndSearch:

    @pytest.fixture(autouse=True)
    def setup_issues(self, admin_user, dev_user, project):
        self.i1 = IssueService.create_issue(project, admin_user, {
            "title": "Frontend navbar overflow",
            "description": "Navbar items wrap on mobile screen size.",
            "status": IssueStatus.OPEN,
            "priority": IssuePriority.HIGH,
            "severity": IssueSeverity.MAJOR,
            "category": IssueCategory.UI_FRONTEND,
            "assignee": dev_user,
        })
        self.i2 = IssueService.create_issue(project, admin_user, {
            "title": "Backend slow database query",
            "description": "Full table scan on users query.",
            "status": IssueStatus.IN_PROGRESS,
            "priority": IssuePriority.CRITICAL,
            "severity": IssueSeverity.CRITICAL,
            "category": IssueCategory.DATABASE,
            "assignee": admin_user,
        })
        self.i3 = IssueService.create_issue(project, admin_user, {
            "title": "API timeout on export",
            "description": "CSV export times out after 30 seconds.",
            "status": IssueStatus.RESOLVED,
            "priority": IssuePriority.LOW,
            "severity": IssueSeverity.MINOR,
            "category": IssueCategory.BACKEND_API,
        })

    def test_filter_by_status(self, admin_user, project):
        client = auth_client(admin_user)
        resp = client.get(f"{url_issues(project.id)}?status=IN_PROGRESS")
        assert resp.status_code == 200
        assert resp.json()['count'] == 1
        assert resp.json()['results'][0]['title'] == self.i2.title

    def test_filter_by_priority(self, admin_user, project):
        client = auth_client(admin_user)
        resp = client.get(f"{url_issues(project.id)}?priority=CRITICAL")
        assert resp.status_code == 200
        assert resp.json()['count'] == 1
        assert resp.json()['results'][0]['title'] == self.i2.title

    def test_filter_by_category(self, admin_user, project):
        client = auth_client(admin_user)
        resp = client.get(f"{url_issues(project.id)}?category=UI_FRONTEND")
        assert resp.status_code == 200
        assert resp.json()['count'] == 1
        assert resp.json()['results'][0]['title'] == self.i1.title

    def test_filter_by_assignee(self, admin_user, dev_user, project):
        client = auth_client(admin_user)
        resp = client.get(f"{url_issues(project.id)}?assignee_id={dev_user.id}")
        assert resp.status_code == 200
        assert resp.json()['count'] == 1
        assert resp.json()['results'][0]['title'] == self.i1.title

    def test_search_by_title(self, admin_user, project):
        client = auth_client(admin_user)
        resp = client.get(f"{url_issues(project.id)}?search=navbar")
        assert resp.status_code == 200
        assert resp.json()['count'] == 1
        assert resp.json()['results'][0]['title'] == self.i1.title

    def test_search_by_description(self, admin_user, project):
        client = auth_client(admin_user)
        resp = client.get(f"{url_issues(project.id)}?search=table+scan")
        assert resp.status_code == 200
        assert resp.json()['count'] == 1
        assert resp.json()['results'][0]['title'] == self.i2.title

    def test_search_by_issue_key(self, admin_user, project):
        client = auth_client(admin_user)
        resp = client.get(f"{url_issues(project.id)}?search=BTC-2")
        assert resp.status_code == 200
        assert resp.json()['count'] == 1
        assert resp.json()['results'][0]['issue_key'] == 'BTC-2'

    def test_ordering_created_at_ascending(self, admin_user, project):
        client = auth_client(admin_user)
        resp = client.get(f"{url_issues(project.id)}?ordering=created_at")
        assert resp.status_code == 200
        keys = [item['issue_key'] for item in resp.json()['results']]
        assert keys == ['BTC-1', 'BTC-2', 'BTC-3']


# ===========================================================================
# F. IssueHistory Audit Records Tests
# ===========================================================================

@pytest.mark.django_db
class TestIssueHistoryAudit:

    def test_creation_logs_history(self, admin_user, project):
        issue = IssueService.create_issue(project, admin_user, {"title": "New Bug", "description": "Desc"})
        client = auth_client(admin_user)
        resp = client.get(url_issue_history(project.id, issue.id))
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]['event_type'] == 'ISSUE_CREATED'
        assert data[0]['actor']['email'] == admin_user.email

    def test_status_update_logs_history(self, dev_user, admin_user, project):
        issue = IssueService.create_issue(project, admin_user, {"title": "New Bug", "description": "Desc"})
        client = auth_client(dev_user)
        client.patch(url_issue_detail(project.id, issue.id), {"status": "IN_PROGRESS"}, format='json')

        resp = client.get(url_issue_history(project.id, issue.id))
        data = resp.json()
        assert len(data) == 2
        status_event = data[1]
        assert status_event['event_type'] == 'STATUS_CHANGED'
        assert status_event['field_name'] == 'status'
        assert status_event['old_value'] == 'OPEN'
        assert status_event['new_value'] == 'IN_PROGRESS'
        assert status_event['actor']['email'] == dev_user.email

    def test_multiple_field_updates_log_separate_events(self, admin_user, dev_user, project):
        issue = IssueService.create_issue(project, admin_user, {"title": "New Bug", "description": "Desc"})
        client = auth_client(admin_user)
        client.patch(url_issue_detail(project.id, issue.id), {
            "title": "Renamed Bug",
            "priority": "CRITICAL",
            "assignee_id": str(dev_user.id),
        }, format='json')

        resp = client.get(url_issue_history(project.id, issue.id))
        data = resp.json()
        # 1 created + 3 field updates = 4
        assert len(data) == 4
        event_types = {e['event_type'] for e in data}
        assert 'ISSUE_CREATED' in event_types
        assert 'PRIORITY_CHANGED' in event_types
        assert 'ASSIGNEE_CHANGED' in event_types
        assert 'FIELD_UPDATED' in event_types

    def test_history_is_read_only_via_api(self, admin_user, project):
        issue = IssueService.create_issue(project, admin_user, {"title": "New Bug", "description": "Desc"})
        client = auth_client(admin_user)
        # Attempting POST/PUT/DELETE to history endpoint must return 405 Method Not Allowed
        post_resp = client.post(url_issue_history(project.id, issue.id), {"event_type": "HACK"})
        assert post_resp.status_code == 405
        del_resp = client.delete(url_issue_history(project.id, issue.id))
        assert del_resp.status_code == 405


# ===========================================================================
# G. Concurrency Safety Test
# ===========================================================================

@pytest.mark.django_db(transaction=True)
def test_concurrent_issue_creation_no_duplicate_keys():
    """
    Spawn 10 threads concurrently creating issues in the same project.
    Verify that ProjectService.generate_issue_key() (SELECT FOR UPDATE)
    ensures every issue receives a strictly unique sequential key.
    """
    creator = make_user("creator_conc@example.com", "creator_conc")
    project = ProjectService.create_project(
        name="Concurrent Issues Project", key="CIP", description="", creator=creator
    )

    created_keys = []
    errors = []
    lock = threading.Lock()

    def worker(i):
        try:
            issue = IssueService.create_issue(
                project=project,
                reporter=creator,
                validated_data={
                    "title": f"Concurrent Issue {i}",
                    "description": f"Testing concurrent creation thread {i}",
                    "status": IssueStatus.OPEN,
                    "priority": IssuePriority.MEDIUM,
                    "severity": IssueSeverity.MODERATE,
                    "category": IssueCategory.OTHER,
                }
            )
            with lock:
                created_keys.append(issue.issue_key)
        except Exception as exc:
            with lock:
                errors.append(str(exc))
        finally:
            from django.db import connection
            connection.close()

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors, f"Errors during concurrent issue creation: {errors}"
    assert len(created_keys) == 10
    assert len(set(created_keys)) == 10, f"Duplicate issue keys detected: {created_keys}"
    for key in created_keys:
        assert key.startswith('CIP-')
        num = int(key.split('-')[1])
        assert 1 <= num <= 10


@pytest.mark.django_db(transaction=True)
def test_concurrent_issue_updates_use_locked_state():
    """
    Verify that concurrent updates use SELECT FOR UPDATE to lock the issue row
    and reload the current state, ensuring RBAC and transition checks execute
    against the fresh database state.

    Scenario:
    - Reporter reports an OPEN issue.
    - Developer transitions issue to IN_PROGRESS.
    - Reporter concurrently attempts to edit the title.
    - When Developer commits first, Reporter's update must re-read status as IN_PROGRESS
      and fail with PermissionDenied (Reporters cannot edit issues that are not OPEN).
    """
    admin = make_user("admin_lock@example.com", "admin_lock")
    dev = make_user("dev_lock@example.com", "dev_lock")
    reporter = make_user("rep_lock@example.com", "rep_lock")

    proj = ProjectService.create_project(name="Lock Test Proj", key="LTP", description="", creator=admin)
    ProjectService.add_member(proj, dev, ProjectRole.DEVELOPER)
    ProjectService.add_member(proj, reporter, ProjectRole.REPORTER)

    issue = IssueService.create_issue(
        project=proj,
        reporter=reporter,
        validated_data={"title": "Original Title", "description": "Desc"}
    )
    assert issue.status == IssueStatus.OPEN

    dev_results = []
    rep_results = []
    rep_errors = []

    def dev_worker():
        try:
            IssueService.update_issue(issue, dev, {"status": IssueStatus.IN_PROGRESS})
            dev_results.append("IN_PROGRESS")
        finally:
            from django.db import connection
            connection.close()

    def rep_worker():
        try:
            IssueService.update_issue(issue, reporter, {"title": "Reporter Altered Title"})
            rep_results.append("UPDATED")
        except Exception as exc:
            rep_errors.append(exc)
        finally:
            from django.db import connection
            connection.close()

    t_dev = threading.Thread(target=dev_worker)
    t_rep = threading.Thread(target=rep_worker)

    # Start dev first so it acquires lock and transitions to IN_PROGRESS
    t_dev.start()
    t_dev.join()

    # Now rep thread runs against the committed state
    t_rep.start()
    t_rep.join()

    from rest_framework.exceptions import PermissionDenied
    assert dev_results == ["IN_PROGRESS"]
    assert len(rep_errors) == 1
    assert isinstance(rep_errors[0], PermissionDenied)
    assert "Reporters can only modify issues while in OPEN status" in str(rep_errors[0])

    # Final DB check
    issue.refresh_from_db()
    assert issue.status == IssueStatus.IN_PROGRESS
    assert issue.title == "Original Title"  # Title was not changed

