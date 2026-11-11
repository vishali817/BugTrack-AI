"""
Tests for Relational Model Constraints, Project Key, Issue Key,
and Embedding Versioning constraints.

Note on PostgreSQL transaction handling:
Any intentional IntegrityError inside a test must be wrapped in
`with transaction.atomic():` to create a savepoint. When the error
occurs, PostgreSQL rolls back only to the savepoint, keeping the outer
test transaction intact for subsequent assertions.
"""

import pytest
from django.db import IntegrityError, transaction
from django.contrib.auth import get_user_model
from apps.projects.models import Project, ProjectMembership, ProjectRole
from apps.issues.models import Issue, IssueStatus, IssuePriority, IssueSeverity
from apps.ai_assistant.models import IssueEmbedding
from apps.github_sync.models import GitHubRepoConnection, ExternalIssueReference

User = get_user_model()

@pytest.fixture
def author(db):
    return User.objects.create_user(
        email="author@example.com",
        username="author",
        password="Password123!"
    )

@pytest.fixture
def project_alpha(db, author):
    return Project.objects.create(key="ALPHA", name="Project Alpha", created_by=author)

@pytest.fixture
def project_beta(db, author):
    return Project.objects.create(key="BETA", name="Project Beta", created_by=author)


@pytest.mark.django_db
class TestModelConstraints:

    def test_project_key_uniqueness(self, author, project_alpha):
        """Project keys are globally unique across the platform."""
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Project.objects.create(key="ALPHA", name="Duplicate Alpha", created_by=author)

    def test_project_key_uppercasing(self, author):
        """Project keys are automatically stored in uppercase."""
        proj = Project.objects.create(key="lower", name="Lower Project", created_by=author)
        assert proj.key == "LOWER"

    def test_project_membership_uniqueness(self, author, project_alpha):
        """A user can hold only one membership per project."""
        ProjectMembership.objects.create(project=project_alpha, user=author, role=ProjectRole.ADMIN)
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                ProjectMembership.objects.create(project=project_alpha, user=author, role=ProjectRole.DEVELOPER)

    def test_issue_key_project_scoped_uniqueness(self, author, project_alpha, project_beta):
        """
        Issue keys are unique within a project (UNIQUE(project_id, issue_key)).
        Identical issue key values are permitted across different projects.
        """
        Issue.objects.create(
            project=project_alpha,
            issue_key="ALPHA-1",
            title="Alpha issue 1",
            description="Details",
            reporter=author
        )

        # Duplicate issue_key within same project must raise
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Issue.objects.create(
                    project=project_alpha,
                    issue_key="ALPHA-1",
                    title="Duplicate key in Alpha",
                    description="Details",
                    reporter=author
                )

        # Same issue_key value in a *different* project is permitted
        beta_issue = Issue.objects.create(
            project=project_beta,
            issue_key="ALPHA-1",
            title="Same key name, different project",
            description="Details",
            reporter=author
        )
        assert beta_issue.id is not None

    def test_issue_embedding_composite_uniqueness(self, author, project_alpha):
        """
        UNIQUE(issue, model_name, model_version) allows multiple model
        versions per issue but blocks exact duplicates.
        """
        issue = Issue.objects.create(
            project=project_alpha,
            issue_key="ALPHA-10",
            title="Embedding issue",
            description="Details",
            reporter=author
        )

        IssueEmbedding.objects.create(
            issue=issue,
            model_name="tfidf-ngram",
            model_version="1.0.0",
            vocabulary_signature="abc123hash",
            vector_dimension=500,
            vector_data={"indices": [1, 2], "values": [0.5, 0.8]}
        )

        # Same (issue, model_name, model_version) tuple must raise
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                IssueEmbedding.objects.create(
                    issue=issue,
                    model_name="tfidf-ngram",
                    model_version="1.0.0",
                    vocabulary_signature="different_hash",
                    vector_dimension=500,
                    vector_data={"indices": [1], "values": [0.5]}
                )

        # Different model_version for same issue is permitted
        emb_v2 = IssueEmbedding.objects.create(
            issue=issue,
            model_name="tfidf-ngram",
            model_version="2.0.0",
            vocabulary_signature="newhash456",
            vector_dimension=600,
            vector_data={"indices": [1, 3], "values": [0.6, 0.9]}
        )
        assert emb_v2.id is not None

    def test_external_issue_reference_repo_scoping(self, author, project_alpha, project_beta):
        """
        ExternalIssueReference uniqueness is scoped to the repository connection
        (UNIQUE(repo_connection, external_issue_id)). Same external_issue_id is
        allowed under a different repo_connection.
        """
        issue1 = Issue.objects.create(
            project=project_alpha, issue_key="ALPHA-20",
            title="I1", description="D", reporter=author
        )
        issue2 = Issue.objects.create(
            project=project_alpha, issue_key="ALPHA-21",
            title="I2", description="D", reporter=author
        )

        conn1 = GitHubRepoConnection.objects.create(
            project=project_alpha, repo_owner="org",
            repo_name="repo1", encrypted_token="token"
        )
        conn2 = GitHubRepoConnection.objects.create(
            project=project_beta, repo_owner="org",
            repo_name="repo2", encrypted_token="token"
        )

        ExternalIssueReference.objects.create(
            repo_connection=conn1,
            issue=issue1,
            external_issue_id=999,
            external_issue_number=1,
            external_url="https://github.com/org/repo1/issues/1"
        )

        # Duplicate external_issue_id within same repo connection must raise
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                ExternalIssueReference.objects.create(
                    repo_connection=conn1,
                    issue=issue2,
                    external_issue_id=999,
                    external_issue_number=2,
                    external_url="https://github.com/org/repo1/issues/2"
                )

        # Same external_issue_id under a *different* repo connection is permitted
        ref2 = ExternalIssueReference.objects.create(
            repo_connection=conn2,
            issue=issue2,
            external_issue_id=999,
            external_issue_number=1,
            external_url="https://github.com/org/repo2/issues/1"
        )
        assert ref2.id is not None
