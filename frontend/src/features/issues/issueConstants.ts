import {
  IssueStatus,
  IssuePriority,
  IssueSeverity,
  IssueCategory,
  IssueFilters,
} from '../../types/issue';

export const ISSUE_STATUS_OPTIONS: { value: IssueStatus; label: string }[] = [
  { value: 'OPEN', label: 'Open' },
  { value: 'IN_PROGRESS', label: 'In Progress' },
  { value: 'RESOLVED', label: 'Resolved' },
  { value: 'CLOSED', label: 'Closed' },
];

export const ISSUE_PRIORITY_OPTIONS: { value: IssuePriority; label: string }[] = [
  { value: 'LOW', label: 'Low' },
  { value: 'MEDIUM', label: 'Medium' },
  { value: 'HIGH', label: 'High' },
  { value: 'CRITICAL', label: 'Critical' },
];

export const ISSUE_SEVERITY_OPTIONS: { value: IssueSeverity; label: string }[] = [
  { value: 'MINOR', label: 'Minor' },
  { value: 'MODERATE', label: 'Moderate' },
  { value: 'MAJOR', label: 'Major' },
  { value: 'CRITICAL', label: 'Critical' },
];

export const ISSUE_CATEGORY_OPTIONS: { value: IssueCategory; label: string }[] = [
  { value: 'UI_FRONTEND', label: 'UI / Frontend' },
  { value: 'BACKEND_API', label: 'Backend / API' },
  { value: 'DATABASE', label: 'Database' },
  { value: 'PERFORMANCE', label: 'Performance' },
  { value: 'SECURITY', label: 'Security' },
  { value: 'OTHER', label: 'Other' },
];

export type IssueOrdering = NonNullable<IssueFilters['ordering']>;

export const ISSUE_ORDERING_OPTIONS: { value: IssueOrdering; label: string }[] = [
  { value: '-created_at', label: 'Newest Created' },
  { value: 'created_at', label: 'Oldest Created' },
  { value: '-updated_at', label: 'Recently Updated' },
  { value: 'updated_at', label: 'Least Recently Updated' },
  { value: 'priority', label: 'Priority (A–Z)' },
  { value: '-priority', label: 'Priority (Z–A)' },
  { value: 'status', label: 'Status (A–Z)' },
  { value: '-status', label: 'Status (Z–A)' },
  { value: 'title', label: 'Title (A–Z)' },
  { value: '-title', label: 'Title (Z–A)' },
  { value: 'issue_key', label: 'Issue Key (Asc)' },
  { value: '-issue_key', label: 'Issue Key (Desc)' },
];

export function formatCategoryLabel(category: IssueCategory): string {
  const match = ISSUE_CATEGORY_OPTIONS.find((opt) => opt.value === category);
  return match ? match.label : category;
}

export function formatStatusLabel(status: IssueStatus): string {
  const match = ISSUE_STATUS_OPTIONS.find((opt) => opt.value === status);
  return match ? match.label : status;
}

/**
 * Mirrors backend IssueService.VALID_STATUS_TRANSITIONS.
 * Backend remains authoritative; this guides valid UI transition buttons.
 */
export const VALID_STATUS_TRANSITIONS: Record<IssueStatus, IssueStatus[]> = {
  OPEN: ['IN_PROGRESS', 'RESOLVED', 'CLOSED'],
  IN_PROGRESS: ['OPEN', 'RESOLVED', 'CLOSED'],
  RESOLVED: ['IN_PROGRESS', 'CLOSED', 'OPEN'],
  CLOSED: ['OPEN'],
};
