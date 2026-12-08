import React, { useState, useEffect, useCallback } from 'react';
import {
  History,
  PlusCircle,
  ArrowRightLeft,
  Flag,
  AlertTriangle,
  UserCheck,
  Pencil,
  MessageSquarePlus,
  MessageSquare,
  MessageSquareX,
  Paperclip,
  Trash2,
  RefreshCw,
} from 'lucide-react';
import { issueService } from '../../services/issueService';
import { IssueHistory, HistoryEventType } from '../../types/history';
import { extractApiErrorMessage } from '../../utils/errors';
import { formatDate, formatRelativeTime } from '../../utils/formatters';
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '../../components/common/Card';
import { Button } from '../../components/common/Button';
import { Badge } from '../../components/common/Badge';
import { Spinner } from '../../components/common/Spinner';
import { EmptyState } from '../../components/common/EmptyState';
import { ErrorAlert } from '../../components/common/ErrorAlert';

export interface IssueActivityTimelineProps {
  projectId: string;
  issueId: string;
  refreshTrigger?: number;
}

function getEventIconConfig(eventType: HistoryEventType): {
  icon: React.ReactNode;
  bgClass: string;
} {
  switch (eventType) {
    case 'ISSUE_CREATED':
      return {
        icon: <PlusCircle className="w-4 h-4 text-emerald-600" />,
        bgClass: 'bg-emerald-50 border-emerald-200',
      };
    case 'STATUS_CHANGED':
      return {
        icon: <ArrowRightLeft className="w-4 h-4 text-indigo-600" />,
        bgClass: 'bg-indigo-50 border-indigo-200',
      };
    case 'PRIORITY_CHANGED':
      return {
        icon: <Flag className="w-4 h-4 text-amber-600" />,
        bgClass: 'bg-amber-50 border-amber-200',
      };
    case 'SEVERITY_CHANGED':
      return {
        icon: <AlertTriangle className="w-4 h-4 text-orange-600" />,
        bgClass: 'bg-orange-50 border-orange-200',
      };
    case 'ASSIGNEE_CHANGED':
      return {
        icon: <UserCheck className="w-4 h-4 text-sky-600" />,
        bgClass: 'bg-sky-50 border-sky-200',
      };
    case 'COMMENT_ADDED':
      return {
        icon: <MessageSquarePlus className="w-4 h-4 text-indigo-600" />,
        bgClass: 'bg-indigo-50 border-indigo-200',
      };
    case 'COMMENT_MODIFIED':
      return {
        icon: <MessageSquare className="w-4 h-4 text-slate-600" />,
        bgClass: 'bg-slate-100 border-slate-200',
      };
    case 'COMMENT_DELETED':
      return {
        icon: <MessageSquareX className="w-4 h-4 text-red-600" />,
        bgClass: 'bg-red-50 border-red-200',
      };
    case 'ATTACHMENT_ADDED':
      return {
        icon: <Paperclip className="w-4 h-4 text-emerald-600" />,
        bgClass: 'bg-emerald-50 border-emerald-200',
      };
    case 'ATTACHMENT_DELETED':
      return {
        icon: <Trash2 className="w-4 h-4 text-red-600" />,
        bgClass: 'bg-red-50 border-red-200',
      };
    case 'FIELD_UPDATED':
    default:
      return {
        icon: <Pencil className="w-4 h-4 text-slate-600" />,
        bgClass: 'bg-slate-100 border-slate-200',
      };
  }
}

