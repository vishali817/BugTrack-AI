import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import {
  ArrowLeft,
  Pencil,
  Calendar,
  Clock,
  User as UserIcon,
  FolderGit2,
  History,
  AlertCircle,
  Lock,
  ArrowRightLeft,
  Play,
  CheckCircle2,
  Archive,
  RotateCcw,
} from 'lucide-react';
import { issueService } from '../../services/issueService';
import { projectService } from '../../services/projectService';
import { memberService } from '../../services/memberService';
import { IssueDetail, IssueStatus } from '../../types/issue';
import { Project, ProjectMembership, ProjectRole } from '../../types/project';
import { useAuth } from '../../hooks/useAuth';
import {
  canModifyIssue,
  canTransitionStatus,
  isReporter,
} from '../../utils/permissions';
import { extractApiErrorMessage } from '../../utils/errors';
import { formatDate, formatRelativeTime } from '../../utils/formatters';
import {
  VALID_STATUS_TRANSITIONS,
  formatCategoryLabel,
  formatStatusLabel,
} from './issueConstants';
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '../../components/common/Card';
import { Button } from '../../components/common/Button';
import {
  Badge,
  StatusBadge,
  PriorityBadge,
  SeverityBadge,
  RoleBadge,
} from '../../components/common/Badge';
import { Spinner } from '../../components/common/Spinner';
import { EmptyState } from '../../components/common/EmptyState';
import { ErrorAlert } from '../../components/common/ErrorAlert';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { EditIssueModal } from './EditIssueModal';
import { IssueCommentsSection } from './IssueCommentsSection';
import { IssueAttachmentsSection } from './IssueAttachmentsSection';
import { IssueActivityTimeline } from './IssueActivityTimeline';

const CONFIRM_REQUIRED_TARGET_STATUSES: IssueStatus[] = ['RESOLVED', 'CLOSED'];

function requiresTransitionConfirmation(fromStatus: IssueStatus, toStatus: IssueStatus): boolean {
  if (CONFIRM_REQUIRED_TARGET_STATUSES.includes(toStatus)) return true;
  if (fromStatus === 'CLOSED' && toStatus === 'OPEN') return true;
  return false;
}

function getTransitionButtonConfig(
  currentStatus: IssueStatus,
  targetStatus: IssueStatus
): { label: string; icon: React.ReactNode; variant: 'primary' | 'outline' | 'secondary' } {
  if (currentStatus === 'CLOSED' && targetStatus === 'OPEN') {
    return {
      label: 'Reopen Issue',
      icon: <RotateCcw className="w-3.5 h-3.5" />,
      variant: 'primary',
    };
  }
  switch (targetStatus) {
    case 'IN_PROGRESS':
      return {
        label: currentStatus === 'RESOLVED' ? 'Resume Progress' : 'Start Progress',
        icon: <Play className="w-3.5 h-3.5" />,
        variant: 'primary',
      };
    case 'RESOLVED':
      return {
        label: 'Mark Resolved',
        icon: <CheckCircle2 className="w-3.5 h-3.5" />,
        variant: 'outline',
      };
    case 'CLOSED':
      return {
        label: 'Close Issue',
        icon: <Archive className="w-3.5 h-3.5" />,
        variant: 'outline',
      };
    case 'OPEN':
    default:
      return {
        label: 'Return to Open',
        icon: <RotateCcw className="w-3.5 h-3.5" />,
        variant: 'secondary',
      };
  }
}

