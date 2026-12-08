import React, { useState, useEffect, useCallback } from 'react';
import {
  Bug,
  CircleDot,
  Clock,
  CheckCircle2,
  Archive,
  AlertOctagon,
  RefreshCw,
} from 'lucide-react';
import { issueService } from '../../services/issueService';
import { extractApiErrorMessage } from '../../utils/errors';
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '../../components/common/Card';
import { Button } from '../../components/common/Button';
import { Spinner } from '../../components/common/Spinner';
import { ErrorAlert } from '../../components/common/ErrorAlert';

export interface ProjectIssueSummaryProps {
  projectId: string;
  projectKey: string;
  onViewIssues?: () => void;
}

interface IssueSummaryCounts {
  total: number;
  open: number;
  inProgress: number;
  resolved: number;
  closed: number;
  criticalPriority: number;
}

export const ProjectIssueSummary: React.FC<ProjectIssueSummaryProps> = ({
  projectId,
  projectKey,
  onViewIssues,
}) => {
  const [counts, setCounts] = useState<IssueSummaryCounts | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchCounts = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const [total, open, inProgress, resolved, closed, criticalPriority] =
        await Promise.all([
          issueService.getIssueCount(projectId),
          issueService.getIssueCount(projectId, { status: 'OPEN' }),
          issueService.getIssueCount(projectId, { status: 'IN_PROGRESS' }),
          issueService.getIssueCount(projectId, { status: 'RESOLVED' }),
          issueService.getIssueCount(projectId, { status: 'CLOSED' }),
          issueService.getIssueCount(projectId, { priority: 'CRITICAL' }),
        ]);

      setCounts({
        total,
        open,
        inProgress,
        resolved,
        closed,
        criticalPriority,
      });
    } catch (err: unknown) {
      setError(extractApiErrorMessage(err, 'Failed to load project issue summary.'));
    } finally {
      setIsLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    fetchCounts();
  }, [fetchCounts]);

  const statItems = counts
    ? [
        {
          label: 'Total Issues',
          value: counts.total,
          icon: <Bug className="w-4 h-4 text-indigo-600" />,
          bg: 'bg-indigo-50',
          border: 'border-indigo-100',
        },
        {
          label: 'Open',
          value: counts.open,
          icon: <CircleDot className="w-4 h-4 text-sky-600" />,
          bg: 'bg-sky-50',
          border: 'border-sky-100',
        },
        {
          label: 'In Progress',
          value: counts.inProgress,
          icon: <Clock className="w-4 h-4 text-amber-600" />,
          bg: 'bg-amber-50',
          border: 'border-amber-100',
        },
        {
          label: 'Resolved',
          value: counts.resolved,
          icon: <CheckCircle2 className="w-4 h-4 text-emerald-600" />,
          bg: 'bg-emerald-50',
          border: 'border-emerald-100',
        },
        {
          label: 'Closed',
          value: counts.closed,
          icon: <Archive className="w-4 h-4 text-slate-600" />,
          bg: 'bg-slate-100',
          border: 'border-slate-200',
        },
        {
          label: 'Critical Priority',
          value: counts.criticalPriority,
          icon: <AlertOctagon className="w-4 h-4 text-red-600" />,
          bg: 'bg-red-50',
          border: 'border-red-100',
        },
      ]
    : [];

  return (
    <Card>
      <CardHeader className="flex flex-col sm:flex-row sm:items-start justify-between gap-4 pb-4">
        <div>
          <CardTitle>Project Issue Summary ({projectKey})</CardTitle>
          <CardDescription>
            Live issue counts for this project computed from paginated backend endpoints.
          </CardDescription>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="ghost"
            size="sm"
            onClick={fetchCounts}
            disabled={isLoading}
            leftIcon={<RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />}
          >
            Refresh
          </Button>
          {onViewIssues && (
            <Button variant="outline" size="sm" onClick={onViewIssues}>
              Browse Issues
            </Button>
          )}
        </div>
      </CardHeader>

      <CardContent>
        {isLoading ? (
          <div className="py-10 flex items-center justify-center">
            <Spinner size="md" label="Loading project issue counts..." />
          </div>
        ) : error ? (
          <ErrorAlert variant="error" title="Could not retrieve issue summary">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <span>{error}</span>
              <Button variant="outline" size="sm" onClick={fetchCounts}>
                Retry
              </Button>
            </div>
          </ErrorAlert>
        ) : counts ? (
          <div className="space-y-5">
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
              {statItems.map((item) => (
                <div
                  key={item.label}
                  className={`p-3.5 rounded-xl border ${item.border} bg-white flex flex-col justify-between`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[11px] font-semibold text-slate-500">
                      {item.label}
                    </span>
                    <div className={`p-1.5 rounded-lg ${item.bg}`}>{item.icon}</div>
                  </div>
                  <div className="text-xl font-bold text-slate-900 mt-2">{item.value}</div>
                </div>
              ))}
            </div>

            {counts.total > 0 ? (
              <div>
                <div className="flex items-center justify-between text-xs text-slate-500 mb-1.5">
                  <span className="font-medium">Status Breakdown ({projectKey})</span>
                  <span>
                    {counts.resolved + counts.closed} of {counts.total} resolved or closed
                  </span>
                </div>
                <div className="w-full h-2.5 rounded-full bg-slate-100 overflow-hidden flex">
                  {counts.open > 0 && (
                    <div
                      className="bg-sky-500 h-full"
                      style={{ width: `${(counts.open / counts.total) * 100}%` }}
                      title={`Open: ${counts.open}`}
                    />
                  )}
                  {counts.inProgress > 0 && (
                    <div
                      className="bg-amber-500 h-full"
                      style={{ width: `${(counts.inProgress / counts.total) * 100}%` }}
                      title={`In Progress: ${counts.inProgress}`}
                    />
                  )}
                  {counts.resolved > 0 && (
                    <div
                      className="bg-emerald-500 h-full"
                      style={{ width: `${(counts.resolved / counts.total) * 100}%` }}
                      title={`Resolved: ${counts.resolved}`}
                    />
                  )}
                  {counts.closed > 0 && (
                    <div
                      className="bg-slate-400 h-full"
                      style={{ width: `${(counts.closed / counts.total) * 100}%` }}
                      title={`Closed: ${counts.closed}`}
                    />
                  )}
                </div>
              </div>
            ) : (
              <p className="text-xs text-slate-500 bg-slate-50 border border-slate-200/70 rounded-lg px-3.5 py-2.5">
                No issues have been reported in project <strong>{projectKey}</strong> yet.
              </p>
            )}
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
};
