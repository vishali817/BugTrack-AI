"""
Phase 3 Integration Tests — Project and Membership Management APIs.

Covers:
  - Project creation (success, duplicate key, auto-uppercase, validation)
  - Project listing and retrieval (member-only access, isolation)
  - Project update (admin only, key immutability)
  - Project deletion (admin only, cascade)
  - Member add (success, duplicate, invalid role, non-existent user)
  - Member listing (member-only)
  - Member role update (success, last-admin protection, invalid role)
  - Member removal (success, last-admin protection)
  - Cross-project isolation
  - Sequential issue key generation (sequential, project-scoped, concurrent safety)
  - Transaction rollback behaviour for key generation
"""

import threading
import pytest
from django.urls import reverse
from django.test import Client
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken
from django.db import transaction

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
    """Return an APIClient authenticated as the given user via Bearer token."""
    client = APIClient()
    refresh = RefreshToken.for_user(user)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {str(refresh.access_token)}")
    return client


@pytest.fixture
def admin_user(db):
    return make_user("admin@example.com", "admin_user")


@pytest.fixture
def dev_user(db):
    return make_user("dev@example.com", "dev_user")


@pytest.fixture
def reporter_user(db):
    return make_user("reporter@example.com", "reporter_user")


@pytest.fixture
def outsider_user(db):
    return make_user("outsider@example.com", "outsider_user")


@pytest.fixture
def project(db, admin_user):
    """Project with admin_user as ADMIN."""
    return ProjectService.create_project(
        name="Alpha Project",
        key="ALPHA",
        description="Integration test project",
        creator=admin_user,
    )


@pytest.fixture
def project_with_members(db, project, dev_user, reporter_user):
    """Extends project fixture with dev and reporter members."""
    ProjectService.add_member(project=project, user=dev_user, role=ProjectRole.DEVELOPER)
    ProjectService.add_member(project=project, user=reporter_user, role=ProjectRole.REPORTER)
    return project


# ---------------------------------------------------------------------------
# Helper URL builders (avoid hardcoding)
# ---------------------------------------------------------------------------

def url_list():
    return "/api/v1/projects/"


def url_detail(project_id):
    return f"/api/v1/projects/{project_id}/"


def url_members(project_id):
    return f"/api/v1/projects/{project_id}/members/"


def url_member_detail(project_id, user_id):
    return f"/api/v1/projects/{project_id}/members/{user_id}/"


# ===========================================================================
# A. Project Creation Tests
# ===========================================================================

@pytest.mark.django_db
class TestProjectCreation:

    def test_create_project_success(self, admin_user):
        client = auth_client(admin_user)
        resp = client.post(url_list(), {
            "name": "New Project",
            "key": "NP",
            "description": "A fresh project",
        }, format='json')
        assert resp.status_code == 201
        data = resp.json()
        assert data['key'] == 'NP'
        assert data['name'] == 'New Project'
        # Creator should automatically be a member
        assert Project.objects.filter(key='NP').exists()
        assert ProjectMembership.objects.filter(
            project__key='NP', user=admin_user, role=ProjectRole.ADMIN
        ).exists()

    def test_create_project_key_auto_uppercased(self, admin_user):
        client = auth_client(admin_user)
        resp = client.post(url_list(), {"name": "Lowercase Key", "key": "lkp"}, format='json')
        assert resp.status_code == 201
        assert resp.json()['key'] == 'LKP'

    def test_create_project_duplicate_key_rejected(self, admin_user, project):
        client = auth_client(admin_user)
        resp = client.post(url_list(), {"name": "Dupe", "key": "ALPHA"}, format='json')
        assert resp.status_code == 400

    def test_create_project_key_too_short(self, admin_user):
        client = auth_client(admin_user)
        resp = client.post(url_list(), {"name": "Short Key Project", "key": "X"}, format='json')
        assert resp.status_code == 400

    def test_create_project_key_too_long(self, admin_user):
        client = auth_client(admin_user)
        resp = client.post(url_list(), {"name": "Long Key Project", "key": "TOOLONGKEY123"}, format='json')
        assert resp.status_code == 400

    def test_create_project_key_with_numbers_rejected(self, admin_user):
        client = auth_client(admin_user)
        resp = client.post(url_list(), {"name": "Invalid Key", "key": "K3Y"}, format='json')
        assert resp.status_code == 400

    def test_create_project_name_too_short(self, admin_user):
        client = auth_client(admin_user)
        resp = client.post(url_list(), {"name": "AB", "key": "AB"}, format='json')
        assert resp.status_code == 400

    def test_create_project_unauthenticated(self, api_client):
        resp = api_client.post(url_list(), {"name": "Anon Project", "key": "ANON"}, format='json')
        assert resp.status_code == 401


