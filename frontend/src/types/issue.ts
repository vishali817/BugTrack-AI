/**
 * Issue and Label types for BugTrack AI.
 */

import { UserSummary } from './auth';

export type IssueStatus = 'OPEN' | 'IN_PROGRESS' | 'RESOLVED' | 'CLOSED';
export type IssuePriority = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
export type IssueSeverity = 'MINOR' | 'MODERATE' | 'MAJOR' | 'CRITICAL';
export type IssueCategory =
  | 'UI_FRONTEND'
  | 'BACKEND_API'
  | 'DATABASE'
  | 'PERFORMANCE'
  | 'SECURITY'
  | 'OTHER';

export interface Label {
  id: string;
  name: string;
  color_hex: string;
}

export interface IssueListItem {
  id: string;
  issue_key: string;
  title: string;
  status: IssueStatus;
  priority: IssuePriority;
  severity: IssueSeverity;
  category: IssueCategory;
  reporter: UserSummary;
  assignee: UserSummary | null;
  created_at: string;
  updated_at: string;
}

export interface IssueDetail {
  id: string;
  issue_key: string;
  project_id: string;
  project_key: string;
  title: string;
  description: string;
  steps_to_reproduce: string;
  expected_behavior: string;
  actual_behavior: string;
  status: IssueStatus;
  priority: IssuePriority;
  severity: IssueSeverity;
  category: IssueCategory;
  reporter: UserSummary;
  assignee: UserSummary | null;
  labels: Label[];
  history_count: number;
  created_at: string;
  updated_at: string;
}

export interface IssueCreatePayload {
  title: string;
  description: string;
  steps_to_reproduce?: string;
  expected_behavior?: string;
  actual_behavior?: string;
  status?: IssueStatus;
  priority?: IssuePriority;
  severity?: IssueSeverity;
  category?: IssueCategory;
  assignee_id?: string | null;
}

export interface IssueUpdatePayload {
  title?: string;
  description?: string;
  steps_to_reproduce?: string;
  expected_behavior?: string;
  actual_behavior?: string;
  status?: IssueStatus;
  priority?: IssuePriority;
  severity?: IssueSeverity;
  category?: IssueCategory;
  assignee_id?: string | null;
}

export interface IssueFilters {
  status?: IssueStatus;
  priority?: IssuePriority;
  severity?: IssueSeverity;
  category?: IssueCategory;
  assignee_id?: string;
  reporter_id?: string;
  search?: string;
  ordering?:
    | 'created_at'
    | '-created_at'
    | 'updated_at'
    | '-updated_at'
    | 'priority'
    | '-priority'
    | 'status'
    | '-status'
    | 'title'
    | '-title'
    | 'issue_key'
    | '-issue_key';
  page?: number;
  page_size?: number;
}
