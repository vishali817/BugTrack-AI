import React, { useState, useEffect } from 'react';
import { Save, Info } from 'lucide-react';
import { Modal } from '../../components/common/Modal';
import { Input } from '../../components/common/Input';
import { Textarea } from '../../components/common/Textarea';
import { Select } from '../../components/common/Select';
import { Button } from '../../components/common/Button';
import { ErrorAlert } from '../../components/common/ErrorAlert';
import { issueService } from '../../services/issueService';
import {
  IssueDetail,
  IssuePriority,
  IssueSeverity,
  IssueCategory,
  IssueUpdatePayload,
} from '../../types/issue';
import { ProjectMembership, ProjectRole } from '../../types/project';
import { isReporter } from '../../utils/permissions';
import { extractApiErrorMessage, extractFieldErrors } from '../../utils/errors';
import {
  ISSUE_PRIORITY_OPTIONS,
  ISSUE_SEVERITY_OPTIONS,
  ISSUE_CATEGORY_OPTIONS,
} from './issueConstants';

export interface EditIssueModalProps {
  isOpen: boolean;
  projectId: string;
  issue: IssueDetail | null;
  members: ProjectMembership[];
  currentUserRole: ProjectRole | null;
  onClose: () => void;
  onUpdated: (issue: IssueDetail) => void | Promise<void>;
}