# ===========================================================================
# B. Project Listing and Retrieval
# ===========================================================================

@pytest.mark.django_db
class TestProjectListAndRetrieve:

    def test_list_returns_only_user_projects(self, admin_user, outsider_user, project):
        # admin_user is a member; outsider_user is not
        admin_client = auth_client(admin_user)
        outsider_client = auth_client(outsider_user)

        admin_resp = admin_client.get(url_list())
        outsider_resp = outsider_client.get(url_list())

        assert admin_resp.status_code == 200
        assert len(admin_resp.json()) == 1

        assert outsider_resp.status_code == 200
        assert len(outsider_resp.json()) == 0  # outsider sees nothing

    def test_retrieve_project_as_member(self, admin_user, project):
        client = auth_client(admin_user)
        resp = client.get(url_detail(project.id))
        assert resp.status_code == 200
        assert resp.json()['key'] == 'ALPHA'

    def test_retrieve_project_as_nonmember_returns_404(self, outsider_user, project):
        client = auth_client(outsider_user)
        resp = client.get(url_detail(project.id))
        assert resp.status_code == 404

    def test_retrieve_project_unauthenticated(self, api_client, project):
        resp = api_client.get(url_detail(project.id))
        assert resp.status_code == 401

    def test_list_includes_your_role(self, admin_user, project):
        client = auth_client(admin_user)
        resp = client.get(url_list())
        assert resp.status_code == 200
        assert resp.json()[0]['your_role'] == ProjectRole.ADMIN

    def test_list_multiple_projects(self, admin_user):
        ProjectService.create_project(name="Project One", key="ONE", description="", creator=admin_user)
        ProjectService.create_project(name="Project Two", key="TWO", description="", creator=admin_user)
        client = auth_client(admin_user)
        resp = client.get(url_list())
        assert resp.status_code == 200
        assert len(resp.json()) == 2


# ===========================================================================
# C. Project Update
# ===========================================================================

@pytest.mark.django_db
class TestProjectUpdate:

    def test_admin_can_update_project_name(self, admin_user, project):
        client = auth_client(admin_user)
        resp = client.patch(url_detail(project.id), {"name": "Renamed Project"}, format='json')
        assert resp.status_code == 200
        assert resp.json()['name'] == 'Renamed Project'
        project.refresh_from_db()
        assert project.name == 'Renamed Project'

    def test_admin_can_update_description(self, admin_user, project):
        client = auth_client(admin_user)
        resp = client.patch(url_detail(project.id), {"description": "Updated desc"}, format='json')
        assert resp.status_code == 200
        assert resp.json()['description'] == 'Updated desc'

    def test_cannot_change_project_key_after_creation(self, admin_user, project):
        client = auth_client(admin_user)
        resp = client.patch(url_detail(project.id), {"key": "NEWKEY"}, format='json')
        assert resp.status_code == 400

    def test_developer_cannot_update_project(self, dev_user, project_with_members):
        client = auth_client(dev_user)
        resp = client.patch(url_detail(project_with_members.id), {"name": "Hacked"}, format='json')
        assert resp.status_code == 403

    def test_reporter_cannot_update_project(self, reporter_user, project_with_members):
        client = auth_client(reporter_user)
        resp = client.patch(url_detail(project_with_members.id), {"name": "Hacked"}, format='json')
        assert resp.status_code == 403

    def test_nonmember_update_returns_404(self, outsider_user, project):
        client = auth_client(outsider_user)
        resp = client.patch(url_detail(project.id), {"name": "Hacked"}, format='json')
        assert resp.status_code == 404


