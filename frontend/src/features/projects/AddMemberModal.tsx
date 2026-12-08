import React, { useState, useEffect } from 'react';
import { UserPlus, Info } from 'lucide-react';
import { Modal } from '../../components/common/Modal';
import { Input } from '../../components/common/Input';
import { Select } from '../../components/common/Select';
import { Button } from '../../components/common/Button';
import { ErrorAlert } from '../../components/common/ErrorAlert';
import { memberService } from '../../services/memberService';
import { ProjectMembership, ProjectRole } from '../../types/project';
import { extractApiErrorMessage, extractFieldErrors } from '../../utils/errors';

export interface AddMemberModalProps {
  isOpen: boolean;
  projectId: string;
  projectKey: string;
  onClose: () => void;
  onAdded: (membership: ProjectMembership) => void | Promise<void>;
}

const ROLE_OPTIONS: { value: ProjectRole; label: string }[] = [
  { value: 'DEVELOPER', label: 'Developer — Create, assign & update issues' },
  { value: 'REPORTER', label: 'Reporter — Report issues & add comments' },
  { value: 'ADMIN', label: 'Admin — Full project & member control' },
];

export const AddMemberModal: React.FC<AddMemberModalProps> = ({
  isOpen,
  projectId,
  projectKey,
  onClose,
  onAdded,
}) => {
  const [email, setEmail] = useState('');
  const [role, setRole] = useState<ProjectRole>('DEVELOPER');
  const [emailError, setEmailError] = useState<string>('');
  const [apiError, setApiError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    if (isOpen) {
      setEmail('');
      setRole('DEVELOPER');
      setEmailError('');
      setApiError(null);
      setIsSubmitting(false);
    }
  }, [isOpen]);

  const validate = (): boolean => {
    const trimmed = email.trim();
    if (!trimmed) {
      setEmailError('Registered user email is required.');
      return false;
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmed)) {
      setEmailError('Please enter a valid email address.');
      return false;
    }
    setEmailError('');
    return true;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setApiError(null);

    if (!validate()) {
      return;
    }

    setIsSubmitting(true);
    try {
      const membership = await memberService.addExistingMember(projectId, {
        email: email.trim().toLowerCase(),
        role,
      });
      await onAdded(membership);
      onClose();
    } catch (err: unknown) {
      const fieldErrors = extractFieldErrors(err);
      if (fieldErrors.email) {
        setEmailError(fieldErrors.email);
      } else if (fieldErrors.user) {
        setEmailError(fieldErrors.user);
      }
      setApiError(extractApiErrorMessage(err, 'Failed to add existing member.'));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={isSubmitting ? () => undefined : onClose}
      title="Add Existing Member"
      description={`Grant an existing registered BugTrack AI user access to project ${projectKey}.`}
      maxWidth="md"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="flex items-start gap-2.5 p-3 rounded-xl bg-sky-50 border border-sky-200 text-xs text-sky-800">
          <Info className="w-4 h-4 text-sky-600 shrink-0 mt-0.5" />
          <span>
            This adds an <strong>existing registered user</strong> directly by their account email.
            It does not send an email invitation to unregistered addresses.
          </span>
        </div>

        {apiError && (
          <ErrorAlert variant="error" onDismiss={() => setApiError(null)}>
            {apiError}
          </ErrorAlert>
        )}

        <Input
          label="Registered User Email"
          type="email"
          required
          value={email}
          onChange={(e) => {
            setEmail(e.target.value);
            if (emailError) setEmailError('');
          }}
          placeholder="developer@example.com"
          error={emailError}
          helperText="Enter the exact email address of a registered user account."
          disabled={isSubmitting}
          autoFocus
        />

        <Select
          label="Project Role"
          required
          value={role}
          onChange={(e) => setRole(e.target.value as ProjectRole)}
          options={ROLE_OPTIONS}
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
            leftIcon={<UserPlus className="w-4 h-4" />}
          >
            Add Member
          </Button>
        </div>
      </form>
    </Modal>
  );
};
