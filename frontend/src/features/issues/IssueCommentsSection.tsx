import React, { useState, useEffect, useCallback } from 'react';
import {
  MessageSquare,
  Send,
  Trash2,
  Pencil,
  Check,
  X,
  RefreshCw,
} from 'lucide-react';
import { commentService } from '../../services/commentService';
import { Comment } from '../../types/comment';
import { ProjectRole } from '../../types/project';
import { useAuth } from '../../hooks/useAuth';
import { canDeleteComment, canEditComment } from '../../utils/permissions';
import { extractApiErrorMessage, extractFieldErrors } from '../../utils/errors';
import { formatDate, formatRelativeTime } from '../../utils/formatters';
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '../../components/common/Card';
import { Button } from '../../components/common/Button';
import { Textarea } from '../../components/common/Textarea';
import { Badge } from '../../components/common/Badge';
import { Pagination } from '../../components/common/Pagination';
import { Spinner } from '../../components/common/Spinner';
import { EmptyState } from '../../components/common/EmptyState';
import { ErrorAlert } from '../../components/common/ErrorAlert';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';

export interface IssueCommentsSectionProps {
  projectId: string;
  issueId: string;
  currentUserRole: ProjectRole | null;
  onActivityChanged?: () => void | Promise<void>;
}

const COMMENTS_PAGE_SIZE = 20;
const MAX_COMMENT_LENGTH = 5000;