# ===========================================================================
# D. Project Deletion
# ===========================================================================

@pytest.mark.django_db
class TestProjectDeletion:

    def test_admin_can_delete_project(self, admin_user, project):
        client = auth_client(admin_user)
        project_id = project.id
        resp = client.delete(url_detail(project_id))
        assert resp.status_code == 200
        assert not Project.objects.filter(id=project_id).exists()

    def test_delete_cascades_memberships(self, admin_user, project, dev_user):
        ProjectService.add_member(project=project, user=dev_user, role=ProjectRole.DEVELOPER)
        project_id = project.id
        client = auth_client(admin_user)
        client.delete(url_detail(project_id))
        assert not ProjectMembership.objects.filter(project_id=project_id).exists()

    def test_developer_cannot_delete_project(self, dev_user, project_with_members):
        client = auth_client(dev_user)
        resp = client.delete(url_detail(project_with_members.id))
        assert resp.status_code == 403

    def test_nonmember_delete_returns_404(self, outsider_user, project):
        client = auth_client(outsider_user)
        resp = client.delete(url_detail(project.id))
        assert resp.status_code == 404


# ===========================================================================
# E. Membership — Add Member
# ===========================================================================

@pytest.mark.django_db
class TestAddMember:

    def test_admin_can_add_developer(self, admin_user, dev_user, project):
        client = auth_client(admin_user)
        resp = client.post(url_members(project.id), {
            "email": dev_user.email,
            "role": "DEVELOPER",
        }, format='json')
        assert resp.status_code == 201
        assert ProjectMembership.objects.filter(
            project=project, user=dev_user, role=ProjectRole.DEVELOPER
        ).exists()

    def test_admin_can_add_reporter(self, admin_user, reporter_user, project):
        client = auth_client(admin_user)
        resp = client.post(url_members(project.id), {
            "email": reporter_user.email,
            "role": "REPORTER",
        }, format='json')
        assert resp.status_code == 201

    def test_admin_can_add_another_admin(self, admin_user, dev_user, project):
        client = auth_client(admin_user)
        resp = client.post(url_members(project.id), {
            "email": dev_user.email,
            "role": "ADMIN",
        }, format='json')
        assert resp.status_code == 201

    def test_duplicate_membership_rejected(self, admin_user, project):
        client = auth_client(admin_user)
        # Admin user is already a member of the project
        resp = client.post(url_members(project.id), {
            "email": admin_user.email,
            "role": "DEVELOPER",
        }, format='json')
        assert resp.status_code == 400

    def test_add_nonexistent_user_rejected(self, admin_user, project):
        client = auth_client(admin_user)
        resp = client.post(url_members(project.id), {
            "email": "ghost@nowhere.com",
            "role": "DEVELOPER",
        }, format='json')
        assert resp.status_code == 400

    def test_invalid_role_rejected(self, admin_user, dev_user, project):
        client = auth_client(admin_user)
        resp = client.post(url_members(project.id), {
            "email": dev_user.email,
            "role": "SUPERUSER",
        }, format='json')
        assert resp.status_code == 400

    def test_developer_cannot_add_member(self, dev_user, project_with_members):
        client = auth_client(dev_user)
        new_user = make_user("newuser@example.com", "newuser")
        resp = client.post(url_members(project_with_members.id), {
            "email": new_user.email,
            "role": "REPORTER",
        }, format='json')
        assert resp.status_code == 403

    def test_nonmember_cannot_add_member(self, outsider_user, project):
        client = auth_client(outsider_user)
        resp = client.post(url_members(project.id), {
            "email": outsider_user.email,
            "role": "REPORTER",
        }, format='json')
        assert resp.status_code == 404


# ===========================================================================
# F. Membership — List Members
# ===========================================================================

