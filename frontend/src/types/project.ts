/**
 * Project and Membership types for BugTrack AI.
 */

import { UserSummary } from './auth';

export type ProjectRole = 'ADMIN' | 'DEVELOPER' | 'REPORTER';

export interface Project {
  id: string;
  key: string;
  name: string;
  description: string;
  created_by: string | null;
  created_by_username: string | null;
  member_count: number;
  created_at: string;
  updated_at: string;
}

export interface ProjectListItem {
  id: string;
  key: string;
  name: string;
  description: string;
  member_count: number;
  your_role: ProjectRole | null;
  created_at: string;
}

export interface CreateProjectPayload {
  name: string;
  key: string;
  description?: string;
}

export interface UpdateProjectPayload {
  name?: string;
  description?: string;
}

export interface ProjectMembership {
  id: string;
  user: UserSummary;
  role: ProjectRole;
  joined_at: string;
}

export interface AddMemberPayload {
  email: string;
  role: ProjectRole;
}

export interface UpdateMemberRolePayload {
  role: ProjectRole;
}