export const IssueDetailPage: React.FC = () => {
  const { projectId, issueId } = useParams<{ projectId: string; issueId: string }>();
  const navigate = useNavigate();
  const { user } = useAuth();

  const [issue, setIssue] = useState<IssueDetail | null>(null);
  const [project, setProject] = useState<Project | null>(null);
  const [members, setMembers] = useState<ProjectMembership[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [isEditOpen, setIsEditOpen] = useState(false);
  const [transitioningTo, setTransitioningTo] = useState<IssueStatus | null>(null);
  const [confirmTransitionTo, setConfirmTransitionTo] = useState<IssueStatus | null>(null);
  const [transitionError, setTransitionError] = useState<string | null>(null);
  const [transitionSuccess, setTransitionSuccess] = useState<string | null>(null);
  const [activityRefreshKey, setActivityRefreshKey] = useState(0);

  const handleActivityChanged = useCallback(async () => {
    setActivityRefreshKey((k) => k + 1);
    if (!projectId || !issueId) return;
    try {
      const refreshedIssue = await issueService.getIssue(projectId, issueId);
      setIssue(refreshedIssue);
    } catch {
      // Non-blocking refresh of metadata counter
    }
  }, [projectId, issueId]);

  const fetchData = useCallback(async () => {
    if (!projectId || !issueId) return;
    setIsLoading(true);
    setError(null);

    try {
      const [issueData, projectData, membersData] = await Promise.all([
        issueService.getIssue(projectId, issueId),
        projectService.getProject(projectId),
        memberService.listMembers(projectId),
      ]);
      setIssue(issueData);
      setProject(projectData);
      setMembers(membersData);
    } catch (err: unknown) {
      setError(extractApiErrorMessage(err, 'Failed to load issue details.'));
      setIssue(null);
    } finally {
      setIsLoading(false);
    }
  }, [projectId, issueId]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const currentUserRole: ProjectRole | null = useMemo(() => {
    if (!user) return null;
    const match = members.find((m) => m.user.id === user.id);
    return match ? match.role : null;
  }, [members, user]);

  const executeStatusTransition = async (targetStatus: IssueStatus) => {
    if (!projectId || !issueId || !issue) return;
    setTransitionError(null);
    setTransitionSuccess(null);
    setTransitioningTo(targetStatus);

    try {
      const updated = await issueService.updateIssue(projectId, issueId, {
        status: targetStatus,
      });
      setIssue(updated);
      setConfirmTransitionTo(null);
      setActivityRefreshKey((k) => k + 1);
      setTransitionSuccess(
        `Issue ${updated.issue_key} status changed to ${formatStatusLabel(updated.status)}.`
      );
    } catch (err: unknown) {
      setTransitionError(extractApiErrorMessage(err, 'Failed to update issue status.'));
      setConfirmTransitionTo(null);
    } finally {
      setTransitioningTo(null);
    }
  };

  const handleTransitionClick = (targetStatus: IssueStatus) => {
    if (!issue) return;
    setTransitionError(null);
    if (requiresTransitionConfirmation(issue.status, targetStatus)) {
      setConfirmTransitionTo(targetStatus);
    } else {
      executeStatusTransition(targetStatus);
    }
  };

  if (isLoading) {
    return (
      <div className="py-20 flex items-center justify-center">
        <Spinner size="lg" label="Loading issue details..." />
      </div>
    );
  }

  if (error || !issue || !project) {
    return (
      <div className="max-w-2xl mx-auto py-8 space-y-4">
        <Link
          to={projectId ? `/projects/${projectId}?tab=issues` : '/projects'}
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-800 transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Back to Project Issues</span>
        </Link>

        <EmptyState
          icon={<AlertCircle className="w-8 h-8 text-red-500" />}
          title="Issue unavailable"
          description={
            error || 'This issue does not exist or you do not have permission to view it.'
          }
          action={
            <div className="flex items-center gap-2.5">
              <Button
                variant="outline"
                size="sm"
                onClick={() =>
                  navigate(projectId ? `/projects/${projectId}?tab=issues` : '/projects')
                }
              >
                Back to Issues
              </Button>
              <Button size="sm" onClick={fetchData}>
                Retry
              </Button>
            </div>
          }
        />
      </div>
    );
  }

  const canEdit = canModifyIssue(currentUserRole, issue, user?.id);
  const canChangeStatus = canTransitionStatus(currentUserRole);
  const validNextStatuses = VALID_STATUS_TRANSITIONS[issue.status] || [];
  const reporterRestricted = isReporter(currentUserRole);

  let reporterLockReason: string | null = null;
  if (reporterRestricted && !canEdit) {
    if (issue.reporter.id !== user?.id) {
      reporterLockReason = 'Reporters can only edit issues they personally reported.';
    } else if (issue.status !== 'OPEN') {
      reporterLockReason = `Editing is locked because this issue is ${formatStatusLabel(
        issue.status
      )} (Reporters can only edit OPEN issues).`;
    }
  }

  return (
    <div className="space-y-6">
      {/* Top Navigation & Project Context */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <Link
          to={`/projects/${project.id}?tab=issues`}
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-indigo-600 transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Back to {project.key} Issues</span>
        </Link>

        <Link
          to={`/projects/${project.id}`}
          className="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl bg-white border border-slate-200/80 shadow-xs text-xs hover:border-indigo-200 transition-colors self-start sm:self-auto"
        >
          <FolderGit2 className="w-3.5 h-3.5 text-indigo-600" />
          <span className="font-mono font-bold text-slate-700">{project.key}</span>
          <span className="text-slate-400">·</span>
          <span className="font-medium text-slate-700 truncate max-w-[180px]">{project.name}</span>
          <RoleBadge role={currentUserRole} />
        </Link>
      </div>

      {/* Main Issue Header Card */}
      <Card>
        <CardContent className="p-5 sm:p-6">
          <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-4">
            <div className="space-y-2.5 min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <span className="inline-flex items-center px-2.5 py-1 rounded-md bg-slate-100 text-slate-800 font-mono text-xs font-bold tracking-wider border border-slate-200">
                  {issue.issue_key}
                </span>
                <StatusBadge status={issue.status} />
                <PriorityBadge priority={issue.priority} />
                <SeverityBadge severity={issue.severity} />
                <Badge variant="default">{formatCategoryLabel(issue.category)}</Badge>
              </div>

              <h1 className="text-xl sm:text-2xl font-bold tracking-tight text-slate-900 break-words">
                {issue.title}
              </h1>

              <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5 text-xs text-slate-500">
                <span className="inline-flex items-center gap-1.5">
                  <UserIcon className="w-3.5 h-3.5 text-slate-400" />
                  <span>
                    Reported by{' '}
                    <strong className="font-semibold text-slate-700">
                      {issue.reporter.full_name || issue.reporter.username}
                    </strong>
                  </span>
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Calendar className="w-3.5 h-3.5 text-slate-400" />
                  <span>Created {formatDate(issue.created_at)}</span>
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Clock className="w-3.5 h-3.5 text-slate-400" />
                  <span>Updated {formatRelativeTime(issue.updated_at)}</span>
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <History className="w-3.5 h-3.5 text-slate-400" />
                  <span>{issue.history_count} audit events</span>
                </span>
              </div>
            </div>

            <div className="flex items-center gap-2 shrink-0">
              {canEdit ? (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setIsEditOpen(true)}
                  leftIcon={<Pencil className="w-3.5 h-3.5" />}
                >
                  {reporterRestricted ? 'Edit Title / Description' : 'Edit Issue'}
                </Button>
              ) : (
                reporterLockReason && (
                  <div
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-100 text-slate-600 text-xs border border-slate-200"
                    title={reporterLockReason}
                  >
                    <Lock className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                    <span>Read-only</span>
                  </div>
                )
              )}
            </div>
          </div>
        </CardContent>
      </Card>

      {reporterLockReason && (
        <ErrorAlert variant="info">
          {reporterLockReason}
        </ErrorAlert>
      )}

      {transitionSuccess && (
        <ErrorAlert variant="success" onDismiss={() => setTransitionSuccess(null)}>
          {transitionSuccess}
        </ErrorAlert>
      )}

      {transitionError && (
        <ErrorAlert
          variant="error"
          title="Status transition rejected"
          onDismiss={() => setTransitionError(null)}
        >
          {transitionError}
        </ErrorAlert>
      )}

      {/* Two-Column Content Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Main Content: Description & Reproduction Details */}
        <div className="lg:col-span-2 space-y-5">
          <Card>
            <CardHeader>
              <CardTitle>Description</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-sm text-slate-700 whitespace-pre-wrap leading-relaxed break-words">
                {issue.description}
              </div>

              {issue.labels.length > 0 && (
                <div className="mt-5 pt-4 border-t border-slate-100 flex items-center gap-2 flex-wrap">
                  <span className="text-xs font-semibold text-slate-500">Labels:</span>
                  {issue.labels.map((lbl) => (
                    <span
                      key={lbl.id}
                      className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border"
                      style={{
                        backgroundColor: `${lbl.color_hex}15`,
                        borderColor: `${lbl.color_hex}40`,
                        color: lbl.color_hex,
                      }}
                    >
                      {lbl.name}
                    </span>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          {(issue.steps_to_reproduce || issue.expected_behavior || issue.actual_behavior) && (
            <Card>
              <CardHeader>
                <CardTitle>Reproduction & Diagnostic Details</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                {issue.steps_to_reproduce && (
                  <div>
                    <h4 className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1.5">
                      Steps to Reproduce
                    </h4>
                    <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/70 text-sm text-slate-700 whitespace-pre-wrap">
                      {issue.steps_to_reproduce}
                    </div>
                  </div>
                )}

                {(issue.expected_behavior || issue.actual_behavior) && (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    {issue.expected_behavior && (
                      <div>
                        <h4 className="text-xs font-semibold text-emerald-700 uppercase tracking-wider mb-1.5">
                          Expected Behavior
                        </h4>
                        <div className="p-3.5 rounded-xl bg-emerald-50/50 border border-emerald-200/70 text-sm text-slate-700 whitespace-pre-wrap">
                          {issue.expected_behavior}
                        </div>
                      </div>
                    )}

                    {issue.actual_behavior && (
                      <div>
                        <h4 className="text-xs font-semibold text-red-700 uppercase tracking-wider mb-1.5">
                          Actual Behavior
                        </h4>
                        <div className="p-3.5 rounded-xl bg-red-50/50 border border-red-200/70 text-sm text-slate-700 whitespace-pre-wrap">
                          {issue.actual_behavior}
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </CardContent>
            </Card>
          )}

          {/* Attachments */}
          <IssueAttachmentsSection
            projectId={project.id}
            issueId={issue.id}
            currentUserRole={currentUserRole}
            onActivityChanged={handleActivityChanged}
          />

          {/* Comments */}
          <IssueCommentsSection
            projectId={project.id}
            issueId={issue.id}
            currentUserRole={currentUserRole}
            onActivityChanged={handleActivityChanged}
          />

          {/* Activity Timeline */}
          <IssueActivityTimeline
            projectId={project.id}
            issueId={issue.id}
            refreshTrigger={activityRefreshKey}
          />
        </div>

        {/* Right Sidebar: Status Workflow & Metadata */}
        <div className="space-y-5">
          {/* Status Workflow Card */}
          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <ArrowRightLeft className="w-4 h-4 text-indigo-600" />
                <CardTitle>Status Workflow</CardTitle>
              </div>
              <CardDescription>
                Current status and permitted lifecycle transitions.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex items-center justify-between p-3 rounded-xl bg-slate-50 border border-slate-200/70">
                <span className="text-xs font-medium text-slate-600">Current Status</span>
                <StatusBadge status={issue.status} />
              </div>

              {canChangeStatus ? (
                <div className="space-y-2.5">
                  <div className="text-xs font-semibold text-slate-600">
                    Available Transitions
                  </div>
                  <div className="flex flex-col gap-2">
                    {validNextStatuses.map((targetStatus) => {
                      const cfg = getTransitionButtonConfig(issue.status, targetStatus);
                      const isBusy = transitioningTo !== null;
                      return (
                        <Button
                          key={targetStatus}
                          variant={cfg.variant}
                          size="sm"
                          disabled={isBusy}
                          isLoading={transitioningTo === targetStatus}
                          onClick={() => handleTransitionClick(targetStatus)}
                          leftIcon={cfg.icon}
                          className="w-full justify-start"
                        >
                          {cfg.label}
                        </Button>
                      );
                    })}
                  </div>
                  {issue.status === 'CLOSED' && (
                    <p className="text-[11px] text-slate-500 leading-relaxed pt-1">
                      Closed issues must be reopened to <strong>Open</strong> before transitioning to{' '}
                      In Progress or Resolved.
                    </p>
                  )}
                </div>
              ) : (
                <p className="text-xs text-slate-500 bg-slate-50 border border-slate-200/70 rounded-lg p-3">
                  Only project <strong>Admins</strong> and <strong>Developers</strong> can transition
                  issue status.
                </p>
              )}
            </CardContent>
          </Card>

          {/* Details & People Metadata Card */}
          <Card>
            <CardHeader>
              <CardTitle>Issue Details</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3.5 text-xs">
              <div className="flex items-center justify-between gap-2 py-1.5 border-b border-slate-100">
                <span className="text-slate-500 font-medium">Assignee</span>
                {issue.assignee ? (
                  <div className="text-right">
                    <div className="font-semibold text-slate-900">
                      {issue.assignee.full_name || issue.assignee.username}
                    </div>
                    <div className="text-[11px] text-slate-400">@{issue.assignee.username}</div>
                  </div>
                ) : (
                  <span className="text-slate-400 italic">Unassigned</span>
                )}
              </div>

              <div className="flex items-center justify-between gap-2 py-1.5 border-b border-slate-100">
                <span className="text-slate-500 font-medium">Reporter</span>
                <div className="text-right">
                  <div className="font-semibold text-slate-900">
                    {issue.reporter.full_name || issue.reporter.username}
                  </div>
                  <div className="text-[11px] text-slate-400">@{issue.reporter.username}</div>
                </div>
              </div>

              <div className="flex items-center justify-between gap-2 py-1.5 border-b border-slate-100">
                <span className="text-slate-500 font-medium">Priority</span>
                <PriorityBadge priority={issue.priority} />
              </div>

              <div className="flex items-center justify-between gap-2 py-1.5 border-b border-slate-100">
                <span className="text-slate-500 font-medium">Severity</span>
                <SeverityBadge severity={issue.severity} />
              </div>

              <div className="flex items-center justify-between gap-2 py-1.5 border-b border-slate-100">
                <span className="text-slate-500 font-medium">Category</span>
                <span className="font-semibold text-slate-800">
                  {formatCategoryLabel(issue.category)}
                </span>
              </div>

              <div className="flex items-center justify-between gap-2 py-1.5 border-b border-slate-100">
                <span className="text-slate-500 font-medium">Created</span>
                <span className="text-slate-700">{formatDate(issue.created_at)}</span>
              </div>

              <div className="flex items-center justify-between gap-2 py-1.5">
                <span className="text-slate-500 font-medium">Last Updated</span>
                <span className="text-slate-700">{formatDate(issue.updated_at)}</span>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Edit Issue Modal */}
      <EditIssueModal
        isOpen={isEditOpen}
        projectId={project.id}
        issue={issue}
        members={members}
        currentUserRole={currentUserRole}
        onClose={() => setIsEditOpen(false)}
        onUpdated={(updated) => {
          setIssue(updated);
          setActivityRefreshKey((k) => k + 1);
        }}
      />

      {/* Confirmation for important status transitions */}
      <ConfirmDialog
        isOpen={Boolean(confirmTransitionTo)}
        onClose={() => {
          if (!transitioningTo) setConfirmTransitionTo(null);
        }}
        onConfirm={() => {
          if (confirmTransitionTo) {
            executeStatusTransition(confirmTransitionTo);
          }
        }}
        title={
          confirmTransitionTo === 'CLOSED'
            ? `Close Issue ${issue.issue_key}?`
            : confirmTransitionTo === 'RESOLVED'
            ? `Mark Issue ${issue.issue_key} as Resolved?`
            : `Reopen Issue ${issue.issue_key}?`
        }
        message={
          confirmTransitionTo === 'CLOSED'
            ? `Closing "${issue.title}" marks it complete. Closed issues can only be reopened back to Open before resuming work.`
            : confirmTransitionTo === 'RESOLVED'
            ? `Mark "${issue.title}" as Resolved? You can reopen or close it afterward.`
            : `Reopen closed issue "${issue.title}" back to Open status?`
        }
        confirmText={
          confirmTransitionTo === 'CLOSED'
            ? 'Close Issue'
            : confirmTransitionTo === 'RESOLVED'
            ? 'Mark Resolved'
            : 'Reopen Issue'
        }
        isDestructive={confirmTransitionTo === 'CLOSED'}
        isLoading={Boolean(transitioningTo)}
      />
    </div>
  );
};
