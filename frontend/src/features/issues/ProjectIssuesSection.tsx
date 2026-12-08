import React, { useState, useEffect, useCallback } from 'react';
import { Link } from 'react-router-dom';
import {
  Plus,
  Search,
  FilterX,
  RefreshCw,
  Bug,
  User as UserIcon,
  MessageSquare,
} from 'lucide-react';
import { issueService } from '../../services/issueService';
import {
  IssueListItem,
  IssueDetail,
  IssueStatus,
  IssuePriority,
  IssueSeverity,
  IssueCategory,
  IssueFilters,
} from '../../types/issue';
import { ProjectMembership, ProjectRole } from '../../types/project';
import { canCreateIssue } from '../../utils/permissions';
import { extractApiErrorMessage } from '../../utils/errors';
import { formatRelativeTime } from '../../utils/formatters';
import {
  ISSUE_STATUS_OPTIONS,
  ISSUE_PRIORITY_OPTIONS,
  ISSUE_SEVERITY_OPTIONS,
  ISSUE_CATEGORY_OPTIONS,
  ISSUE_ORDERING_OPTIONS,
  IssueOrdering,
  formatCategoryLabel,
} from './issueConstants';
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '../../components/common/Card';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { Select } from '../../components/common/Select';
import { Badge, StatusBadge, PriorityBadge, SeverityBadge } from '../../components/common/Badge';
import {
  Table,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
} from '../../components/common/Table';
import { Pagination } from '../../components/common/Pagination';
import { Spinner, LoadingOverlay } from '../../components/common/Spinner';
import { EmptyState } from '../../components/common/EmptyState';
import { ErrorAlert } from '../../components/common/ErrorAlert';
import { CreateIssueModal } from './CreateIssueModal';

export interface ProjectIssuesSectionProps {
  projectId: string;
  projectKey: string;
  members: ProjectMembership[];
  currentUserRole: ProjectRole | null;
  initialStatusFilter?: IssueStatus | '';
  onIssueCreated?: (issue: IssueDetail) => void | Promise<void>;
}

const DEFAULT_PAGE_SIZE = 20;

