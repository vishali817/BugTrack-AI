"""
AI classification and Issue Embedding models for BugTrack AI.
"""

from django.db import models
from apps.common.models import TimeStampedModel

class AIClassificationResult(TimeStampedModel):
    """
    Logs prediction outputs from bug categorization models
    along with confidence scores and user acceptance status.
    """
    issue = models.ForeignKey(
        'issues.Issue',
        on_delete=models.CASCADE,
        related_name='classification_results'
    )
    suggested_category = models.CharField(max_length=50)
    confidence_score = models.FloatField(help_text="Normalized probability score (0.0 to 1.0)")
    model_name = models.CharField(max_length=100)
    model_version = models.CharField(max_length=50)
    is_accepted = models.BooleanField(
        null=True,
        blank=True,
        help_text="True if accepted by user, False if rejected, null if pending"
    )

    class Meta:
        db_table = 'ai_classification_results'
        verbose_name = 'AI Classification Result'
        verbose_name_plural = 'AI Classification Results'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.issue.issue_key} -> {self.suggested_category} ({self.confidence_score:.2f})"

class IssueEmbedding(TimeStampedModel):
    """
    Explicit storage entity for issue semantic vector representations.
    Supports versioning and vocabulary compatibility checks via:
    UNIQUE(issue_id, model_name, model_version) and vocabulary_signature.
    """
    issue = models.ForeignKey(
        'issues.Issue',
        on_delete=models.CASCADE,
        related_name='embeddings'
    )
    model_name = models.CharField(
        max_length=100,
        help_text="e.g. 'tfidf-ngram-v1' or 'all-MiniLM-L6-v2'"
    )
    model_version = models.CharField(max_length=50, default='1.0.0')
    vocabulary_signature = models.CharField(
        max_length=64,
        help_text="SHA-256 hash of the fitted vocabulary to guarantee identical vector spaces."
    )
    vector_dimension = models.PositiveIntegerField()
    vector_data = models.JSONField(
        help_text="Serialized sparse or dense coordinate representation"
    )
    is_active = models.BooleanField(
        default=True,
        help_text="True if this is the active embedding version used for similarity queries"
    )

    class Meta:
        db_table = 'issue_embeddings'
        verbose_name = 'Issue Embedding'
        verbose_name_plural = 'Issue Embeddings'
        unique_together = ('issue', 'model_name', 'model_version')
        ordering = ['-created_at']

    def __str__(self):
        return f"Embedding for {self.issue.issue_key} [{self.model_name}:{self.model_version}]"
