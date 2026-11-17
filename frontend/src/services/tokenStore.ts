/**
 * Dedicated in-memory token store for BugTrack AI.
 *
 * Keeps the JWT access token in module memory — never stored in localStorage,
 * sessionStorage, or document cookies. Completely decoupled from React Context
 * and component lifecycles to prevent circular imports and stale closures.
 */

type AuthFailureListener = () => void;

let accessToken: string | null = null;
const authFailureListeners: Set<AuthFailureListener> = new Set();
let isNotifyingAuthFailure = false;

/**
 * Returns the current active access token.
 */
export function getAccessToken(): string | null {
  return accessToken;
}

/**
 * Updates the in-memory access token.
 */
export function setAccessToken(token: string | null): void {
  accessToken = token;
  if (token) {
    isNotifyingAuthFailure = false;
  }
}

/**
 * Clears the in-memory access token.
 */
export function clearAccessToken(): void {
  accessToken = null;
}

/**
 * Subscribes a listener to authentication failure events (e.g. session refresh failure).
 * Returns an unsubscribe callback.
 */
export function onAuthFailure(listener: AuthFailureListener): () => void {
  authFailureListeners.add(listener);
  return () => {
    authFailureListeners.delete(listener);
  };
}

/**
 * Notifies all registered listeners that authentication has failed.
 * Safeguard: Dispatches only once per failed refresh cycle to avoid duplicate
 * notification cascades when multiple concurrent requests encounter 401s.
 */
export function notifyAuthFailure(): void {
  if (isNotifyingAuthFailure) {
    return;
  }
  isNotifyingAuthFailure = true;

  authFailureListeners.forEach((listener) => {
    try {
      listener();
    } catch (err) {
      console.error('[tokenStore] Error in auth failure listener:', err);
    }
  });

  // Reset the guard on next tick to allow future distinct failure events
  setTimeout(() => {
    isNotifyingAuthFailure = false;
  }, 500);
}
