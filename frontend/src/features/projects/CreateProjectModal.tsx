import React, { useState, useEffect } from 'react';
import { FolderPlus } from 'lucide-react';
import { Modal } from '../../components/common/Modal';
import { Input } from '../../components/common/Input';
import { Textarea } from '../../components/common/Textarea';
import { Button } from '../../components/common/Button';
import { ErrorAlert } from '../../components/common/ErrorAlert';
import { projectService } from '../../services/projectService';
import { Project } from '../../types/project';
import { extractApiErrorMessage, extractFieldErrors } from '../../utils/errors';

export interface CreateProjectModalProps {
  isOpen: boolean;
  onClose: () => void;
  onCreated: (project: Project) => void | Promise<void>;
}

const KEY_REGEX = /^[A-Z]{2,10}$/;

export const CreateProjectModal: React.FC<CreateProjectModalProps> = ({
  isOpen,
  onClose,
  onCreated,
}) => {
  const [name, setName] = useState('');
  const [key, setKey] = useState('');
  const [description, setDescription] = useState('');
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [apiError, setApiError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    if (isOpen) {
      setName('');
      setKey('');
      setDescription('');
      setFieldErrors({});
      setApiError(null);
      setIsSubmitting(false);
    }
  }, [isOpen]);

  const handleKeyChange = (value: string) => {
    const normalized = value.toUpperCase().replace(/[^A-Z]/g, '').slice(0, 10);
    setKey(normalized);
    if (fieldErrors.key) {
      setFieldErrors((prev) => ({ ...prev, key: '' }));
    }
  };

  const validate = (): boolean => {
    const errors: Record<string, string> = {};
    const trimmedName = name.trim();
    const normalizedKey = key.trim().toUpperCase();

    if (trimmedName.length < 3) {
      errors.name = 'Project name must be at least 3 characters.';
    }
    if (!KEY_REGEX.test(normalizedKey)) {
      errors.key = "Project key must be 2–10 uppercase letters only (e.g. 'CORE', 'AUTH').";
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
      const created = await projectService.createProject({
        name: name.trim(),
        key: key.trim().toUpperCase(),
        description: description.trim(),
      });
      await onCreated(created);
      onClose();
    } catch (err: unknown) {
      const serverFieldErrors = extractFieldErrors(err);
      if (Object.keys(serverFieldErrors).length > 0) {
        setFieldErrors(serverFieldErrors);
      }
      setApiError(extractApiErrorMessage(err, 'Failed to create project.'));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={isSubmitting ? () => undefined : onClose}
      title="Create New Project"
      description="You will automatically be assigned as an Administrator of this project."
      maxWidth="md"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {apiError && (
          <ErrorAlert variant="error" onDismiss={() => setApiError(null)}>
            {apiError}
          </ErrorAlert>
        )}

        <Input
          label="Project Name"
          required
          value={name}
          onChange={(e) => {
            setName(e.target.value);
            if (fieldErrors.name) setFieldErrors((prev) => ({ ...prev, name: '' }));
          }}
          placeholder="e.g. Core Billing Service"
          error={fieldErrors.name}
          helperText="Minimum 3 characters."
          disabled={isSubmitting}
          autoFocus
        />

        <Input
          label="Project Key"
          required
          value={key}
          onChange={(e) => handleKeyChange(e.target.value)}
          placeholder="e.g. CORE"
          maxLength={10}
          error={fieldErrors.key}
          helperText="2–10 uppercase letters (used for issue keys like CORE-1). Cannot be changed later."
          disabled={isSubmitting}
          className="font-mono uppercase tracking-wider"
        />

        <Textarea
          label="Description"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Briefly describe the scope and purpose of this project..."
          rows={3}
          error={fieldErrors.description}
          disabled={isSubmitting}
        />

        <div className="pt-2 flex items-center justify-end gap-2.5 border-t border-slate-100">
          <Button variant="outline" size="sm" onClick={onClose} disabled={isSubmitting}>
            Cancel
          </Button>
          <Button
            type="submit"
            size="sm"
            isLoading={isSubmitting}
            leftIcon={<FolderPlus className="w-4 h-4" />}
          >
            Create Project
          </Button>
        </div>
      </form>
    </Modal>
  );
};
