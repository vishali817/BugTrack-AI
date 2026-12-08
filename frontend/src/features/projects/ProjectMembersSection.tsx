import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { UserPlus, Trash2, ShieldAlert, Users, RefreshCw } from 'lucide-react';
import { Project, ProjectMembership, ProjectRole } from '../../types/project';
import { memberService } from '../../services/memberService';
import { useAuth } from '../../hooks/useAuth';
import { canManageMembers } from '../../utils/permissions';
import { extractApiErrorMessage } from '../../utils/errors';
import { formatDate } from '../../utils/formatters';
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '../../components/common/Card';
import { Button } from '../../components/common/Button';
import { Select } from '../../components/common/Select';
import { Badge, RoleBadge } from '../../components/common/Badge';
import {
  Table,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
} from '../../components/common/Table';
import { Spinner } from '../../components/common/Spinner';
import { EmptyState } from '../../components/common/EmptyState';
import { ErrorAlert } from '../../components/common/ErrorAlert';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { AddMemberModal } from './AddMemberModal';

export interface ProjectMembersSectionProps {
  project: Project;
  members: ProjectMembership[];
  currentUserRole: ProjectRole | null;
  isLoading: boolean;
  error: string | null;
  onRefresh: () => Promise<void>;
}

const MEMBER_ROLE_OPTIONS = [
  { value: 'ADMIN', label: 'Admin' },
  { value: 'DEVELOPER', label: 'Developer' },
  { value: 'REPORTER', label: 'Reporter' },
];

const ROLE_DESCRIPTIONS: { role: ProjectRole; summary: string }[] = [
  {
    role: 'ADMIN',
    summary: 'Manage project settings, add/remove members, change roles, and manage all issues.',
  },
  {
    role: 'DEVELOPER',
    summary: 'Create issues, update status/priority/severity/assignee, comment, and attach files.',
  },
  {
    role: 'REPORTER',
    summary: 'Create issues, edit own OPEN issues, add comments, and upload attachments.',
  },
];

