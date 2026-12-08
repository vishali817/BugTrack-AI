import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { useParams, useNavigate, useSearchParams, Link } from 'react-router-dom';
import {
  ArrowLeft,
  Pencil,
  Trash2,
  Users,
  Calendar,
  Clock,
  UserCheck,
  LayoutDashboard,
  Shield,
  AlertCircle,
  Bug,
} from 'lucide-react';
import { projectService } from '../../services/projectService';
import { memberService } from '../../services/memberService';
import { issueService } from '../../services/issueService';
import { Project, ProjectMembership, ProjectRole } from '../../types/project';
import { useAuth } from '../../hooks/useAuth';
import { extractApiErrorMessage } from '../../utils/errors';
import { formatDate } from '../../utils/formatters';
import {
  canUpdateProject,
  canDeleteProject,
  canManageMembers,
  canTransitionStatus,
} from '../../utils/permissions';
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '../../components/common/Card';
import { Button } from '../../components/common/Button';
import { Badge, RoleBadge } from '../../components/common/Badge';
import { Spinner } from '../../components/common/Spinner';
import { EmptyState } from '../../components/common/EmptyState';
import { ErrorAlert } from '../../components/common/ErrorAlert';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { EditProjectModal } from './EditProjectModal';
import { ProjectIssueSummary } from './ProjectIssueSummary';
import { ProjectMembersSection } from './ProjectMembersSection';
import { ProjectIssuesSection } from '../issues/ProjectIssuesSection';

type ProjectTab = 'overview' | 'issues' | 'members';

