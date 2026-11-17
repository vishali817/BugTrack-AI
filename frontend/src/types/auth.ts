/**
 * User and Authentication types for BugTrack AI.
 */

export interface User {
  id: string;
  email: string;
  username: string;
  first_name: string;
  last_name: string;
  full_name: string;
  avatar_url: string | null;
  is_active: boolean;
  date_joined: string;
  projects_count: number;
}

export interface UserSummary {
  id: string;
  email: string;
  username: string;
  full_name: string;
  avatar_url: string | null;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface RegisterPayload {
  email: string;
  username: string;
  password: string;
  password_confirm: string;
  first_name?: string;
  last_name?: string;
}

export interface AuthTokens {
  access_token: string;
}

export interface AuthResponse {
  user: User;
  access_token: string;
}

export interface RefreshResponse {
  access_token: string;
}

export interface UserProfileUpdatePayload {
  first_name?: string;
  last_name?: string;
  avatar_url?: string | null;
}