export const ProjectMembersSection: React.FC<ProjectMembersSectionProps> = ({
  project,
  members,
  currentUserRole,
  isLoading,
  error,
  onRefresh,
}) => {
  const { user: currentUser, refreshProfile } = useAuth();
  const navigate = useNavigate();

  const isProjectAdmin = canManageMembers(currentUserRole);
  const adminCount = members.filter((m) => m.role === 'ADMIN').length;

  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [updatingUserId, setUpdatingUserId] = useState<string | null>(null);
  const [removingMember, setRemovingMember] = useState<ProjectMembership | null>(null);
  const [isRemoving, setIsRemoving] = useState(false);
  const [mutationError, setMutationError] = useState<string | null>(null);
  const [successNotice, setSuccessNotice] = useState<string | null>(null);

  const handleRoleChange = async (membership: ProjectMembership, newRole: ProjectRole) => {
    if (membership.role === newRole) return;
    setMutationError(null);
    setSuccessNotice(null);
    setUpdatingUserId(membership.user.id);

    try {
      await memberService.updateMemberRole(project.id, membership.user.id, { role: newRole });
      setSuccessNotice(
        `Updated ${membership.user.full_name || membership.user.username}'s role to ${newRole}.`
      );
      await onRefresh();
    } catch (err: unknown) {
      setMutationError(extractApiErrorMessage(err, 'Failed to update member role.'));
    } finally {
      setUpdatingUserId(null);
    }
  };

  const handleConfirmRemove = async () => {
    if (!removingMember) return;
    setMutationError(null);
    setSuccessNotice(null);
    setIsRemoving(true);

    const targetUserId = removingMember.user.id;
    const targetName = removingMember.user.full_name || removingMember.user.username;
    const isSelfRemoval = currentUser?.id === targetUserId;

    try {
      await memberService.removeMember(project.id, targetUserId);
      setRemovingMember(null);

      if (isSelfRemoval) {
        await refreshProfile();
        navigate('/projects', { replace: true });
        return;
      }

      setSuccessNotice(`Removed ${targetName} from project ${project.key}.`);
      await onRefresh();
    } catch (err: unknown) {
      setMutationError(extractApiErrorMessage(err, 'Failed to remove member from project.'));
      setRemovingMember(null);
    } finally {
      setIsRemoving(false);
    }
  };

  const handleMemberAdded = async (membership: ProjectMembership) => {
    setMutationError(null);
    setSuccessNotice(
      `Added ${membership.user.full_name || membership.user.username} as ${membership.role}.`
    );
    await onRefresh();
  };

  const getInitials = (name: string) =>
    name
      .split(' ')
      .map((part) => part[0])
      .join('')
      .toUpperCase()
      .slice(0, 2);

  return (
    <div className="space-y-5">
      {/* Role Reference Strip */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        {ROLE_DESCRIPTIONS.map((item) => (
          <div
            key={item.role}
            className="p-3.5 rounded-xl bg-white border border-slate-200/80 shadow-xs flex flex-col gap-1.5"
          >
            <div>
              <RoleBadge role={item.role} />
            </div>
            <p className="text-xs text-slate-600 leading-relaxed">{item.summary}</p>
          </div>
        ))}
      </div>

      <Card>
        <CardHeader className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-100">
          <div>
            <div className="flex items-center gap-2">
              <CardTitle>Project Members</CardTitle>
              <Badge variant="default">{members.length}</Badge>
            </div>
            <CardDescription className="mt-1">
              {isProjectAdmin
                ? 'Add existing registered users, adjust project roles, or remove members.'
                : 'View project members and their assigned roles. Only Project Admins can manage membership.'}
            </CardDescription>
          </div>

          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={onRefresh}
              disabled={isLoading}
              leftIcon={<RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />}
            >
              Refresh
            </Button>

            {isProjectAdmin && (
              <Button
                size="sm"
                onClick={() => {
                  setMutationError(null);
                  setIsAddModalOpen(true);
                }}
                leftIcon={<UserPlus className="w-4 h-4" />}
              >
                Add Existing Member
              </Button>
            )}
          </div>
        </CardHeader>

        <CardContent className="p-5 sm:p-6 space-y-4">
          {successNotice && (
            <ErrorAlert variant="success" onDismiss={() => setSuccessNotice(null)}>
              {successNotice}
            </ErrorAlert>
          )}

          {mutationError && (
            <ErrorAlert
              variant="error"
              title="Membership action rejected"
              onDismiss={() => setMutationError(null)}
            >
              {mutationError}
            </ErrorAlert>
          )}

          {isLoading ? (
            <div className="py-12 flex items-center justify-center">
              <Spinner size="md" label="Loading project members..." />
            </div>
          ) : error ? (
            <ErrorAlert variant="error" title="Unable to load members">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <span>{error}</span>
                <Button variant="outline" size="sm" onClick={onRefresh}>
                  Retry
                </Button>
              </div>
            </ErrorAlert>
          ) : members.length === 0 ? (
            <EmptyState
              icon={<Users className="w-8 h-8 text-slate-400" />}
              title="No members found"
              description="No memberships were returned for this project."
            />
          ) : (
            <>
              {/* Desktop / Tablet Table */}
              <div className="hidden md:block">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>User</TableHead>
                      <TableHead>Role</TableHead>
                      <TableHead>Joined</TableHead>
                      {isProjectAdmin && <TableHead className="text-right">Actions</TableHead>}
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {members.map((membership) => {
                      const isSelf = currentUser?.id === membership.user.id;
                      const isLastAdmin = membership.role === 'ADMIN' && adminCount <= 1;
                      const isUpdating = updatingUserId === membership.user.id;
                      const displayName =
                        membership.user.full_name || membership.user.username;

                      return (
                        <TableRow key={membership.id}>
                          <TableCell>
                            <div className="flex items-center gap-3">
                              <div className="w-9 h-9 rounded-lg bg-indigo-50 text-indigo-700 font-bold text-xs flex items-center justify-center shrink-0 overflow-hidden border border-indigo-100">
                                {membership.user.avatar_url ? (
                                  <img
                                    src={membership.user.avatar_url}
                                    alt={displayName}
                                    className="w-full h-full object-cover"
                                  />
                                ) : (
                                  <span>{getInitials(displayName)}</span>
                                )}
                              </div>
                              <div className="min-w-0">
                                <div className="flex items-center gap-2">
                                  <span className="font-semibold text-slate-900 truncate">
                                    {displayName}
                                  </span>
                                  {isSelf && (
                                    <Badge variant="primary" className="text-[10px]">
                                      You
                                    </Badge>
                                  )}
                                  {isLastAdmin && (
                                    <span
                                      className="inline-flex items-center gap-1 text-[10px] font-medium text-amber-700 bg-amber-50 border border-amber-200 px-1.5 py-0.5 rounded-full"
                                      title="At least one project administrator is required"
                                    >
                                      <ShieldAlert className="w-3 h-3" />
                                      Last Admin
                                    </span>
                                  )}
                                </div>
                                <div className="text-xs text-slate-500 truncate">
                                  @{membership.user.username} · {membership.user.email}
                                </div>
                              </div>
                            </div>
                          </TableCell>

                          <TableCell>
                            {isProjectAdmin ? (
                              <div className="flex items-center gap-2 max-w-[165px]">
                                <Select
                                  value={membership.role}
                                  disabled={isUpdating || isRemoving}
                                  onChange={(e) =>
                                    handleRoleChange(membership, e.target.value as ProjectRole)
                                  }
                                  aria-label={`Role for ${displayName}`}
                                  className="py-1.5 text-xs font-medium"
                                  options={MEMBER_ROLE_OPTIONS}
                                />
                                {isUpdating && <Spinner size="sm" />}
                              </div>
                            ) : (
                              <RoleBadge role={membership.role} />
                            )}
                          </TableCell>

                          <TableCell className="text-xs text-slate-500 whitespace-nowrap">
                            {formatDate(membership.joined_at)}
                          </TableCell>

                          {isProjectAdmin && (
                            <TableCell className="text-right">
                              <Button
                                variant="ghost"
                                size="sm"
                                disabled={isUpdating || isRemoving}
                                onClick={() => {
                                  setMutationError(null);
                                  setRemovingMember(membership);
                                }}
                                leftIcon={<Trash2 className="w-3.5 h-3.5 text-red-500" />}
                                className="text-red-600 hover:text-red-700 hover:bg-red-50"
                              >
                                Remove
                              </Button>
                            </TableCell>
                          )}
                        </TableRow>
                      );
                    })}
                  </TableBody>
                </Table>
              </div>

              {/* Mobile Stacked Cards */}
              <div className="md:hidden space-y-3">
                {members.map((membership) => {
                  const isSelf = currentUser?.id === membership.user.id;
                  const isLastAdmin = membership.role === 'ADMIN' && adminCount <= 1;
                  const isUpdating = updatingUserId === membership.user.id;
                  const displayName = membership.user.full_name || membership.user.username;

                  return (
                    <div
                      key={membership.id}
                      className="p-4 rounded-xl border border-slate-200 bg-white space-y-3"
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div className="flex items-center gap-3 min-w-0">
                          <div className="w-9 h-9 rounded-lg bg-indigo-50 text-indigo-700 font-bold text-xs flex items-center justify-center shrink-0">
                            {getInitials(displayName)}
                          </div>
                          <div className="min-w-0">
                            <div className="flex items-center gap-1.5 flex-wrap">
                              <span className="text-sm font-semibold text-slate-900 truncate">
                                {displayName}
                              </span>
                              {isSelf && <Badge variant="primary">You</Badge>}
                            </div>
                            <p className="text-xs text-slate-500 truncate">
                              {membership.user.email}
                            </p>
                          </div>
                        </div>
                        {!isProjectAdmin && <RoleBadge role={membership.role} />}
                      </div>

                      <div className="flex items-center justify-between text-xs text-slate-500 pt-2 border-t border-slate-100">
                        <span>Joined {formatDate(membership.joined_at).split(',')[0]}</span>
                        {isLastAdmin && (
                          <span className="text-amber-700 font-medium">Last Admin</span>
                        )}
                      </div>

                      {isProjectAdmin && (
                        <div className="flex items-center justify-between gap-2 pt-1">
                          <div className="flex items-center gap-2 flex-1">
                            <Select
                              value={membership.role}
                              disabled={isUpdating || isRemoving}
                              onChange={(e) =>
                                handleRoleChange(membership, e.target.value as ProjectRole)
                              }
                              aria-label={`Role for ${displayName}`}
                              className="py-1.5 text-xs font-medium"
                              options={MEMBER_ROLE_OPTIONS}
                            />
                            {isUpdating && <Spinner size="sm" />}
                          </div>

                          <Button
                            variant="outline"
                            size="sm"
                            disabled={isUpdating || isRemoving}
                            onClick={() => {
                              setMutationError(null);
                              setRemovingMember(membership);
                            }}
                            className="text-red-600 border-red-200 hover:bg-red-50 shrink-0"
                          >
                            Remove
                          </Button>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </>
          )}
        </CardContent>
      </Card>

      <AddMemberModal
        isOpen={isAddModalOpen}
        projectId={project.id}
        projectKey={project.key}
        onClose={() => setIsAddModalOpen(false)}
        onAdded={handleMemberAdded}
      />

      <ConfirmDialog
        isOpen={Boolean(removingMember)}
        onClose={() => {
          if (!isRemoving) setRemovingMember(null);
        }}
        onConfirm={handleConfirmRemove}
        title="Remove Project Member"
        message={
          removingMember
            ? `Are you sure you want to remove ${
                removingMember.user.full_name || removingMember.user.email
              } (${removingMember.role}) from project ${project.key}?${
                currentUser?.id === removingMember.user.id
                  ? ' You will immediately lose access to this project.'
                  : ''
              }`
            : ''
        }
        confirmText="Remove Member"
        isDestructive
        isLoading={isRemoving}
      />
    </div>
  );
};