@pytest.mark.django_db
class TestListMembers:

    def test_any_member_can_list_members(self, reporter_user, project_with_members):
        client = auth_client(reporter_user)
        resp = client.get(url_members(project_with_members.id))
        assert resp.status_code == 200
        # admin + dev + reporter = 3
        assert len(resp.json()) == 3

    def test_nonmember_cannot_list_members(self, outsider_user, project):
        client = auth_client(outsider_user)
        resp = client.get(url_members(project.id))
        assert resp.status_code == 404

    def test_member_detail_response_shape(self, admin_user, project):
        client = auth_client(admin_user)
        resp = client.get(url_members(project.id))
        assert resp.status_code == 200
        member = resp.json()[0]
        assert 'user' in member
        assert 'role' in member
        assert 'joined_at' in member
        assert 'email' in member['user']


# ===========================================================================
# G. Membership — Get Member Detail
# ===========================================================================

@pytest.mark.django_db
class TestMemberDetail:

    def test_any_member_can_get_member_detail(self, reporter_user, admin_user, project_with_members):
        client = auth_client(reporter_user)
        resp = client.get(url_member_detail(project_with_members.id, admin_user.id))
        assert resp.status_code == 200
        assert resp.json()['role'] == ProjectRole.ADMIN

    def test_nonmember_cannot_get_member_detail(self, outsider_user, admin_user, project):
        client = auth_client(outsider_user)
        resp = client.get(url_member_detail(project.id, admin_user.id))
        assert resp.status_code == 404


# ===========================================================================
# H. Membership — Update Role
# ===========================================================================

@pytest.mark.django_db
class TestUpdateMemberRole:

    def test_admin_can_promote_developer_to_admin(self, admin_user, dev_user, project_with_members):
        client = auth_client(admin_user)
        resp = client.patch(url_member_detail(project_with_members.id, dev_user.id), {
            "role": "ADMIN"
        }, format='json')
        assert resp.status_code == 200
        assert resp.json()['role'] == 'ADMIN'
        assert ProjectMembership.objects.get(
            project=project_with_members, user=dev_user
        ).role == ProjectRole.ADMIN

    def test_admin_can_demote_non_last_admin(self, admin_user, dev_user, project_with_members):
        # Promote dev_user to admin first
        ProjectMembership.objects.filter(
            project=project_with_members, user=dev_user
        ).update(role=ProjectRole.ADMIN)
        # Now demote dev_user — admin_user is still an admin
        client = auth_client(admin_user)
        resp = client.patch(url_member_detail(project_with_members.id, dev_user.id), {
            "role": "DEVELOPER"
        }, format='json')
        assert resp.status_code == 200

    def test_last_admin_cannot_be_demoted(self, admin_user, project):
        """admin_user is the ONLY admin — demotion must be blocked."""
        client = auth_client(admin_user)
        resp = client.patch(url_member_detail(project.id, admin_user.id), {
            "role": "DEVELOPER"
        }, format='json')
        assert resp.status_code == 403

    def test_developer_cannot_update_role(self, dev_user, reporter_user, project_with_members):
        client = auth_client(dev_user)
        resp = client.patch(url_member_detail(project_with_members.id, reporter_user.id), {
            "role": "DEVELOPER"
        }, format='json')
        assert resp.status_code == 403

    def test_invalid_role_update_rejected(self, admin_user, dev_user, project_with_members):
        client = auth_client(admin_user)
        resp = client.patch(url_member_detail(project_with_members.id, dev_user.id), {
            "role": "GOD"
        }, format='json')
        assert resp.status_code == 400


# ===========================================================================
# I. Membership — Remove Member
# ===========================================================================

