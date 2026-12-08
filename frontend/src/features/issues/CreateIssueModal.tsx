import React, { useState, useEffect } from 'react';
import { Bug } from 'lucide-react';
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
  IssueCreatePayload,
} from '../../types/issue';
import { ProjectMembership, ProjectRole } from '../../types/project';
import { canTransitionStatus } from '../../utils/permissions';
import { extractApiErrorMessage, extractFieldErrors } from '../../utils/errors';
import {
  ISSUE_PRIORITY_OPTIONS,
  ISSUE_SEVERITY_OPTIONS,
  ISSUE_CATEGORY_OPTIONS,
} from './issueConstants';

export interface CreateIssueModalProps {
  isOpen: boolean;
  projectId: string;
  projectKey: string;
  members: ProjectMembership[];
  currentUserRole: ProjectRole | null;
  onClose: () => void;
  onCreated: (issue: IssueDetail) => void | Promise<void>;
}

export const CreateIssueModal: React.FC<CreateIssueModalProps> = ({
  isOpen,
  projectId,
  projectKey,
  members,
  currentUserRole,
  onClose,
  onCreated,
}) => {
  const canAssign = canTransitionStatus(currentUserRole);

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
    if (isOpen) {
      setTitle('');
      setDescription('');
      setPriority('MEDIUM');
      setSeverity('MODERATE');
      setCategory('OTHER');
      setAssigneeId('');
      setStepsToReproduce('');
      setExpectedBehavior('');
      setActualBehavior('');
      setFieldErrors({});
      setApiError(null);
      setIsSubmitting(false);
    }
  }, [isOpen]);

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
      const payload: IssueCreatePayload = {
        title: title.trim(),
        description: description.trim(),
        priority,
        severity,
        category,
        steps_to_reproduce: stepsToReproduce.trim(),
        expected_behavior: expectedBehavior.trim(),
        actual_behavior: actualBehavior.trim(),
      };

      if (canAssign) {
        payload.assignee_id = assigneeId || null;
      }

      const created = await issueService.createIssue(projectId, payload);
      await onCreated(created);
      onClose();
    } catch (err: unknown) {
      const serverFieldErrors = extractFieldErrors(err);
      if (Object.keys(serverFieldErrors).length > 0) {
        setFieldErrors(serverFieldErrors);
      }
      setApiError(extractApiErrorMessage(err, 'Failed to create issue.'));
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
      title={`Report Issue in ${projectKey}`}
      description="Provide clear details so the engineering team can reproduce and resolve this issue."
      maxWidth="xl"
    >
      <form onSubmit={handleSubmit} className="space-y-4 max-h-[75vh] overflow-y-auto pr-1">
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
          placeholder="Concise summary of the defect or task (3–255 characters)"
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
          placeholder="Detailed description of the issue, context, and impact..."
          rows={4}
          error={fieldErrors.description}
          helperText="Minimum 5 characters."
          disabled={isSubmitting}
        />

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

          {canAssign ? (
            <Select
              label="Assignee"
              value={assigneeId}
              onChange={(e) => setAssigneeId(e.target.value)}
              options={assigneeOptions}
              error={fieldErrors.assignee_id || fieldErrors.assignee}
              disabled={isSubmitting}
            />
          ) : (
            <div className="flex flex-col justify-end pb-1">
              <span className="text-xs font-semibold text-slate-700 mb-1.5">Assignee</span>
              <div className="text-xs text-slate-500 bg-slate-50 border border-slate-200 rounded-lg px-3 py-2">
                Unassigned (Triage by Admin/Dev)
              </div>
            </div>
          )}
        </div>

        <Textarea
          label="Steps to Reproduce (Optional)"
          value={stepsToReproduce}
          onChange={(e) => setStepsToReproduce(e.target.value)}
          placeholder="1. Navigate to...&#10;2. Click..."
          rows={2}
          disabled={isSubmitting}
        />

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <Textarea
            label="Expected Behavior (Optional)"
            value={expectedBehavior}
            onChange={(e) => setExpectedBehavior(e.target.value)}
            placeholder="What should happen..."
            rows={2}
            disabled={isSubmitting}
          />

          <Textarea
            label="Actual Behavior (Optional)"
            value={actualBehavior}
            onChange={(e) => setActualBehavior(e.target.value)}
            placeholder="What happens instead..."
            rows={2}
            disabled={isSubmitting}
          />
        </div>

        <div className="pt-3 flex items-center justify-end gap-2.5 border-t border-slate-100 sticky bottom-0 bg-white">
          <Button variant="outline" size="sm" onClick={onClose} disabled={isSubmitting}>
            Cancel
          </Button>
          <Button
            type="submit"
            size="sm"
            isLoading={isSubmitting}
            leftIcon={<Bug className="w-4 h-4" />}
          >
            Create Issue
          </Button>
        </div>
      </form>
    </Modal>
  );
};