export const EditIssueModal: React.FC<EditIssueModalProps> = ({
  isOpen,
  projectId,
  issue,
  members,
  currentUserRole,
  onClose,
  onUpdated,
}) => {
  const reporterRestricted = isReporter(currentUserRole);

  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [priority, setPriority] = useState<IssuePriority>('MEDIUM');
  const [severity, setSeverity] = useState<IssueSeverity>('MODERATE');
  const [category, setCategory] = useState<IssueCategory>('OTHER');
  const [assigneeId, setAssigneeId] = useState<string>('');
  const [stepsToReproduce, setStepsToReproduce] = useState('');
  const [expectedBehavior, setExpectedBehavior] = useState('');
  const [actualBehavior, setActualBehavior] = useState('');

  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [apiError, setApiError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    if (isOpen && issue) {
      setTitle(issue.title);
      setDescription(issue.description);
      setPriority(issue.priority);
      setSeverity(issue.severity);
      setCategory(issue.category);
      setAssigneeId(issue.assignee?.id || '');
      setStepsToReproduce(issue.steps_to_reproduce || '');
      setExpectedBehavior(issue.expected_behavior || '');
      setActualBehavior(issue.actual_behavior || '');
      setFieldErrors({});
      setApiError(null);
      setIsSubmitting(false);
    }
  }, [isOpen, issue]);

  if (!issue) return null;

  const validate = (): boolean => {
    const errors: Record<string, string> = {};
    const trimmedTitle = title.trim();
    const trimmedDesc = description.trim();

    if (trimmedTitle.length < 3) {
      errors.title = 'Title must be at least 3 characters long.';
    } else if (trimmedTitle.length > 255) {
      errors.title = 'Title must be 255 characters or fewer.';
    }

    if (trimmedDesc.length < 5) {
      errors.description = 'Description must be at least 5 characters long.';
    }

    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setApiError(null);

    if (!validate()) {
      return;
    }

    setIsSubmitting(true);
    try {
      // Reporters may only modify title and description of their own OPEN issues.
      const payload: IssueUpdatePayload = reporterRestricted
        ? {
            title: title.trim(),
            description: description.trim(),
          }
        : {
            title: title.trim(),
            description: description.trim(),
            priority,
            severity,
            category,
            assignee_id: assigneeId || null,
            steps_to_reproduce: stepsToReproduce.trim(),
            expected_behavior: expectedBehavior.trim(),
            actual_behavior: actualBehavior.trim(),
          };

      const updated = await issueService.updateIssue(projectId, issue.id, payload);
      await onUpdated(updated);
      onClose();
    } catch (err: unknown) {
      const serverFieldErrors = extractFieldErrors(err);
      if (Object.keys(serverFieldErrors).length > 0) {
        setFieldErrors(serverFieldErrors);
      }
      setApiError(extractApiErrorMessage(err, 'Failed to update issue.'));
    } finally {
      setIsSubmitting(false);
    }
  };

  const assigneeOptions = [
    { value: '', label: 'Unassigned' },
    ...members.map((m) => ({
      value: m.user.id,
      label: `${m.user.full_name || m.user.username} (${m.role})`,
    })),
  ];

  return (
    <Modal
      isOpen={isOpen}
      onClose={isSubmitting ? () => undefined : onClose}
      title={`Edit Issue ${issue.issue_key}`}
      description={
        reporterRestricted
          ? 'Edit the title and description of your open issue.'
          : 'Update issue details, classification, and team assignment.'
      }
      maxWidth="xl"
    >
      <form onSubmit={handleSubmit} className="space-y-4 max-h-[75vh] overflow-y-auto pr-1">
        {reporterRestricted && (
          <div className="flex items-start gap-2.5 p-3 rounded-xl bg-sky-50 border border-sky-200 text-xs text-sky-800">
            <Info className="w-4 h-4 text-sky-600 shrink-0 mt-0.5" />
            <span>
              As a <strong>Reporter</strong>, you can edit only the <strong>title</strong> and{' '}
              <strong>description</strong> of your own <strong>OPEN</strong> issues. Status,
              priority, severity, category, and assignment can only be modified by Admins or
              Developers.
            </span>
          </div>
        )}

        {apiError && (
          <ErrorAlert variant="error" onDismiss={() => setApiError(null)}>
            {apiError}
          </ErrorAlert>
        )}

        <Input
          label="Title"
          required
          value={title}
          onChange={(e) => {
            setTitle(e.target.value);
            if (fieldErrors.title) setFieldErrors((prev) => ({ ...prev, title: '' }));
          }}
          maxLength={255}
          error={fieldErrors.title}
          disabled={isSubmitting}
          autoFocus
        />

        <Textarea
          label="Description"
          required
          value={description}
          onChange={(e) => {
            setDescription(e.target.value);
            if (fieldErrors.description) setFieldErrors((prev) => ({ ...prev, description: '' }));
          }}
          rows={4}
          error={fieldErrors.description}
          disabled={isSubmitting}
        />

        {!reporterRestricted && (
          <>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
              <Select
                label="Priority"
                value={priority}
                onChange={(e) => setPriority(e.target.value as IssuePriority)}
                options={ISSUE_PRIORITY_OPTIONS}
                error={fieldErrors.priority}
                disabled={isSubmitting}
              />

              <Select
                label="Severity"
                value={severity}
                onChange={(e) => setSeverity(e.target.value as IssueSeverity)}
                options={ISSUE_SEVERITY_OPTIONS}
                error={fieldErrors.severity}
                disabled={isSubmitting}
              />

              <Select
                label="Category"
                value={category}
                onChange={(e) => setCategory(e.target.value as IssueCategory)}
                options={ISSUE_CATEGORY_OPTIONS}
                error={fieldErrors.category}
                disabled={isSubmitting}
              />

              <Select
                label="Assignee"
                value={assigneeId}
                onChange={(e) => setAssigneeId(e.target.value)}
                options={assigneeOptions}
                error={fieldErrors.assignee_id || fieldErrors.assignee}
                disabled={isSubmitting}
              />
            </div>

            <Textarea
              label="Steps to Reproduce"
              value={stepsToReproduce}
              onChange={(e) => setStepsToReproduce(e.target.value)}
              rows={2}
              disabled={isSubmitting}
            />

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <Textarea
                label="Expected Behavior"
                value={expectedBehavior}
                onChange={(e) => setExpectedBehavior(e.target.value)}
                rows={2}
                disabled={isSubmitting}
              />

              <Textarea
                label="Actual Behavior"
                value={actualBehavior}
                onChange={(e) => setActualBehavior(e.target.value)}
                rows={2}
                disabled={isSubmitting}
              />
            </div>
          </>
        )}

        <div className="pt-3 flex items-center justify-end gap-2.5 border-t border-slate-100 sticky bottom-0 bg-white">
          <Button variant="outline" size="sm" onClick={onClose} disabled={isSubmitting}>
            Cancel
          </Button>
          <Button
            type="submit"
            size="sm"
            isLoading={isSubmitting}
            leftIcon={<Save className="w-4 h-4" />}
          >
            Save Changes
          </Button>
        </div>
      </form>
    </Modal>
  );
};