@pytest.mark.django_db
class TestRemoveMember:

    def test_admin_can_remove_developer(self, admin_user, dev_user, project_with_members):
        client = auth_client(admin_user)
        resp = client.delete(url_member_detail(project_with_members.id, dev_user.id))
        assert resp.status_code == 200
        assert not ProjectMembership.objects.filter(
            project=project_with_members, user=dev_user
        ).exists()

    def test_last_admin_cannot_be_removed(self, admin_user, project):
        client = auth_client(admin_user)
        resp = client.delete(url_member_detail(project.id, admin_user.id))
        assert resp.status_code == 403

    def test_removing_one_of_two_admins_allowed(self, admin_user, dev_user, project_with_members):
        # Promote dev_user to admin — now two admins
        ProjectMembership.objects.filter(
            project=project_with_members, user=dev_user
        ).update(role=ProjectRole.ADMIN)
        client = auth_client(admin_user)
        resp = client.delete(url_member_detail(project_with_members.id, dev_user.id))
        assert resp.status_code == 200

    def test_developer_cannot_remove_member(self, dev_user, reporter_user, project_with_members):
        client = auth_client(dev_user)
        resp = client.delete(url_member_detail(project_with_members.id, reporter_user.id))
        assert resp.status_code == 403

    def test_nonmember_remove_returns_404(self, outsider_user, dev_user, project_with_members):
        client = auth_client(outsider_user)
        resp = client.delete(url_member_detail(project_with_members.id, dev_user.id))
        assert resp.status_code == 404


# ===========================================================================
# J. Cross-Project Isolation
# ===========================================================================

@pytest.mark.django_db
class TestCrossProjectIsolation:

    def test_member_of_one_project_cannot_access_another(self, admin_user, outsider_user):
        """admin_user owns project A; outsider_user owns project B.
           Each should be invisible to the other."""
        project_a = ProjectService.create_project("Project A", "PRJA", "", admin_user)
        project_b = ProjectService.create_project("Project B", "PRJB", "", outsider_user)

        admin_client = auth_client(admin_user)
        outsider_client = auth_client(outsider_user)

        # admin_user cannot see project_b
        assert admin_client.get(url_detail(project_b.id)).status_code == 404
        # outsider_user cannot see project_a
        assert outsider_client.get(url_detail(project_a.id)).status_code == 404

        # List endpoints must only show own project
        assert len(admin_client.get(url_list()).json()) == 1
        assert len(outsider_client.get(url_list()).json()) == 1


# ===========================================================================
# K. Sequential Issue Key Generation
# ===========================================================================

@pytest.mark.django_db
class TestIssueKeyGeneration:

    def test_first_key_is_project_key_dash_one(self, project):
        key = ProjectService.generate_issue_key(project.id)
        assert key == 'ALPHA-1'

    def test_keys_are_sequential(self, project):
        keys = [ProjectService.generate_issue_key(project.id) for _ in range(5)]
        assert keys == ['ALPHA-1', 'ALPHA-2', 'ALPHA-3', 'ALPHA-4', 'ALPHA-5']

    def test_keys_are_project_scoped(self, admin_user):
        project_x = ProjectService.create_project("Project X", "PX", "", admin_user)
        project_y = ProjectService.create_project("Project Y", "PY", "", admin_user)

        key_x1 = ProjectService.generate_issue_key(project_x.id)
        key_y1 = ProjectService.generate_issue_key(project_y.id)
        key_x2 = ProjectService.generate_issue_key(project_x.id)

        assert key_x1 == 'PX-1'
        assert key_y1 == 'PY-1'   # Separate counter, starts at 1
        assert key_x2 == 'PX-2'   # Continues X counter independently

    def test_counter_persists_in_database(self, project):
        ProjectService.generate_issue_key(project.id)
        ProjectService.generate_issue_key(project.id)
        project.refresh_from_db()
        assert project.issue_counter == 2

    def test_nonexistent_project_raises(self, db):
        import uuid
        with pytest.raises(Exception):  # Project.DoesNotExist
            ProjectService.generate_issue_key(uuid.uuid4())

    def test_key_generation_rollback_does_not_persist_counter(self, project):
        """
        If the outer transaction is rolled back after generate_issue_key(),
        the counter increment is also rolled back — no gaps introduced.
        Note: generate_issue_key itself is atomic, but the CALLER'S transaction
        wrapping it determines whether it ultimately commits.
        """
        original_counter = project.issue_counter  # 0

        try:
            with transaction.atomic():
                key = ProjectService.generate_issue_key(project.id)
                assert key == 'ALPHA-1'
                # Force rollback
                raise ValueError("Simulated failure mid-transaction")
        except ValueError:
            pass

        project.refresh_from_db()
        # Counter must be back to 0 — the rollback undid the increment.
        assert project.issue_counter == original_counter


