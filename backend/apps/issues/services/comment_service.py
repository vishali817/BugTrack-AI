"""
Comment Service for BugTrack AI.

Handles creation, editing, and deletion of issue comments with RBAC
enforcement and IssueHistory audit logging.
"""

from django.db import transaction
from django.core.exceptions import PermissionDenied

from apps.issues.models import Comment, Issue
from apps.issues.services.history_service import HistoryService
from apps.projects.models import ProjectMembership, ProjectRole


class CommentService:
    """
    Service for creating, updating, and deleting issue comments.

    RBAC Policy:
      - Any project member can create or view comments.
      - Only the comment author can edit their own comment.
      - The comment author or a project ADMIN can delete a comment.
    """

    @staticmethod
    def create_comment(issue: Issue, author, content: str) -> Comment:
        """
        Create a new comment on an issue and record an audit event.

        Args:
            issue: Target Issue instance.
            author: Authenticated User creating the comment.
            content: Non-empty comment text (validation is enforced in the
                     serializer layer; service trusts caller-validated input).

        Returns:
            The newly created Comment instance.
        """
        with transaction.atomic():
            comment = Comment.objects.create(
                issue=issue,
                author=author,
                content=content,
            )
            HistoryService.log_comment_added(issue, author, comment)

        return comment

    @staticmethod
    def update_comment(comment: Comment, actor, new_content: str) -> Comment:
        """
        Update a comment's content. Only the original author may edit.

        Args:
            comment: The Comment instance to update.
            actor: Authenticated User attempting the edit.
            new_content: Replacement comment text.

        Returns:
            The updated Comment instance.

        Raises:
            PermissionDenied: If the actor is not the comment author.
        """
        if comment.author_id != actor.pk:
            raise PermissionDenied(
                "You can only edit your own comments."
            )

        old_content = comment.content

        with transaction.atomic():
            comment.content = new_content
            comment.save(update_fields=['content', 'updated_at'])
            HistoryService.log_comment_modified(
                comment.issue, actor, old_content, new_content
            )

        return comment

    @staticmethod
    def delete_comment(comment: Comment, actor, project) -> None:
        """
        Delete a comment and record an audit event.

        RBAC:
          - The comment author can delete their own comment.
          - A project ADMIN can delete any comment in the project.

        Args:
            comment: The Comment instance to delete.
            actor: Authenticated User attempting the deletion.
            project: The Project the comment belongs to (used for RBAC check).

        Raises:
            PermissionDenied: If the actor does not have delete permission.
        """
        is_author = comment.author_id == actor.pk
        is_admin = ProjectMembership.objects.filter(
            project=project,
            user=actor,
            role=ProjectRole.ADMIN,
        ).exists()

        if not is_author and not is_admin:
            raise PermissionDenied(
                "You do not have permission to delete this comment. "
                "Only the comment author or a project ADMIN can delete comments."
            )

        content_snapshot = comment.content
        issue = comment.issue

        with transaction.atomic():
            comment.delete()
            HistoryService.log_comment_deleted(issue, actor, content_snapshot)