export const IssueCommentsSection: React.FC<IssueCommentsSectionProps> = ({
  projectId,
  issueId,
  currentUserRole,
  onActivityChanged,
}) => {
  const { user } = useAuth();

  const [comments, setComments] = useState<Comment[]>([]);
  const [totalCount, setTotalCount] = useState(0);
  const [page, setPage] = useState(1);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Add comment state
  const [newContent, setNewContent] = useState('');
  const [formError, setFormError] = useState<string>('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Edit comment state
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editContent, setEditContent] = useState('');
  const [editError, setEditError] = useState<string | null>(null);
  const [isSavingEdit, setIsSavingEdit] = useState(false);

  // Delete comment state
  const [deletingComment, setDeletingComment] = useState<Comment | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const fetchComments = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await commentService.listComments(
        projectId,
        issueId,
        page,
        COMMENTS_PAGE_SIZE
      );
      setComments(data.results);
      setTotalCount(data.count);
    } catch (err: unknown) {
      setError(extractApiErrorMessage(err, 'Failed to load comments.'));
    } finally {
      setIsLoading(false);
    }
  }, [projectId, issueId, page]);

  useEffect(() => {
    fetchComments();
  }, [fetchComments]);

  const handleAddComment = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError('');
    setActionError(null);

    const trimmed = newContent.trim();
    if (!trimmed) {
      setFormError('Comment content cannot be blank.');
      return;
    }
    if (trimmed.length > MAX_COMMENT_LENGTH) {
      setFormError(`Comment cannot exceed ${MAX_COMMENT_LENGTH} characters.`);
      return;
    }

    setIsSubmitting(true);
    try {
      await commentService.createComment(projectId, issueId, { content: trimmed });
      setNewContent('');
      // Comments are chronological; jump to last page if paginated
      const nextTotal = totalCount + 1;
      const lastPage = Math.max(1, Math.ceil(nextTotal / COMMENTS_PAGE_SIZE));
      if (lastPage !== page) {
        setPage(lastPage);
      } else {
        await fetchComments();
      }
      if (onActivityChanged) await onActivityChanged();
    } catch (err: unknown) {
      const fields = extractFieldErrors(err);
      setFormError(
        fields.content || extractApiErrorMessage(err, 'Failed to post comment.')
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleStartEdit = (comment: Comment) => {
    setEditingId(comment.id);
    setEditContent(comment.content);
    setEditError(null);
    setActionError(null);
  };

  const handleSaveEdit = async (commentId: string) => {
    setEditError(null);
    const trimmed = editContent.trim();
    if (!trimmed) {
      setEditError('Comment content cannot be blank.');
      return;
    }
    if (trimmed.length > MAX_COMMENT_LENGTH) {
      setEditError(`Comment cannot exceed ${MAX_COMMENT_LENGTH} characters.`);
      return;
    }

    setIsSavingEdit(true);
    try {
      const updated = await commentService.updateComment(projectId, issueId, commentId, {
        content: trimmed,
      });
      setComments((prev) => prev.map((c) => (c.id === commentId ? updated : c)));
      setEditingId(null);
      if (onActivityChanged) await onActivityChanged();
    } catch (err: unknown) {
      setEditError(extractApiErrorMessage(err, 'Failed to update comment.'));
    } finally {
      setIsSavingEdit(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deletingComment) return;
    setActionError(null);
    setIsDeleting(true);
    try {
      await commentService.deleteComment(projectId, issueId, deletingComment.id);
      setDeletingComment(null);
      if (comments.length === 1 && page > 1) {
        setPage((p) => p - 1);
      } else {
        await fetchComments();
      }
      if (onActivityChanged) await onActivityChanged();
    } catch (err: unknown) {
      setActionError(extractApiErrorMessage(err, 'Failed to delete comment.'));
      setDeletingComment(null);
    } finally {
      setIsDeleting(false);
    }
  };

  const getInitials = (name: string) =>
    name
      .split(' ')
      .map((part) => part[0])
      .join('')
      .toUpperCase()
      .slice(0, 2);

  return (
    <Card>
      <CardHeader className="flex flex-row items-start justify-between gap-4 border-b border-slate-100">
        <div>
          <div className="flex items-center gap-2">
            <MessageSquare className="w-4 h-4 text-indigo-600" />
            <CardTitle>Comments</CardTitle>
            <Badge variant="default">{totalCount}</Badge>
          </div>
          <CardDescription className="mt-1">
            Discussion thread for this issue. Only plain text is rendered.
          </CardDescription>
        </div>

        <Button
          variant="ghost"
          size="sm"
          onClick={fetchComments}
          disabled={isLoading}
          leftIcon={<RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />}
        >
          Refresh
        </Button>
      </CardHeader>

      <CardContent className="p-5 sm:p-6 space-y-5">
        {actionError && (
          <ErrorAlert
            variant="error"
            title="Comment action failed"
            onDismiss={() => setActionError(null)}
          >
            {actionError}
          </ErrorAlert>
        )}

        {isLoading ? (
          <div className="py-10 flex items-center justify-center">
            <Spinner size="md" label="Loading comments..." />
          </div>
        ) : error ? (
          <ErrorAlert variant="error" title="Unable to load comments">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <span>{error}</span>
              <Button variant="outline" size="sm" onClick={fetchComments}>
                Retry
              </Button>
            </div>
          </ErrorAlert>
        ) : comments.length === 0 ? (
          <EmptyState
            icon={<MessageSquare className="w-7 h-7 text-slate-400" />}
            title="No comments yet"
            description="Start the discussion by adding context, reproduction notes, or review feedback below."
          />
        ) : (
          <div className="space-y-3.5">
            {comments.map((comment) => {
              const displayName = comment.author.full_name || comment.author.username;
              const allowEdit = canEditComment(comment.author.id, user?.id);
              const allowDelete = canDeleteComment(currentUserRole, comment.author.id, user?.id);
              const isEditing = editingId === comment.id;
              const wasEdited =
                comment.updated_at &&
                comment.created_at &&
                new Date(comment.updated_at).getTime() -
                  new Date(comment.created_at).getTime() >
                  2000;

              return (
                <div
                  key={comment.id}
                  className="p-4 rounded-xl border border-slate-200/80 bg-slate-50/40 space-y-2.5"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-center gap-2.5 min-w-0">
                      <div className="w-8 h-8 rounded-lg bg-indigo-50 text-indigo-700 font-bold text-xs flex items-center justify-center shrink-0 overflow-hidden border border-indigo-100">
                        {comment.author.avatar_url ? (
                          <img
                            src={comment.author.avatar_url}
                            alt={displayName}
                            className="w-full h-full object-cover"
                          />
                        ) : (
                          <span>{getInitials(displayName)}</span>
                        )}
                      </div>
                      <div className="min-w-0">
                        <div className="flex items-center gap-1.5 flex-wrap">
                          <span className="text-xs font-semibold text-slate-900 truncate">
                            {displayName}
                          </span>
                          <span className="text-[11px] text-slate-400">
                            @{comment.author.username}
                          </span>
                          {user?.id === comment.author.id && (
                            <Badge variant="primary" className="text-[10px]">
                              You
                            </Badge>
                          )}
                        </div>
                        <div
                          className="text-[11px] text-slate-500"
                          title={formatDate(comment.created_at)}
                        >
                          {formatRelativeTime(comment.created_at)} ({formatDate(comment.created_at)})
                          {wasEdited && (
                            <span className="ml-1.5 text-slate-400 italic">(edited)</span>
                          )}
                        </div>
                      </div>
                    </div>

                    {(allowEdit || allowDelete) && !isEditing && (
                      <div className="flex items-center gap-1 shrink-0">
                        {allowEdit && (
                          <button
                            type="button"
                            onClick={() => handleStartEdit(comment)}
                            className="p-1.5 rounded-lg text-slate-400 hover:text-indigo-600 hover:bg-indigo-50 transition-colors"
                            title="Edit comment"
                            aria-label="Edit comment"
                          >
                            <Pencil className="w-3.5 h-3.5" />
                          </button>
                        )}
                        {allowDelete && (
                          <button
                            type="button"
                            onClick={() => {
                              setActionError(null);
                              setDeletingComment(comment);
                            }}
                            className="p-1.5 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50 transition-colors"
                            title="Delete comment"
                            aria-label="Delete comment"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        )}
                      </div>
                    )}
                  </div>

                  {isEditing ? (
                    <div className="space-y-2 pt-1">
                      <Textarea
                        value={editContent}
                        onChange={(e) => setEditContent(e.target.value)}
                        rows={3}
                        maxLength={MAX_COMMENT_LENGTH}
                        showCharCount
                        error={editError || undefined}
                        disabled={isSavingEdit}
                        aria-label="Edit comment text"
                      />
                      <div className="flex items-center justify-end gap-2">
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => {
                            setEditingId(null);
                            setEditError(null);
                          }}
                          disabled={isSavingEdit}
                          leftIcon={<X className="w-3.5 h-3.5" />}
                        >
                          Cancel
                        </Button>
                        <Button
                          size="sm"
                          onClick={() => handleSaveEdit(comment.id)}
                          isLoading={isSavingEdit}
                          leftIcon={<Check className="w-3.5 h-3.5" />}
                        >
                          Save
                        </Button>
                      </div>
                    </div>
                  ) : (
                    /* Plain-text rendering only (React escapes text nodes automatically) */
                    <p className="text-sm text-slate-700 whitespace-pre-wrap break-words leading-relaxed">
                      {comment.content}
                    </p>
                  )}
                </div>
              );
            })}

            <Pagination
              currentPage={page}
              totalCount={totalCount}
              pageSize={COMMENTS_PAGE_SIZE}
              onPageChange={setPage}
              className="border border-slate-200/80 rounded-xl"
            />
          </div>
        )}

        {/* Add Comment Form */}
        <form onSubmit={handleAddComment} className="pt-4 border-t border-slate-100 space-y-3">
          <Textarea
            label="Add Comment"
            value={newContent}
            onChange={(e) => {
              setNewContent(e.target.value);
              if (formError) setFormError('');
            }}
            placeholder="Write a plain-text comment (1–5000 characters)..."
            rows={3}
            maxLength={MAX_COMMENT_LENGTH}
            showCharCount
            error={formError}
            disabled={isSubmitting}
          />
          <div className="flex justify-end">
            <Button
              type="submit"
              size="sm"
              isLoading={isSubmitting}
              leftIcon={<Send className="w-3.5 h-3.5" />}
            >
              Post Comment
            </Button>
          </div>
        </form>
      </CardContent>

      <ConfirmDialog
        isOpen={Boolean(deletingComment)}
        onClose={() => {
          if (!isDeleting) setDeletingComment(null);
        }}
        onConfirm={handleConfirmDelete}
        title="Delete Comment"
        message="Are you sure you want to permanently delete this comment? This action will be recorded in the issue audit history."
        confirmText="Delete Comment"
        isDestructive
        isLoading={isDeleting}
      />
    </Card>
  );
};