# ===========================================================================
# L. Concurrent Issue Key Generation (transaction=True required for threads)
# ===========================================================================

@pytest.mark.django_db(transaction=True)
def test_concurrent_key_generation_no_duplicates():
    """
    Spawn 10 threads each generating one issue key simultaneously.
    Uses SELECT FOR UPDATE row locking — every generated key must be unique.

    Must be a standalone function (not a class method) with transaction=True
    so that committed data is visible to spawned threads, each of which opens
    its own PostgreSQL connection. The standard `db` fixture wraps data in a
    rolled-back savepoint that threads cannot see.
    """
    creator = make_user("conc_admin@example.com", "conc_admin")
    project = ProjectService.create_project(
        name="Concurrent Test", key="CONC", description="", creator=creator
    )

    generated_keys = []
    errors = []
    lock = threading.Lock()

    def generate():
        try:
            key = ProjectService.generate_issue_key(project.id)
            with lock:
                generated_keys.append(key)
        except Exception as exc:
            with lock:
                errors.append(str(exc))
        finally:
            # Return the per-thread connection to the pool.
            from django.db import connection
            connection.close()

    threads = [threading.Thread(target=generate) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors, f"Errors during concurrent generation: {errors}"
    assert len(generated_keys) == 10
    assert len(set(generated_keys)) == 10, f"Duplicate keys detected: {generated_keys}"
    for key in generated_keys:
        assert key.startswith('CONC-')
        number = int(key.split('-')[1])
        assert 1 <= number <= 10


@pytest.mark.django_db(transaction=True)
def test_concurrent_last_admin_removal_protection():
    """
    Verify that concurrent attempts to remove the last administrators cannot
    leave a project with zero admins.
    
    Setup: Project with exactly 2 admins (Admin A and Admin B).
    Action: Two simultaneous threads concurrently attempt to remove Admin A and Admin B.
    Expectation: SELECT FOR UPDATE on the project serializes the checks, so exactly
    one removal succeeds and the other is rejected with PermissionDenied.
    Result: Exactly 1 admin remains in the project.
    """
    admin_a = make_user("admin_a_conc@example.com", "admin_a_conc")
    admin_b = make_user("admin_b_conc@example.com", "admin_b_conc")

    project = ProjectService.create_project(
        name="Concurrent Admin Guard", key="CAG", description="", creator=admin_a
    )
    ProjectService.add_member(project=project, user=admin_b, role=ProjectRole.ADMIN)

    assert ProjectMembership.objects.filter(project=project, role=ProjectRole.ADMIN).count() == 2

    results = []
    errors = []
    lock = threading.Lock()

    def remove_worker(target_user):
        try:
            ProjectService.remove_member(project=project, user=target_user)
            with lock:
                results.append(f"Successfully removed {target_user.username}")
        except Exception as exc:
            with lock:
                errors.append(exc)
        finally:
            from django.db import connection
            connection.close()

    t1 = threading.Thread(target=remove_worker, args=(admin_a,))
    t2 = threading.Thread(target=remove_worker, args=(admin_b,))

    t1.start()
    t2.start()
    t1.join()
    t2.join()

    from rest_framework.exceptions import PermissionDenied
    # Exactly one removal must succeed and one must be blocked by the last-admin guard
    assert len(results) == 1, f"Expected 1 success, got {results}"
    assert len(errors) == 1, f"Expected 1 error, got {errors}"
    assert isinstance(errors[0], PermissionDenied)

    # Database must still have exactly 1 admin
    remaining_admins = ProjectMembership.objects.filter(project=project, role=ProjectRole.ADMIN).count()
    assert remaining_admins == 1, f"Expected 1 remaining admin, found {remaining_admins}"