export const ProjectIssuesSection: React.FC<ProjectIssuesSectionProps> = ({
  projectId,
  projectKey,
  members,
  currentUserRole,
  initialStatusFilter = '',
  onIssueCreated,
}) => {
  const [issues, setIssues] = useState<IssueListItem[]>([]);
  const [totalCount, setTotalCount] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Query state aligned with backend ProjectIssuesListCreateView
  const [searchInput, setSearchInput] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<IssueStatus | ''>(initialStatusFilter);
  const [priorityFilter, setPriorityFilter] = useState<IssuePriority | ''>('');
  const [severityFilter, setSeverityFilter] = useState<IssueSeverity | ''>('');
  const [categoryFilter, setCategoryFilter] = useState<IssueCategory | ''>('');
  const [assigneeFilter, setAssigneeFilter] = useState<string>('');
  const [ordering, setOrdering] = useState<IssueOrdering>('-created_at');
  const [page, setPage] = useState(1);

  const [isCreateOpen, setIsCreateOpen] = useState(false);

  // Sync external initial status filter changes
  useEffect(() => {
    if (initialStatusFilter !== undefined) {
      setStatusFilter(initialStatusFilter);
      setPage(1);
    }
  }, [initialStatusFilter]);

  // Debounce text search
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
      setPage(1);
    }, 300);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  const fetchIssues = useCallback(
    async (background = false) => {
      if (background) {
        setIsRefreshing(true);
      } else {
        setIsLoading(true);
      }
      setError(null);

      try {
        const filters: IssueFilters = {
          page,
          page_size: DEFAULT_PAGE_SIZE,
          ordering,
        };
        if (debouncedSearch) filters.search = debouncedSearch;
        if (statusFilter) filters.status = statusFilter;
        if (priorityFilter) filters.priority = priorityFilter;
        if (severityFilter) filters.severity = severityFilter;
        if (categoryFilter) filters.category = categoryFilter;
        if (assigneeFilter) filters.assignee_id = assigneeFilter;

        const data = await issueService.listIssues(projectId, filters);
        setIssues(data.results);
        setTotalCount(data.count);
      } catch (err: unknown) {
        setError(extractApiErrorMessage(err, 'Failed to load issues.'));
      } finally {
        setIsLoading(false);
        setIsRefreshing(false);
      }
    },
    [
      projectId,
      page,
      ordering,
      debouncedSearch,
      statusFilter,
      priorityFilter,
      severityFilter,
      categoryFilter,
      assigneeFilter,
    ]
  );

  useEffect(() => {
    fetchIssues(issues.length > 0);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fetchIssues]);

  const handleResetFilters = () => {
    setSearchInput('');
    setDebouncedSearch('');
    setStatusFilter('');
    setPriorityFilter('');
    setSeverityFilter('');
    setCategoryFilter('');
    setAssigneeFilter('');
    setOrdering('-created_at');
    setPage(1);
  };

  const hasActiveFilters = Boolean(
    debouncedSearch ||
      statusFilter ||
      priorityFilter ||
      severityFilter ||
      categoryFilter ||
      assigneeFilter ||
      ordering !== '-created_at'
  );

  const canCreate = canCreateIssue(currentUserRole);

  const handleCreated = async (created: IssueDetail) => {
    setPage(1);
    await fetchIssues(true);
    if (onIssueCreated) {
      await onIssueCreated(created);
    }
  };

  const assigneeOptions = [
    { value: '', label: 'All Assignees' },
    ...members.map((m) => ({
      value: m.user.id,
      label: m.user.full_name || m.user.username,
    })),
  ];

  return (
    <div className="space-y-5">
      <Card>
        <CardHeader className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-100">
          <div>
            <div className="flex items-center gap-2">
              <CardTitle>Project Issues ({projectKey})</CardTitle>
              <Badge variant="default">{totalCount}</Badge>
            </div>
            <CardDescription className="mt-1">
              Search, filter, sort, and inspect issues tracked in {projectKey}.
            </CardDescription>
          </div>

          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => fetchIssues(true)}
              disabled={isLoading || isRefreshing}
              leftIcon={
                <RefreshCw
                  className={`w-3.5 h-3.5 ${isLoading || isRefreshing ? 'animate-spin' : ''}`}
                />
              }
            >
              Refresh
            </Button>
            {canCreate && (
              <Button
                size="sm"
                onClick={() => setIsCreateOpen(true)}
                leftIcon={<Plus className="w-4 h-4" />}
              >
                Create Issue
              </Button>
            )}
          </div>
        </CardHeader>

        {/* Search & Filters Toolbar */}
        <div className="p-4 sm:px-6 bg-slate-50/70 border-b border-slate-200/80 space-y-3">
          <div className="flex flex-col lg:flex-row gap-3">
            <div className="flex-1">
              <Input
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search by issue key (e.g. CORE-1), title, or description..."
                leftIcon={<Search className="w-4 h-4" />}
                aria-label="Search issues"
              />
            </div>

            <div className="w-full lg:w-52">
              <Select
                value={ordering}
                onChange={(e) => {
                  setOrdering(e.target.value as IssueOrdering);
                  setPage(1);
                }}
                aria-label="Sort issues"
                options={ISSUE_ORDERING_OPTIONS}
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5">
            <Select
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value as IssueStatus | '');
                setPage(1);
              }}
              aria-label="Filter by status"
              options={[{ value: '', label: 'All Statuses' }, ...ISSUE_STATUS_OPTIONS]}
            />

            <Select
              value={priorityFilter}
              onChange={(e) => {
                setPriorityFilter(e.target.value as IssuePriority | '');
                setPage(1);
              }}
              aria-label="Filter by priority"
              options={[{ value: '', label: 'All Priorities' }, ...ISSUE_PRIORITY_OPTIONS]}
            />

            <Select
              value={severityFilter}
              onChange={(e) => {
                setSeverityFilter(e.target.value as IssueSeverity | '');
                setPage(1);
              }}
              aria-label="Filter by severity"
              options={[{ value: '', label: 'All Severities' }, ...ISSUE_SEVERITY_OPTIONS]}
            />

            <Select
              value={categoryFilter}
              onChange={(e) => {
                setCategoryFilter(e.target.value as IssueCategory | '');
                setPage(1);
              }}
              aria-label="Filter by category"
              options={[{ value: '', label: 'All Categories' }, ...ISSUE_CATEGORY_OPTIONS]}
            />

            <Select
              value={assigneeFilter}
              onChange={(e) => {
                setAssigneeFilter(e.target.value);
                setPage(1);
              }}
              aria-label="Filter by assignee"
              options={assigneeOptions}
            />
          </div>

          {hasActiveFilters && (
            <div className="flex items-center justify-between pt-1">
              <span className="text-xs text-slate-500">
                Showing {totalCount} matching {totalCount === 1 ? 'issue' : 'issues'}
              </span>
              <Button
                variant="ghost"
                size="sm"
                onClick={handleResetFilters}
                leftIcon={<FilterX className="w-3.5 h-3.5" />}
              >
                Reset Filters
              </Button>
            </div>
          )}
        </div>

        <CardContent className="p-0 relative">
          {isRefreshing && !isLoading && <LoadingOverlay label="Updating issues..." />}

          {isLoading ? (
            <div className="py-16 flex items-center justify-center">
              <Spinner size="lg" label="Loading project issues..." />
            </div>
          ) : error ? (
            <div className="p-5 sm:p-6">
              <ErrorAlert variant="error" title="Unable to load issues">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <span>{error}</span>
                  <Button variant="outline" size="sm" onClick={() => fetchIssues(false)}>
                    Retry
                  </Button>
                </div>
              </ErrorAlert>
            </div>
          ) : issues.length === 0 ? (
            <div className="p-5 sm:p-6">
              {hasActiveFilters ? (
                <EmptyState
                  icon={<Search className="w-8 h-8 text-slate-400" />}
                  title="No matching issues"
                  description="Try adjusting your search query or clearing one or more active filters."
                  action={
                    <Button variant="outline" size="sm" onClick={handleResetFilters}>
                      Clear Filters
                    </Button>
                  }
                />
              ) : (
                <EmptyState
                  icon={<Bug className="w-8 h-8 text-slate-400" />}
                  title="No issues reported yet"
                  description={`Project ${projectKey} does not have any tracked issues yet.`}
                  action={
                    canCreate ? (
                      <Button
                        size="sm"
                        onClick={() => setIsCreateOpen(true)}
                        leftIcon={<Plus className="w-4 h-4" />}
                      >
                        Report First Issue
                      </Button>
                    ) : undefined
                  }
                />
              )}
            </div>
          ) : (
            <>
              {/* Desktop & Tablet Table */}
              <div className="hidden md:block">
                <Table className="border-0 rounded-none shadow-none">
                  <TableHeader>
                    <TableRow>
                      <TableHead className="w-28">Key</TableHead>
                      <TableHead>Title & Category</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead>Priority</TableHead>
                      <TableHead>Severity</TableHead>
                      <TableHead>Assignee</TableHead>
                      <TableHead>Updated</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {issues.map((issue) => (
                      <TableRow key={issue.id}>
                        <TableCell className="whitespace-nowrap">
                          <Link
                            to={`/projects/${projectId}/issues/${issue.id}`}
                            className="inline-flex items-center px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-mono text-xs font-bold hover:bg-indigo-50 hover:text-indigo-700 transition-colors border border-slate-200"
                          >
                            {issue.issue_key}
                          </Link>
                        </TableCell>

                        <TableCell className="max-w-md">
                          <Link
                            to={`/projects/${projectId}/issues/${issue.id}`}
                            className="font-semibold text-slate-900 hover:text-indigo-600 transition-colors block truncate"
                          >
                            {issue.title}
                          </Link>
                          <div className="flex items-center gap-2 text-[11px] text-slate-500 mt-0.5">
                            <span>{formatCategoryLabel(issue.category)}</span>
                            <span>·</span>
                            <span>
                              Reported by {issue.reporter.full_name || issue.reporter.username}
                            </span>
                          </div>
                        </TableCell>

                        <TableCell className="whitespace-nowrap">
                          <StatusBadge status={issue.status} />
                        </TableCell>

                        <TableCell className="whitespace-nowrap">
                          <PriorityBadge priority={issue.priority} />
                        </TableCell>

                        <TableCell className="whitespace-nowrap">
                          <SeverityBadge severity={issue.severity} />
                        </TableCell>

                        <TableCell className="whitespace-nowrap text-xs">
                          {issue.assignee ? (
                            <span className="inline-flex items-center gap-1.5 text-slate-800 font-medium">
                              <UserIcon className="w-3.5 h-3.5 text-slate-400" />
                              {issue.assignee.full_name || issue.assignee.username}
                            </span>
                          ) : (
                            <span className="text-slate-400 italic">Unassigned</span>
                          )}
                        </TableCell>

                        <TableCell className="whitespace-nowrap text-xs text-slate-500">
                          {formatRelativeTime(issue.updated_at)}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>

              {/* Mobile Card List */}
              <div className="md:hidden divide-y divide-slate-100">
                {issues.map((issue) => (
                  <Link
                    key={issue.id}
                    to={`/projects/${projectId}/issues/${issue.id}`}
                    className="block p-4 hover:bg-slate-50 transition-colors space-y-2.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="inline-flex items-center px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-mono text-xs font-bold border border-slate-200">
                        {issue.issue_key}
                      </span>
                      <StatusBadge status={issue.status} />
                    </div>

                    <h3 className="text-sm font-semibold text-slate-900 leading-snug">
                      {issue.title}
                    </h3>

                    <div className="flex items-center gap-1.5 flex-wrap">
                      <PriorityBadge priority={issue.priority} />
                      <SeverityBadge severity={issue.severity} />
                      <Badge variant="default">{formatCategoryLabel(issue.category)}</Badge>
                    </div>

                    <div className="flex items-center justify-between text-xs text-slate-500 pt-1">
                      <span className="inline-flex items-center gap-1 truncate">
                        <MessageSquare className="w-3 h-3 text-slate-400 shrink-0" />
                        <span>
                          {issue.assignee
                            ? `Assigned: ${issue.assignee.full_name || issue.assignee.username}`
                            : 'Unassigned'}
                        </span>
                      </span>
                      <span className="shrink-0">{formatRelativeTime(issue.updated_at)}</span>
                    </div>
                  </Link>
                ))}
              </div>

              {/* Server-Side Pagination */}
              <Pagination
                currentPage={page}
                totalCount={totalCount}
                pageSize={DEFAULT_PAGE_SIZE}
                onPageChange={(nextPage) => setPage(nextPage)}
              />
            </>
          )}
        </CardContent>
      </Card>

      <CreateIssueModal
        isOpen={isCreateOpen}
        projectId={projectId}
        projectKey={projectKey}
        members={members}
        currentUserRole={currentUserRole}
        onClose={() => setIsCreateOpen(false)}
        onCreated={handleCreated}
      />
    </div>
  );
};
