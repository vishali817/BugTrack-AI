import axios from 'axios';
import { ApiErrorResponse, ApiFieldErrorMap } from '../types/api';

/**
 * Extracts a concise, human-readable summary string from any API error.
 * Suitable for toast notifications and alert banners.
 */
export function extractApiErrorMessage(error: unknown, fallbackMessage = 'An unexpected error occurred.'): string {
  if (!axios.isAxiosError(error) || !error.response) {
    if (error instanceof Error) {
      return error.message;
    }
    return fallbackMessage;
  }

  const data = error.response.data as ApiErrorResponse | undefined;
  if (!data) {
    if (error.response.status === 404) return 'The requested resource was not found.';
    if (error.response.status === 403) return 'You do not have permission to perform this action.';
    if (error.response.status === 401) return 'Authentication required. Please sign in.';
    if (error.response.status >= 500) return 'Server error. Please try again later.';
    return error.message || fallbackMessage;
  }

  // 1. Structured envelope: { error: { code, message, details } }
  if (data.error) {
    const { message, details } = data.error;

    if (details) {
      if (typeof details === 'string') {
        return details;
      }
      if (Array.isArray(details) && details.length > 0) {
        return String(details[0]);
      }
      if (typeof details === 'object' && !Array.isArray(details)) {
        const detailRecord = details as Record<string, unknown>;
        if (typeof detailRecord.detail === 'string') {
          return detailRecord.detail;
        }
        const fieldMap = details as ApiFieldErrorMap;
        const firstKey = Object.keys(fieldMap)[0];
        if (firstKey) {
          const val = fieldMap[firstKey];
          if (Array.isArray(val) && val.length > 0) {
            return `${firstKey}: ${val[0]}`;
          }
          if (typeof val === 'string') {
            return `${firstKey}: ${val}`;
          }
        }
      }
    }

    if (message && message !== 'Request validation or processing failed.') {
      return message;
    }
  }

  // 2. Direct detail string: { detail: "..." }
  if (typeof data.detail === 'string' && data.detail.trim().length > 0) {
    return data.detail;
  }

  // 3. Fallback to HTTP status or message
  if (error.response.status === 403) return 'You do not have permission to perform this action.';
  if (error.response.status === 404) return 'The requested resource was not found.';
  return error.message || fallbackMessage;
}

/**
 * Extracts field-specific validation errors as a key-value dictionary.
 * Useful for mapping server validation errors directly onto form inputs.
 */
export function extractFieldErrors(error: unknown): Record<string, string> {
  const result: Record<string, string> = {};
  if (!axios.isAxiosError(error) || !error.response) {
    return result;
  }

  const data = error.response.data as ApiErrorResponse | undefined;
  if (!data) {
    return result;
  }

  let fieldMap: ApiFieldErrorMap | undefined;

  if (data.error && data.error.details && typeof data.error.details === 'object' && !Array.isArray(data.error.details)) {
    fieldMap = data.error.details;
  } else if (!data.error && typeof data === 'object') {
    // Direct field map without envelope
    fieldMap = data as unknown as ApiFieldErrorMap;
  }

  if (fieldMap) {
    for (const [key, value] of Object.entries(fieldMap)) {
      if (key === 'detail') continue;
      if (Array.isArray(value) && value.length > 0) {
        result[key] = String(value[0]);
      } else if (typeof value === 'string') {
        result[key] = value;
      }
    }
  }

  return result;
}
