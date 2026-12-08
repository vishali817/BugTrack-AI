/**
 * Issue History and Audit types for BugTrack AI.
 */

import { UserSummary } from './auth';

export type HistoryEventType =
  | 'ISSUE_CREATED'
  | 'STATUS_CHANGED'
  | 'PRIORITY_CHANGED'
  | 'SEVERITY_CHANGED'
  | 'ASSIGNEE_CHANGED'
  | 'FIELD_UPDATED'
  | 'COMMENT_ADDED'
  | 'COMMENT_MODIFIED'
  | 'COMMENT_DELETED'
  | 'ATTACHMENT_ADDED'
  | 'ATTACHMENT_DELETED';

export interface IssueHistory {
  id: string;
  issue_id: string;
  actor: UserSummary | null;
  event_type: HistoryEventType;
  event_display: string;
  field_name: string | null;
  old_value: string | null;
  new_value: string | null;
  created_at: string;
}
