import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  FolderPlus,
  Search,
  Users,
  Calendar,
  ArrowRight,
  Pencil,
  Trash2,
  FolderGit2,
  ShieldCheck,
  Code2,
  RefreshCw,
} from 'lucide-react';
import { projectService } from '../../services/projectService';
import { ProjectListItem, ProjectRole } from '../../types/project';
import { useAuth } from '../../hooks/useAuth';
import { extractApiErrorMessage } from '../../utils/errors';
import { formatDate } from '../../utils/formatters';
import { canUpdateProject, canDeleteProject } from '../../utils/permissions';
import { Card, CardContent } from '../../components/common/Card';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { Select } from '../../components/common/Select';
import { RoleBadge } from '../../components/common/Badge';
import { Spinner } from '../../components/common/Spinner';
import { EmptyState } from '../../components/common/EmptyState';
import { ErrorAlert } from '../../components/common/ErrorAlert';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { CreateProjectModal } from './CreateProjectModal';
import { EditProjectModal } from './EditProjectModal';

type RoleFilterValue = 'ALL' | ProjectRole;

export const ProjectsPage: React.FC = () => {
  const { user, refreshProfile } = useAuth();
  const navigate = useNavigate();

  const [projects, setProjects] = useState<ProjectListItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const [searchQuery, setSearchQuery] = useState('');
  const [roleFilter, setRoleFilter] = useState<RoleFilterValue>('ALL');

  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [editingProject, setEditingProject] = useState<ProjectListItem | null>(null);
  const [deletingProject, setDeletingProject] = useState<ProjectListItem | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  const fetchProjects = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await projectService.listProjects();
      setProjects(data);
    } catch (err: unknown) {
      setError(extractApiErrorMessage(err, 'Failed to load projects.'));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchProjects();
  }, [fetchProjects]);

  const roleCounts = useMemo(() => {
    return {
      total: projects.length,
      admin: projects.filter((p) => p.your_role === 'ADMIN').length,
      contributor: projects.filter(
        (p) => p.your_role === 'DEVELOPER' || p.your_role === 'REPORTER'
      ).length,
    };
  }, [projects]);

  const filteredProjects = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    return projects.filter((project) => {
      const matchesRole = roleFilter === 'ALL' || project.your_role === roleFilter;
      if (!matchesRole) return false;

      if (!query) return true;
      return (
        project.name.toLowerCase().includes(query) ||
        project.key.toLowerCase().includes(query) ||
        (project.description || '').toLowerCase().includes(query)
      );
    });
  }, [projects, searchQuery, roleFilter]);

  const handleProjectCreated = async (created: { id: string }) => {
    await Promise.all([fetchProjects(), refreshProfile()]);
    navigate(`/projects/${created.id}`);
  };

  const handleProjectUpdated = async () => {
    await fetchProjects();
  };

  const handleConfirmDelete = async () => {
    if (!deletingProject) return;
    setActionError(null);
    setIsDeleting(true);
    try {
      await projectService.deleteProject(deletingProject.id);
      setDeletingProject(null);
      await Promise.all([fetchProjects(), refreshProfile()]);
    } catch (err: unknown) {
      setActionError(extractApiErrorMessage(err, 'Failed to delete project.'));
      setDeletingProject(null);
    } finally {
      setIsDeleting(false);
    }
  };

  const hasActiveFilters = searchQuery.trim().length > 0 || roleFilter !== 'ALL';

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Projects</h1>
          <p className="text-sm text-slate-500 mt-1">
            Manage workspaces you belong to, inspect issue summaries, and configure team access.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <Button
            variant="outline"
            size="sm"
            onClick={fetchProjects}
            disabled={isLoading}
            leftIcon={<RefreshCw className={`w-4 h-4 ${isLoading ? 'animate-spin' : ''}`} />}
          >
            Refresh
          </Button>
          <Button
            size="sm"
            onClick={() => setIsCreateOpen(true)}
            leftIcon={<FolderPlus className="w-4 h-4" />}
          >
            New Project
          </Button>
        </div>
      </div>

      {/* Real Workspace Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Card>
          <CardContent className="p-5 flex items-center gap-3.5">
            <div className="p-3 bg-indigo-50 rounded-xl text-indigo-600 shrink-0">
              <FolderGit2 className="w-5 h-5" />
            </div>
            <div>
              <div className="text-xs font-medium text-slate-500">Accessible Projects</div>
              <div className="text-xl font-bold text-slate-900 mt-0.5">
                {isLoading ? '—' : roleCounts.total}
              </div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-5 flex items-center gap-3.5">
            <div className="p-3 bg-emerald-50 rounded-xl text-emerald-600 shrink-0">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <div>
              <div className="text-xs font-medium text-slate-500">Administered by You</div>
              <div className="text-xl font-bold text-slate-900 mt-0.5">
                {isLoading ? '—' : roleCounts.admin}
              </div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-5 flex items-center gap-3.5">
            <div className="p-3 bg-sky-50 rounded-xl text-sky-600 shrink-0">
              <Code2 className="w-5 h-5" />
            </div>
            <div>
              <div className="text-xs font-medium text-slate-500">Developer / Reporter</div>
              <div className="text-xl font-bold text-slate-900 mt-0.5">
                {isLoading ? '—' : roleCounts.contributor}
              </div>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Action / Mutation Errors */}
      {actionError && (
        <ErrorAlert variant="error" title="Action failed" onDismiss={() => setActionError(null)}>
          {actionError}
        </ErrorAlert>
      )}

      {/* Filter & Search Bar */}
      {!error && (projects.length > 0 || hasActiveFilters) && (
        <Card>
          <CardContent className="p-4">
            <div className="flex flex-col sm:flex-row gap-3">
              <div className="flex-1">
                <Input
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search by project name, key, or description..."
                  leftIcon={<Search className="w-4 h-4" />}
                  aria-label="Search projects"
                />
              </div>
              <div className="w-full sm:w-48">
                <Select
                  value={roleFilter}
                  onChange={(e) => setRoleFilter(e.target.value as RoleFilterValue)}
                  aria-label="Filter by role"
                  options={[
                    { value: 'ALL', label: 'All Roles' },
                    { value: 'ADMIN', label: 'Admin' },
                    { value: 'DEVELOPER', label: 'Developer' },
                    { value: 'REPORTER', label: 'Reporter' },
                  ]}
                />
              </div>
              {hasActiveFilters && (
                <Button
                  variant="ghost"
                  size="md"
                  onClick={() => {
                    setSearchQuery('');
                    setRoleFilter('ALL');
                  }}
                >
                  Clear
                </Button>
              )}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Main Content States */}
      {isLoading ? (
        <div className="py-16 flex items-center justify-center">
          <Spinner size="lg" label="Loading your projects..." />
        </div>
      ) : error ? (
        <ErrorAlert
          variant="error"
          title="Unable to load projects"
          className="items-center"
        >
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <span>{error}</span>
            <Button variant="outline" size="sm" onClick={fetchProjects}>
              Try Again
            </Button>
          </div>
        </ErrorAlert>
      ) : projects.length === 0 ? (
        <EmptyState
          title="No projects yet"
          description={`Welcome${user?.first_name ? `, ${user.first_name}` : ''}! Create a new project to start tracking issues, or ask a project administrator to add your registered account.`}
          action={
            <Button
              onClick={() => setIsCreateOpen(true)}
              leftIcon={<FolderPlus className="w-4 h-4" />}
            >
              Create First Project
            </Button>
          }
        />
      ) : filteredProjects.length === 0 ? (
        <EmptyState
          title="No matching projects"
          description="No projects match your current search or role filter."
          action={
            <Button
              variant="outline"
              onClick={() => {
                setSearchQuery('');
                setRoleFilter('ALL');
              }}
            >
              Reset Filters
            </Button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
          {filteredProjects.map((project) => {
            const canEdit = canUpdateProject(project.your_role);
            const canDelete = canDeleteProject(project.your_role);

            return (
              <Card
                key={project.id}
                className="flex flex-col justify-between hover:border-indigo-200 hover:shadow-md transition-all"
              >
                <CardContent className="p-5 flex-1 flex flex-col">
                  {/* Top Row: Key Badge + Role Badge */}
                  <div className="flex items-center justify-between gap-2 mb-3">
                    <span className="inline-flex items-center px-2.5 py-1 rounded-md bg-slate-100 text-slate-700 font-mono text-xs font-bold tracking-wider border border-slate-200">
                      {project.key}
                    </span>
                    <RoleBadge role={project.your_role} />
                  </div>

                  {/* Title & Description */}
                  <Link
                    to={`/projects/${project.id}`}
                    className="group inline-block focus:outline-none"
                  >
                    <h2 className="text-base font-bold text-slate-900 group-hover:text-indigo-600 transition-colors line-clamp-1">
                      {project.name}
                    </h2>
                  </Link>

                  <p className="text-xs text-slate-500 mt-1.5 line-clamp-2 flex-1">
                    {project.description?.trim() || 'No description provided.'}
                  </p>

                  {/* Metadata */}
                  <div className="mt-4 pt-3.5 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
                    <span className="inline-flex items-center gap-1.5">
                      <Users className="w-3.5 h-3.5 text-slate-400" />
                      <span>
                        {project.member_count}{' '}
                        {project.member_count === 1 ? 'member' : 'members'}
                      </span>
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                      <Calendar className="w-3.5 h-3.5 text-slate-400" />
                      <span>{formatDate(project.created_at).split(',')[0]}</span>
                    </span>
                  </div>
                </CardContent>

                {/* Card Footer Actions */}
                <div className="px-5 py-3 bg-slate-50/70 border-t border-slate-100 rounded-b-xl flex items-center justify-between gap-2">
                  <Link
                    to={`/projects/${project.id}`}
                    className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-600 hover:text-indigo-700 transition-colors"
                  >
                    <span>Open Project</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </Link>

                  {(canEdit || canDelete) && (
                    <div className="flex items-center gap-1">
                      {canEdit && (
                        <button
                          type="button"
                          onClick={() => setEditingProject(project)}
                          className="p-1.5 rounded-lg text-slate-400 hover:text-indigo-600 hover:bg-indigo-50 transition-colors"
                          title="Edit project"
                          aria-label={`Edit ${project.name}`}
                        >
                          <Pencil className="w-3.5 h-3.5" />
                        </button>
                      )}
                      {canDelete && (
                        <button
                          type="button"
                          onClick={() => setDeletingProject(project)}
                          className="p-1.5 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50 transition-colors"
                          title="Delete project"
                          aria-label={`Delete ${project.name}`}
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      )}
                    </div>
                  )}
                </div>
              </Card>
            );
          })}
        </div>
      )}

      {/* Modals */}
      <CreateProjectModal
        isOpen={isCreateOpen}
        onClose={() => setIsCreateOpen(false)}
        onCreated={handleProjectCreated}
      />

      <EditProjectModal
        isOpen={Boolean(editingProject)}
        project={editingProject}
        onClose={() => setEditingProject(null)}
        onUpdated={handleProjectUpdated}
      />

      <ConfirmDialog
        isOpen={Boolean(deletingProject)}
        onClose={() => {
          if (!isDeleting) setDeletingProject(null);
        }}
        onConfirm={handleConfirmDelete}
        title="Delete Project"
        message={
          deletingProject
            ? `Are you sure you want to permanently delete "${deletingProject.name}" (${deletingProject.key})? All issues, comments, attachments, and memberships in this project will be permanently removed.`
            : ''
        }
        confirmText="Delete Project"
        isDestructive
        isLoading={isDeleting}
      />
    </div>
  );
};
