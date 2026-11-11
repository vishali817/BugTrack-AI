"""
Project and Membership Serializers for BugTrack AI.

Handles validation, representation, and write logic for:
- Project creation and updates
- Project list (lighter representation)
- Project membership creation, update, and display
"""

import re
from rest_framework import serializers
from django.contrib.auth import get_user_model

from apps.projects.models import Project, ProjectMembership, ProjectRole

User = get_user_model()

# Valid project key: 2–10 uppercase letters only (auto-uppercased before validation).
_KEY_PATTERN = re.compile(r'^[A-Z]{2,10}$')


class ProjectSerializer(serializers.ModelSerializer):
    """
    Full project representation for create, retrieve, and update operations.
    Includes member count and the creator's display info.
    """
    created_by_username = serializers.SerializerMethodField(read_only=True)
    member_count = serializers.SerializerMethodField(read_only=True)
    # Accept key input in any case; normalize in validate_key.
    key = serializers.CharField(max_length=10)

    class Meta:
        model = Project
        fields = [
            'id',
            'key',
            'name',
            'description',
            'created_by',
            'created_by_username',
            'member_count',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_by', 'created_by_username', 'member_count', 'created_at', 'updated_at']

    def get_created_by_username(self, obj):
        return obj.created_by.username if obj.created_by else None

    def get_member_count(self, obj):
        return obj.memberships.count()

    def validate_key(self, value):
        normalized = value.strip().upper()
        if not _KEY_PATTERN.match(normalized):
            raise serializers.ValidationError(
                "Project key must be 2–10 uppercase letters only (e.g. 'CORE', 'AUTH')."
            )
        return normalized

    def validate_name(self, value):
        stripped = value.strip()
        if len(stripped) < 3:
            raise serializers.ValidationError("Project name must be at least 3 characters.")
        return stripped


class ProjectListSerializer(serializers.ModelSerializer):
    """
    Lightweight project representation for list endpoints.
    Avoids expensive per-object queries by using annotated fields where possible.
    """
    member_count = serializers.SerializerMethodField()
    your_role = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = ['id', 'key', 'name', 'description', 'member_count', 'your_role', 'created_at']

    def get_member_count(self, obj):
        return obj.memberships.count()

    def get_your_role(self, obj):
        """Return the requesting user's role in this project."""
        request = self.context.get('request')
        if not request or not request.user.is_authenticated:
            return None
        membership = obj.memberships.filter(user=request.user).first()
        return membership.role if membership else None


class MemberUserSerializer(serializers.ModelSerializer):
    """Minimal user representation embedded inside membership responses."""
    full_name = serializers.ReadOnlyField()

    class Meta:
        model = User
        fields = ['id', 'email', 'username', 'full_name', 'avatar_url']


class ProjectMembershipSerializer(serializers.ModelSerializer):
    """
    Read serializer for project membership, embedding user details.
    Used for GET /projects/{id}/members/ and GET /projects/{id}/members/{user_id}/.
    """
    user = MemberUserSerializer(read_only=True)

    class Meta:
        model = ProjectMembership
        fields = ['id', 'user', 'role', 'joined_at']
        read_only_fields = ['id', 'user', 'joined_at']


class ProjectMembershipCreateSerializer(serializers.Serializer):
    """
    Write serializer for adding a member to a project.
    Accepts a user email (to look up the user) and an optional role.
    """
    email = serializers.EmailField(
        help_text="Email of the user to add to the project."
    )
    role = serializers.ChoiceField(
        choices=ProjectRole.choices,
        default=ProjectRole.DEVELOPER,
        help_text="Role to assign: ADMIN, DEVELOPER (default), or REPORTER."
    )

    def validate_email(self, value):
        normalized = value.strip().lower()
        try:
            user = User.objects.get(email__iexact=normalized)
        except User.DoesNotExist:
            raise serializers.ValidationError(f"No user with email '{normalized}' exists.")
        return normalized

    def get_user(self):
        """Resolve the validated email to a User instance."""
        return User.objects.get(email__iexact=self.validated_data['email'])


class ProjectMembershipUpdateSerializer(serializers.Serializer):
    """
    Write serializer for updating a member's role.
    Only the role field may be changed.
    """
    role = serializers.ChoiceField(
        choices=ProjectRole.choices,
        help_text="New role: ADMIN, DEVELOPER, or REPORTER."
    )
