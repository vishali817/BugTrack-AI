/**
 * Comment types for BugTrack AI.
 */

import { UserSummary } from './auth';

export interface Comment {
  id: string;
  issue_id: string;
  author: UserSummary;
  content: string;
  created_at: string;
  updated_at: string;
}

export interface CommentCreatePayload {
  content: string;
}

export interface CommentUpdatePayload {
  content: string;
}
