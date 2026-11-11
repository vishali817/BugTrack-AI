"""
Serializers for BugTrack AI Issues and Audit History.

Handles representation and validation for:
- Issue listing, detail retrieval, creation, and partial updates
- Audit history events (read-only)
- Comments (CRUD)
- Attachments (upload metadata and read-only detail)
"""

from rest_framework import serializers
from django.contrib.auth import get_user_model

from apps.issues.models import (
    Issue,
    IssueStatus,
    IssuePriority,
    IssueSeverity,
    IssueCategory,
    IssueHistory,
    Label,
    Comment,
    Attachment,
)

User = get_user_model()


# ---------------------------------------------------------------------------
# Shared user summary
# ---------------------------------------------------------------------------

class IssueUserSummarySerializer(serializers.ModelSerializer):
    """Minimal representation of a user linked to an issue (reporter/assignee/actor)."""
    full_name = serializers.ReadOnlyField()

    class Meta:
        model = User
        fields = ['id', 'email', 'username', 'full_name', 'avatar_url']
        read_only_fields = ['id', 'email', 'username', 'full_name', 'avatar_url']


# ---------------------------------------------------------------------------
# Label
# ---------------------------------------------------------------------------

class LabelSerializer(serializers.ModelSerializer):
    """Serializer for project labels."""
    class Meta:
        model = Label
        fields = ['id', 'name', 'color_hex']
        read_only_fields = ['id', 'name', 'color_hex']


# ---------------------------------------------------------------------------
# Issue serializers
# ---------------------------------------------------------------------------

class IssueListSerializer(serializers.ModelSerializer):
    """
    Lightweight issue representation for paginated list endpoints and Kanban cards.
    """
    reporter = IssueUserSummarySerializer(read_only=True)
    assignee = IssueUserSummarySerializer(read_only=True)

    class Meta:
        model = Issue
        fields = [
            'id',
            'issue_key',
            'title',
            'status',
            'priority',
            'severity',
            'category',
            'reporter',
            'assignee',
            'created_at',
            'updated_at',
        ]
        read_only_fields = [
            'id', 'issue_key', 'title', 'status', 'priority', 'severity',
            'category', 'reporter', 'assignee', 'created_at', 'updated_at',
        ]


class IssueDetailSerializer(serializers.ModelSerializer):
    """
    Comprehensive issue representation including full text descriptions,
    reproduction steps, label associations, and history event count.
    """
    reporter = IssueUserSummarySerializer(read_only=True)
    assignee = IssueUserSummarySerializer(read_only=True)
    labels = LabelSerializer(many=True, read_only=True)
    project_key = serializers.CharField(source='project.key', read_only=True)
    history_count = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Issue
        fields = [
            'id',
            'issue_key',
            'project_id',
            'project_key',
            'title',
            'description',
            'steps_to_reproduce',
            'expected_behavior',
            'actual_behavior',
            'status',
            'priority',
            'severity',
            'category',
            'reporter',
            'assignee',
            'labels',
            'history_count',
            'created_at',
            'updated_at',
        ]
        read_only_fields = [
            'id', 'issue_key', 'project_id', 'project_key', 'title',
            'description', 'steps_to_reproduce', 'expected_behavior',
            'actual_behavior', 'status', 'priority', 'severity', 'category',
            'reporter', 'assignee', 'labels', 'history_count', 'created_at', 'updated_at',
        ]

    def get_history_count(self, obj):
        return obj.history.count()


class IssueCreateSerializer(serializers.Serializer):
    """
    Input validation serializer for issue creation.
    Strictly forbids client-supplied keys, project IDs, or internal counters.
    """
    title = serializers.CharField(
        max_length=255,
        min_length=3,
        help_text="Concise summary of the defect (3–255 characters)."
    )
    description = serializers.CharField(
        min_length=5,
        help_text="Detailed description of the bug or feature request."
    )
    steps_to_reproduce = serializers.CharField(
        required=False,
        allow_blank=True,
        default=''
    )
    expected_behavior = serializers.CharField(
        required=False,
        allow_blank=True,
        default=''
    )
    actual_behavior = serializers.CharField(
        required=False,
        allow_blank=True,
        default=''
    )
    status = serializers.ChoiceField(
        choices=IssueStatus.choices,
        default=IssueStatus.OPEN,
        required=False
    )
    priority = serializers.ChoiceField(
        choices=IssuePriority.choices,
        default=IssuePriority.MEDIUM,
        required=False
    )
    severity = serializers.ChoiceField(
        choices=IssueSeverity.choices,
        default=IssueSeverity.MODERATE,
        required=False
    )
    category = serializers.ChoiceField(
        choices=IssueCategory.choices,
        default=IssueCategory.OTHER,
        required=False
    )
    assignee_id = serializers.UUIDField(
        required=False,
        allow_null=True,
        default=None,
        help_text="UUID of the assigned team member (must belong to this project)."
    )

    def validate_title(self, value):
        trimmed = value.strip()
        if len(trimmed) < 3:
            raise serializers.ValidationError("Title must be at least 3 characters long.")
        return trimmed

    def validate_assignee_id(self, value):
        if value is None:
            return None
        try:
            return User.objects.get(pk=value, is_active=True)
        except User.DoesNotExist:
            raise serializers.ValidationError("Assigned user does not exist or is inactive.")

    def to_internal_value(self, data):
        ret = super().to_internal_value(data)
        # Rename assignee_id to assignee model instance for domain service
        if 'assignee_id' in ret:
            ret['assignee'] = ret.pop('assignee_id')
        return ret


