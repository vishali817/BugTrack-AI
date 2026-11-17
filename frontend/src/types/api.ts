/**
 * API response and error contract types for BugTrack AI.
 */

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface ApiDetailError {
  detail: string;
}

export type ApiFieldErrorMap = Record<string, string[] | string>;

export interface ApiStandardErrorPayload {
  code?: string;
  message?: string;
  details?: ApiFieldErrorMap | string[] | string;
}

export interface ApiErrorResponse {
  error?: ApiStandardErrorPayload;
  detail?: string;
  [key: string]: unknown;
}
