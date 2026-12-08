import React, { useState, useEffect } from 'react';
import { Save } from 'lucide-react';
import { Modal } from '../../components/common/Modal';
import { Input } from '../../components/common/Input';
import { Textarea } from '../../components/common/Textarea';
import { Button } from '../../components/common/Button';
import { ErrorAlert } from '../../components/common/ErrorAlert';
import { projectService } from '../../services/projectService';
import { Project } from '../../types/project';
import { extractApiErrorMessage, extractFieldErrors } from '../../utils/errors';

export interface EditProjectModalProps {
  isOpen: boolean;
  project: { id: string; key: string; name: string; description: string } | null;
  onClose: () => void;
  onUpdated: (project: Project) => void | Promise<void>;
}

export const EditProjectModal: React.FC<EditProjectModalProps> = ({
  isOpen,
  project,
  onClose,
  onUpdated,
}) => {
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [apiError, setApiError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    if (isOpen && project) {
      setName(project.name);
      setDescription(project.description || '');
      setFieldErrors({});
      setApiError(null);
      setIsSubmitting(false);
    }
  }, [isOpen, project]);

  if (!project) return null;

  const validate = (): boolean => {
    const errors: Record<string, string> = {};
    if (name.trim().length < 3) {
      errors.name = 'Project name must be at least 3 characters.';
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
      const updated = await projectService.updateProject(project.id, {
        name: name.trim(),
        description: description.trim(),
      });
      await onUpdated(updated);
      onClose();
    } catch (err: unknown) {
      const serverFieldErrors = extractFieldErrors(err);
      if (Object.keys(serverFieldErrors).length > 0) {
        setFieldErrors(serverFieldErrors);
      }
      setApiError(extractApiErrorMessage(err, 'Failed to update project.'));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={isSubmitting ? () => undefined : onClose}
      title="Edit Project"
      description="Update project details. Project key cannot be changed after creation."
      maxWidth="md"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {apiError && (
          <ErrorAlert variant="error" onDismiss={() => setApiError(null)}>
            {apiError}
          </ErrorAlert>
        )}

        <Input
          label="Project Key"
          value={project.key}
          disabled
          helperText="Immutable project identifier."
          className="font-mono uppercase tracking-wider"
        />

        <Input
          label="Project Name"
          required
          value={name}
          onChange={(e) => {
            setName(e.target.value);
            if (fieldErrors.name) setFieldErrors((prev) => ({ ...prev, name: '' }));
          }}
          placeholder="Project name"
          error={fieldErrors.name}
          disabled={isSubmitting}
          autoFocus
        />

        <Textarea
          label="Description"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Project description..."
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
            leftIcon={<Save className="w-4 h-4" />}
          >
            Save Changes
          </Button>
        </div>
      </form>
    </Modal>
  );
};