class IssueUpdateSerializer(serializers.Serializer):
    """
    Input validation serializer for partial issue updates.
    """
    title = serializers.CharField(
        max_length=255,
        min_length=3,
        required=False
    )
    description = serializers.CharField(
        min_length=5,
        required=False
    )
    steps_to_reproduce = serializers.CharField(
        required=False,
        allow_blank=True
    )
    expected_behavior = serializers.CharField(
        required=False,
        allow_blank=True
    )
    actual_behavior = serializers.CharField(
        required=False,
        allow_blank=True
    )
    status = serializers.ChoiceField(
        choices=IssueStatus.choices,
        required=False
    )
    priority = serializers.ChoiceField(
        choices=IssuePriority.choices,
        required=False
    )
    severity = serializers.ChoiceField(
        choices=IssueSeverity.choices,
        required=False
    )
    category = serializers.ChoiceField(
        choices=IssueCategory.choices,
        required=False
    )
    assignee_id = serializers.UUIDField(
        required=False,
        allow_null=True,
        help_text="UUID of the assignee or null to unassign."
    )

    def validate_title(self, value):
        trimmed = value.strip()
        if len(trimmed) < 3:
            raise serializers.ValidationError("Title must be at least 3 characters long.")
        return trimmed

    def validate_assignee_id(self, value):
        if value is None:
            return None
        try:
            return User.objects.get(pk=value, is_active=True)
        except User.DoesNotExist:
            raise serializers.ValidationError("Assigned user does not exist or is inactive.")

    def to_internal_value(self, data):
        ret = super().to_internal_value(data)
        if 'assignee_id' in ret:
            ret['assignee'] = ret.pop('assignee_id')
        return ret


class IssueHistorySerializer(serializers.ModelSerializer):
    """
    Read-only serializer for immutable issue history audit records.
    """
    actor = IssueUserSummarySerializer(read_only=True)
    event_display = serializers.CharField(source='get_event_type_display', read_only=True)

    class Meta:
        model = IssueHistory
        fields = [
            'id',
            'issue_id',
            'actor',
            'event_type',
            'event_display',
            'field_name',
            'old_value',
            'new_value',
            'created_at',
        ]
        read_only_fields = [
            'id', 'issue_id', 'actor', 'event_type', 'event_display',
            'field_name', 'old_value', 'new_value', 'created_at',
        ]


# ---------------------------------------------------------------------------
# Comment serializers
# ---------------------------------------------------------------------------

class CommentSerializer(serializers.ModelSerializer):
    """
    Read-only representation of a comment, including embedded author summary.
    Clients never receive raw author PKs — only the user summary sub-object.
    """
    author = IssueUserSummarySerializer(read_only=True)

    class Meta:
        model = Comment
        fields = [
            'id',
            'issue_id',
            'author',
            'content',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'issue_id', 'author', 'created_at', 'updated_at']


class CommentCreateSerializer(serializers.Serializer):
    """
    Input validation for creating a new comment.
    Only 'content' is accepted — author, issue, timestamps are server-side.
    """
    content = serializers.CharField(
        min_length=1,
        max_length=5000,
        help_text="Comment body (1-5000 characters).",
    )

    def validate_content(self, value):
        stripped = value.strip()
        if not stripped:
            raise serializers.ValidationError("Comment content cannot be blank.")
        return stripped


class CommentUpdateSerializer(serializers.Serializer):
    """
    Input validation for editing an existing comment.
    Only 'content' may be updated.
    """
    content = serializers.CharField(
        min_length=1,
        max_length=5000,
        help_text="Replacement comment body (1-5000 characters).",
    )

    def validate_content(self, value):
        stripped = value.strip()
        if not stripped:
            raise serializers.ValidationError("Comment content cannot be blank.")
        return stripped


# ---------------------------------------------------------------------------
# Attachment serializers
# ---------------------------------------------------------------------------

class AttachmentSerializer(serializers.ModelSerializer):
    """
    Read-only metadata representation of an attachment.
    The internal file_path is NEVER exposed to clients.
    """
    uploader = IssueUserSummarySerializer(read_only=True)

    class Meta:
        model = Attachment
        fields = [
            'id',
            'issue_id',
            'uploader',
            'original_filename',
            'file_type',
            'file_size_bytes',
            'created_at',
        ]
        read_only_fields = [
            'id', 'issue_id', 'uploader', 'original_filename',
            'file_type', 'file_size_bytes', 'created_at',
        ]


class AttachmentUploadSerializer(serializers.Serializer):
    """
    Input serializer for file uploads.
    Accepts a single 'file' field. MIME/size validation is delegated to
    LocalFileSystemStorageService.validate_file() inside AttachmentService.
    """
    file = serializers.FileField(
        allow_empty_file=False,
        help_text="File to attach. Max 10 MB. Allowed: PNG, JPEG, WEBP, PDF, TXT, JSON, CSV.",
    )