export const ProjectDetailPage: React.FC = () => {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const { user, refreshProfile } = useAuth();

  const paramTab = searchParams.get('tab');
  const initialTab: ProjectTab =
    paramTab === 'members' ? 'members' : paramTab === 'issues' ? 'issues' : 'overview';
  const [activeTab, setActiveTab] = useState<ProjectTab>(initialTab);

  const [project, setProject] = useState<Project | null>(null);
  const [members, setMembers] = useState<ProjectMembership[]>([]);
  const [totalIssuesCount, setTotalIssuesCount] = useState<number>(0);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [membersError, setMembersError] = useState<string | null>(null);
  const [isMembersLoading, setIsMembersLoading] = useState(false);

  const [isEditOpen, setIsEditOpen] = useState(false);
  const [isDeleteOpen, setIsDeleteOpen] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  useEffect(() => {
    const tabParam = searchParams.get('tab');
    if (tabParam === 'members' || tabParam === 'issues' || tabParam === 'overview') {
      setActiveTab(tabParam);
    }
  }, [searchParams]);

  const handleTabChange = (tab: ProjectTab) => {
    setActiveTab(tab);
    setSearchParams(tab === 'overview' ? {} : { tab });
  };

  const fetchProjectData = useCallback(async () => {
    if (!projectId) return;
    setIsLoading(true);
    setError(null);
    setMembersError(null);

    try {
      const [projectData, membersData, issueCount] = await Promise.all([
        projectService.getProject(projectId),
        memberService.listMembers(projectId),
        issueService.getIssueCount(projectId),
      ]);
      setProject(projectData);
      setMembers(membersData);
      setTotalIssuesCount(issueCount);
    } catch (err: unknown) {
      setError(extractApiErrorMessage(err, 'Failed to load project details.'));
      setProject(null);
    } finally {
      setIsLoading(false);
    }
  }, [projectId]);

  const refreshMembersAndProject = useCallback(async () => {
    if (!projectId) return;
    setIsMembersLoading(true);
    setMembersError(null);
    try {
      const [projectData, membersData] = await Promise.all([
        projectService.getProject(projectId),
        memberService.listMembers(projectId),
      ]);
      setProject(projectData);
      setMembers(membersData);
    } catch (err: unknown) {
      setMembersError(extractApiErrorMessage(err, 'Failed to refresh member list.'));
    } finally {
      setIsMembersLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    fetchProjectData();
  }, [fetchProjectData]);

  const currentUserRole: ProjectRole | null = useMemo(() => {
    if (!user) return null;
    const match = members.find((m) => m.user.id === user.id);
    return match ? match.role : null;
  }, [members, user]);

  const handleProjectUpdated = (updated: Project) => {
    setProject(updated);
  };

  const handleConfirmDelete = async () => {
    if (!project) return;
    setDeleteError(null);
    setIsDeleting(true);
    try {
      await projectService.deleteProject(project.id);
      setIsDeleteOpen(false);
      await refreshProfile();
      navigate('/projects', { replace: true });
    } catch (err: unknown) {
      setDeleteError(extractApiErrorMessage(err, 'Failed to delete project.'));
      setIsDeleteOpen(false);
    } finally {
      setIsDeleting(false);
    }
  };

  if (isLoading) {
    return (
      <div className="py-20 flex items-center justify-center">
        <Spinner size="lg" label="Loading project workspace..." />
      </div>
    );
  }

  if (error || !project) {
    return (
      <div className="max-w-2xl mx-auto py-8 space-y-4">
        <Link
          to="/projects"
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-800 transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Back to Projects</span>
        </Link>

        <EmptyState
          icon={<AlertCircle className="w-8 h-8 text-red-500" />}
          title="Project unavailable"
          description={
            error || 'This project does not exist or you do not have membership access to view it.'
          }
          action={
            <div className="flex items-center gap-2.5">
              <Button variant="outline" size="sm" onClick={() => navigate('/projects')}>
                Go to Projects
              </Button>
              <Button size="sm" onClick={fetchProjectData}>
                Retry
              </Button>
            </div>
          }
        />
      </div>
    );
  }

  const canEdit = canUpdateProject(currentUserRole);
  const canDelete = canDeleteProject(currentUserRole);

  return (
    <div className="space-y-6">
      {/* Top Breadcrumb Link */}
      <div>
        <Link
          to="/projects"
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-indigo-600 transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>All Projects</span>
        </Link>
      </div>

      {/* Project Header Card */}
      <Card>
        <CardContent className="p-5 sm:p-6">
          <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-4">
            <div className="space-y-2 min-w-0">
              <div className="flex items-center gap-2.5 flex-wrap">
                <span className="inline-flex items-center px-2.5 py-1 rounded-md bg-slate-100 text-slate-800 font-mono text-xs font-bold tracking-wider border border-slate-200">
                  {project.key}
                </span>
                <RoleBadge role={currentUserRole} />
                <Badge variant="default">
                  {project.member_count} {project.member_count === 1 ? 'member' : 'members'}
                </Badge>
              </div>

              <h1 className="text-2xl font-bold tracking-tight text-slate-900 break-words">
                {project.name}
              </h1>

              <p className="text-sm text-slate-600 max-w-3xl">
                {project.description?.trim() || 'No description provided for this project.'}
              </p>

              <div className="pt-2 flex flex-wrap items-center gap-x-5 gap-y-1.5 text-xs text-slate-500">
                <span className="inline-flex items-center gap-1.5">
                  <UserCheck className="w-3.5 h-3.5 text-slate-400" />
                  <span>
                    Created by{' '}
                    <strong className="font-semibold text-slate-700">
                      {project.created_by_username || 'Unknown'}
                    </strong>
                  </span>
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Calendar className="w-3.5 h-3.5 text-slate-400" />
                  <span>Created {formatDate(project.created_at)}</span>
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Clock className="w-3.5 h-3.5 text-slate-400" />
                  <span>Updated {formatDate(project.updated_at)}</span>
                </span>
              </div>
            </div>

            {/* ADMIN-Only Project Actions */}
            {(canEdit || canDelete) && (
              <div className="flex items-center gap-2 shrink-0">
                {canEdit && (
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setIsEditOpen(true)}
                    leftIcon={<Pencil className="w-3.5 h-3.5" />}
                  >
                    Edit Project
                  </Button>
                )}
                {canDelete && (
                  <Button
                    variant="danger"
                    size="sm"
                    onClick={() => {
                      setDeleteError(null);
                      setIsDeleteOpen(true);
                    }}
                    leftIcon={<Trash2 className="w-3.5 h-3.5" />}
                  >
                    Delete Project
                  </Button>
                )}
              </div>
            )}
          </div>
        </CardContent>
      </Card>

      {deleteError && (
        <ErrorAlert
          variant="error"
          title="Unable to delete project"
          onDismiss={() => setDeleteError(null)}
        >
          {deleteError}
        </ErrorAlert>
      )}

      {/* Navigation Tabs */}
      <div
        role="tablist"
        aria-label="Project sections"
        className="border-b border-slate-200 flex items-center gap-1 overflow-x-auto"
      >
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'overview'}
          onClick={() => handleTabChange('overview')}
          className={`inline-flex items-center gap-2 px-4 py-2.5 text-xs font-semibold border-b-2 transition-colors whitespace-nowrap ${
            activeTab === 'overview'
              ? 'border-indigo-600 text-indigo-600'
              : 'border-transparent text-slate-500 hover:text-slate-800 hover:border-slate-300'
          }`}
        >
          <LayoutDashboard className="w-4 h-4" />
          <span>Overview & Issue Summary</span>
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'issues'}
          onClick={() => handleTabChange('issues')}
          className={`inline-flex items-center gap-2 px-4 py-2.5 text-xs font-semibold border-b-2 transition-colors whitespace-nowrap ${
            activeTab === 'issues'
              ? 'border-indigo-600 text-indigo-600'
              : 'border-transparent text-slate-500 hover:text-slate-800 hover:border-slate-300'
          }`}
        >
          <Bug className="w-4 h-4" />
          <span>Issues</span>
          <span className="px-1.5 py-0.5 rounded-full bg-slate-100 text-slate-700 text-[10px] font-bold">
            {totalIssuesCount}
          </span>
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'members'}
          onClick={() => handleTabChange('members')}
          className={`inline-flex items-center gap-2 px-4 py-2.5 text-xs font-semibold border-b-2 transition-colors whitespace-nowrap ${
            activeTab === 'members'
              ? 'border-indigo-600 text-indigo-600'
              : 'border-transparent text-slate-500 hover:text-slate-800 hover:border-slate-300'
          }`}
        >
          <Users className="w-4 h-4" />
          <span>Members & Roles</span>
          <span className="px-1.5 py-0.5 rounded-full bg-slate-100 text-slate-700 text-[10px] font-bold">
            {members.length}
          </span>
        </button>
      </div>

      {/* Tab Content */}
      {activeTab === 'overview' ? (
        <div className="space-y-6">
          <ProjectIssueSummary
            projectId={project.id}
            projectKey={project.key}
            onViewIssues={() => handleTabChange('issues')}
          />

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            {/* Your Role & Access Card */}
            <Card>
              <CardHeader>
                <div className="flex items-center gap-2">
                  <Shield className="w-4 h-4 text-indigo-600" />
                  <CardTitle>Your Project Permissions</CardTitle>
                </div>
                <CardDescription>
                  Capabilities enforced by your project-scoped role in {project.key}.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3 text-xs">
                <div className="flex items-center justify-between p-3 rounded-xl bg-slate-50 border border-slate-200/70">
                  <span className="text-slate-600 font-medium">Assigned Role</span>
                  <RoleBadge role={currentUserRole} />
                </div>

                <ul className="space-y-2 text-slate-600">
                  <li className="flex items-center justify-between py-1 border-b border-slate-100">
                    <span>Create & comment on issues</span>
                    <Badge variant="success">Allowed</Badge>
                  </li>
                  <li className="flex items-center justify-between py-1 border-b border-slate-100">
                    <span>Update issue status, priority & assignee</span>
                    {canTransitionStatus(currentUserRole) ? (
                      <Badge variant="success">Allowed</Badge>
                    ) : (
                      <Badge variant="default">Admin / Developer</Badge>
                    )}
                  </li>
                  <li className="flex items-center justify-between py-1 border-b border-slate-100">
                    <span>Manage project members & roles</span>
                    {canManageMembers(currentUserRole) ? (
                      <Badge variant="success">Allowed</Badge>
                    ) : (
                      <Badge variant="default">Admin Only</Badge>
                    )}
                  </li>
                  <li className="flex items-center justify-between py-1">
                    <span>Edit or delete project</span>
                    {canUpdateProject(currentUserRole) ? (
                      <Badge variant="success">Allowed</Badge>
                    ) : (
                      <Badge variant="default">Admin Only</Badge>
                    )}
                  </li>
                </ul>
              </CardContent>
            </Card>

            {/* Quick Team Summary Card */}
            <Card>
              <CardHeader className="flex flex-row items-start justify-between gap-4">
                <div>
                  <CardTitle>Team Snapshot</CardTitle>
                  <CardDescription>
                    Current project roster ({members.length}{' '}
                    {members.length === 1 ? 'member' : 'members'})
                  </CardDescription>
                </div>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => handleTabChange('members')}
                >
                  {canManageMembers(currentUserRole) ? 'Manage Members' : 'View All'}
                </Button>
              </CardHeader>
              <CardContent>
                <div className="space-y-2.5">
                  {members.slice(0, 5).map((m) => (
                    <div
                      key={m.id}
                      className="flex items-center justify-between gap-3 p-2.5 rounded-xl bg-slate-50 border border-slate-200/70"
                    >
                      <div className="min-w-0">
                        <div className="text-xs font-semibold text-slate-900 truncate">
                          {m.user.full_name || m.user.username}
                          {user?.id === m.user.id && (
                            <span className="ml-1.5 text-[10px] text-indigo-600 font-bold">
                              (You)
                            </span>
                          )}
                        </div>
                        <div className="text-[11px] text-slate-500 truncate">{m.user.email}</div>
                      </div>
                      <RoleBadge role={m.role} />
                    </div>
                  ))}
                  {members.length > 5 && (
                    <button
                      type="button"
                      onClick={() => handleTabChange('members')}
                      className="w-full text-center text-xs font-semibold text-indigo-600 hover:text-indigo-700 py-1.5"
                    >
                      + {members.length - 5} more members
                    </button>
                  )}
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      ) : activeTab === 'issues' ? (
        <ProjectIssuesSection
          projectId={project.id}
          projectKey={project.key}
          members={members}
          currentUserRole={currentUserRole}
          onIssueCreated={async () => {
            try {
              const count = await issueService.getIssueCount(project.id);
              setTotalIssuesCount(count);
            } catch {
              setTotalIssuesCount((prev) => prev + 1);
            }
          }}
        />
      ) : (
        <ProjectMembersSection
          project={project}
          members={members}
          currentUserRole={currentUserRole}
          isLoading={isMembersLoading}
          error={membersError}
          onRefresh={refreshMembersAndProject}
        />
      )}

      {/* Edit & Delete Modals */}
      <EditProjectModal
        isOpen={isEditOpen}
        project={project}
        onClose={() => setIsEditOpen(false)}
        onUpdated={handleProjectUpdated}
      />

      <ConfirmDialog
        isOpen={isDeleteOpen}
        onClose={() => {
          if (!isDeleting) setIsDeleteOpen(false);
        }}
        onConfirm={handleConfirmDelete}
        title="Delete Project Permanently"
        message={`Are you sure you want to permanently delete "${project.name}" (${project.key})? This action cannot be undone and will delete all issues, comments, attachments, and memberships.`}
        confirmText="Delete Project"
        isDestructive
        isLoading={isDeleting}
      />
    </div>
  );
};
