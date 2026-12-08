/**
 * Central Axios API Client for BugTrack AI.
 *
 * Implements:
 * - BaseURL configuration and credential sharing (HTTP-only refresh cookie).
 * - Automatic Bearer token attachment from in-memory tokenStore.
 * - CSRF token injection for state-modifying requests.
 * - Concurrency-safe single-promise 401 refresh queue.
 * - Strict exclusion of /auth/login/ and /auth/refresh/ from retry loops.
 * - Decoupled auth failure notification without direct window redirection.
 */

import axios, { AxiosError, InternalAxiosRequestConfig } from 'axios';
import {
  getAccessToken,
  setAccessToken,
  clearAccessToken,
  notifyAuthFailure,
} from './tokenStore';
import { getCsrfToken } from '../utils/csrf';

// Extend AxiosRequestConfig to track retry state
declare module 'axios' {
  export interface AxiosRequestConfig {
    _retry?: boolean;
  }
}

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || '/api/v1';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Single in-flight refresh promise shared across all concurrent 401s
let refreshPromise: Promise<string> | null = null;

// ---------------------------------------------------------------------------
// Request Interceptor
// ---------------------------------------------------------------------------
apiClient.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    // 1. Inject in-memory access token if available
    const token = getAccessToken();
    if (token && !config.headers.Authorization) {
      config.headers.Authorization = `Bearer ${token}`;
    }

    // Ensure multipart FormData uploads let the browser generate the boundary
    if (config.data instanceof FormData && config.headers) {
      delete config.headers['Content-Type'];
    }

    // 2. Attach Django CSRF token for state-modifying requests
    const method = config.method?.toUpperCase();
    if (method && ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
      const csrfToken = getCsrfToken();
      if (csrfToken && !config.headers['X-CSRFToken']) {
        config.headers['X-CSRFToken'] = csrfToken;
      }
    }

    return config;
  },
  (error: unknown) => Promise.reject(error)
);

// ---------------------------------------------------------------------------
// Response Interceptor
// ---------------------------------------------------------------------------
apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config;
    if (!originalRequest) {
      return Promise.reject(error);
    }

    const status = error.response?.status;
    const requestUrl = originalRequest.url || '';

    // Only process 401 Unauthorized errors
    if (status !== 401) {
      return Promise.reject(error);
    }

    // 1. /auth/login/ failure: bypass refresh, reject directly.
    // Do not clear existing access token and do not notify auth failure.
    if (requestUrl.includes('/auth/login/')) {
      return Promise.reject(error);
    }

    // 2. /auth/refresh/ failure: session expired/invalid.
    // Clear access token, notify AuthContext via tokenStore, and reject.
    if (requestUrl.includes('/auth/refresh/')) {
      clearAccessToken();
      notifyAuthFailure();
      return Promise.reject(error);
    }

    // 3. Prevent infinite refresh loops: if already retried, abort.
    if (originalRequest._retry) {
      return Promise.reject(error);
    }

    // 4. Exclude public or unauthenticated requests with no active token
    // (e.g. registration, csrf check) from triggering refresh attempts
    const activeToken = getAccessToken();
    if (!activeToken && (requestUrl.includes('/auth/register/') || requestUrl.includes('/auth/csrf/'))) {
      return Promise.reject(error);
    }

    originalRequest._retry = true;

    // 5. Concurrency control: coalesce multiple concurrent 401s into ONE refresh call
    if (!refreshPromise) {
      refreshPromise = (async () => {
        try {
          const csrfToken = getCsrfToken();
          const refreshHeaders: Record<string, string> = {};
          if (csrfToken) {
            refreshHeaders['X-CSRFToken'] = csrfToken;
          }

          // Use isolated axios call with credentials to avoid interceptor recursion
          const response = await axios.post<{ access_token: string }>(
            `${API_BASE_URL}/auth/refresh/`,
            {},
            { withCredentials: true, headers: refreshHeaders }
          );

          const newToken = response.data.access_token;
          setAccessToken(newToken);
          return newToken;
        } catch (refreshErr) {
          clearAccessToken();
          notifyAuthFailure();
          throw refreshErr;
        } finally {
          refreshPromise = null;
        }
      })();
    }

    try {
      const freshToken = await refreshPromise;
      originalRequest.headers.Authorization = `Bearer ${freshToken}`;
      return apiClient(originalRequest);
    } catch (replayError) {
      return Promise.reject(replayError);
    }
  }
);

/**
 * Bootstraps the Django CSRF cookie from the backend.
 * Must be invoked on initial application load.
 */
export async function bootstrapCsrf(): Promise<void> {
  try {
    await apiClient.get('/auth/csrf/');
  } catch (err) {
    console.warn('[apiClient] Failed to bootstrap CSRF cookie:', err);
  }
}