function renderEventDetails(entry: IssueHistory): React.ReactNode {
  const { event_type, field_name, old_value, new_value } = entry;

  if (event_type === 'ISSUE_CREATED') {
    return new_value ? (
      <p className="text-xs text-slate-600 mt-1">{new_value}</p>
    ) : null;
  }

  if (event_type === 'COMMENT_ADDED') {
    return (
      <p className="text-xs text-slate-600 mt-1">Added a comment to the discussion.</p>
    );
  }

  if (event_type === 'COMMENT_DELETED') {
    return (
      <p className="text-xs text-slate-600 mt-1">
        Deleted comment
        {old_value ? (
          <>
            : <span className="italic text-slate-500">"{old_value}"</span>
          </>
        ) : (
          '.'
        )}
      </p>
    );
  }

  if (event_type === 'COMMENT_MODIFIED') {
    return (
      <div className="text-xs text-slate-600 mt-1 space-y-1">
        {old_value && (
          <div className="text-slate-500">
            <span className="font-medium">Previous:</span>{' '}
            <span className="line-through">{old_value}</span>
          </div>
        )}
        {new_value && (
          <div className="text-slate-700">
            <span className="font-medium">Updated:</span> {new_value}
          </div>
        )}
      </div>
    );
  }

  if (event_type === 'ATTACHMENT_ADDED') {
    return (
      <p className="text-xs text-slate-600 mt-1">
        Uploaded file{' '}
        <span className="font-mono font-semibold text-slate-800">
          {new_value || 'unknown file'}
        </span>
      </p>
    );
  }

  if (event_type === 'ATTACHMENT_DELETED') {
    return (
      <p className="text-xs text-slate-600 mt-1">
        Removed file{' '}
        <span className="font-mono font-semibold text-slate-800">
          {old_value || 'unknown file'}
        </span>
      </p>
    );
  }

  // Generic field / status / priority / severity / assignee change
  if (old_value || new_value) {
    const formattedField = field_name ? field_name.replace(/_/g, ' ') : 'Field';
    return (
      <div className="text-xs text-slate-600 mt-1 flex flex-wrap items-center gap-1.5">
        <span className="capitalize font-medium text-slate-700">{formattedField}:</span>
        {old_value && (
          <span className="px-1.5 py-0.5 rounded bg-slate-100 text-slate-600 line-through">
            {old_value}
          </span>
        )}
        {old_value && new_value && <span className="text-slate-400">→</span>}
        {new_value && (
          <span className="px-1.5 py-0.5 rounded bg-indigo-50 text-indigo-700 font-medium">
            {new_value}
          </span>
        )}
      </div>
    );
  }

  return null;
}

export const IssueActivityTimeline: React.FC<IssueActivityTimelineProps> = ({
  projectId,
  issueId,
  refreshTrigger = 0,
}) => {
  const [history, setHistory] = useState<IssueHistory[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchHistory = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await issueService.getIssueHistory(projectId, issueId);
      setHistory(data);
    } catch (err: unknown) {
      setError(extractApiErrorMessage(err, 'Failed to load activity timeline.'));
    } finally {
      setIsLoading(false);
    }
  }, [projectId, issueId]);

  useEffect(() => {
    fetchHistory();
  }, [fetchHistory, refreshTrigger]);

  return (
    <Card>
      <CardHeader className="flex flex-row items-start justify-between gap-4 border-b border-slate-100">
        <div>
          <div className="flex items-center gap-2">
            <History className="w-4 h-4 text-indigo-600" />
            <CardTitle>Activity Timeline</CardTitle>
            <Badge variant="default">{history.length}</Badge>
          </div>
          <CardDescription className="mt-1">
            Read-only chronological audit trail recorded by the server.
          </CardDescription>
        </div>

        <Button
          variant="ghost"
          size="sm"
          onClick={fetchHistory}
          disabled={isLoading}
          leftIcon={<RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />}
        >
          Refresh
        </Button>
      </CardHeader>

      <CardContent className="p-5 sm:p-6">
        {isLoading ? (
          <div className="py-10 flex items-center justify-center">
            <Spinner size="md" label="Loading audit timeline..." />
          </div>
        ) : error ? (
          <ErrorAlert variant="error" title="Unable to load activity timeline">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <span>{error}</span>
              <Button variant="outline" size="sm" onClick={fetchHistory}>
                Retry
              </Button>
            </div>
          </ErrorAlert>
        ) : history.length === 0 ? (
          <EmptyState
            icon={<History className="w-7 h-7 text-slate-400" />}
            title="No activity recorded"
            description="No audit events were returned for this issue."
          />
        ) : (
          <ol className="relative space-y-5 before:absolute before:left-4 before:top-2 before:bottom-2 before:w-px before:bg-slate-200">
            {history.map((entry) => {
              const iconConfig = getEventIconConfig(entry.event_type);
              const actorName = entry.actor
                ? entry.actor.full_name || entry.actor.username
                : 'System / Former User';

              return (
                <li key={entry.id} className="relative pl-11">
                  <span
                    className={`absolute left-0 top-0.5 w-8 h-8 rounded-full border flex items-center justify-center ${iconConfig.bgClass}`}
                  >
                    {iconConfig.icon}
                  </span>

                  <div className="space-y-0.5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-1.5 flex-wrap text-xs">
                        <span className="font-semibold text-slate-900">{actorName}</span>
                        {entry.actor?.username && (
                          <span className="text-slate-400">@{entry.actor.username}</span>
                        )}
                        <span className="text-slate-400">·</span>
                        <Badge variant="default" className="text-[10px]">
                          {entry.event_display || entry.event_type}
                        </Badge>
                      </div>

                      <span
                        className="text-[11px] text-slate-400"
                        title={formatDate(entry.created_at)}
                      >
                        {formatRelativeTime(entry.created_at)} · {formatDate(entry.created_at)}
                      </span>
                    </div>

                    {renderEventDetails(entry)}
                  </div>
                </li>
              );
            })}
          </ol>
        )}
      </CardContent>
    </Card>
  );
};
