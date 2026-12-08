/**
 * Global Authentication Context for BugTrack AI.
 *
 * Implements:
 * - In-memory access token management via tokenStore (zero localStorage storage).
 * - Silent session restoration on initial application boot via HTTP-only cookie.
 * - Reactive listener for tokenStore auth failure events.
 * - Login, registration, profile update, and logout workflows.
 * - Automatic CSRF cookie bootstrapping on mount.
 */

import React, { createContext, useState, useEffect, useCallback, useRef, ReactNode } from 'react';
import { User, LoginPayload, RegisterPayload, UserProfileUpdatePayload } from '../types/auth';
import { authService } from '../services/authService';
import { bootstrapCsrf } from '../services/api';
import {
  setAccessToken,
  clearAccessToken,
  onAuthFailure,
} from '../services/tokenStore';
import { extractApiErrorMessage } from '../utils/errors';

export interface AuthContextType {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  error: string | null;
  login: (credentials: LoginPayload) => Promise<void>;
  register: (payload: RegisterPayload) => Promise<void>;
  logout: () => Promise<void>;
  refreshProfile: () => Promise<void>;
  updateProfile: (payload: UserProfileUpdatePayload) => Promise<void>;
  clearError: () => void;
}

export const AuthContext = createContext<AuthContextType | undefined>(undefined);

interface AuthProviderProps {
  children: ReactNode;
}

export const AuthProvider: React.FC<AuthProviderProps> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [isAuthenticated, setIsAuthenticated] = useState<boolean>(false);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const hasBootstrappedRef = useRef(false);

  const clearError = useCallback(() => {
    setError(null);
  }, []);

  /**
   * Refetches the authenticated user's profile.
   */
  const refreshProfile = useCallback(async () => {
    try {
      const profile = await authService.getProfile();
      setUser(profile);
      setIsAuthenticated(true);
    } catch (err) {
      console.warn('[AuthContext] Failed to refresh profile:', err);
      // If profile fetch fails with 401, tokenStore interceptor will handle auth failure
    }
  }, []);

  /**
   * Synchronizes authentication state with tokenStore events.
   * Clears state when session refresh fails.
   */
  const handleAuthFailure = useCallback(() => {
    clearAccessToken();
    setUser(null);
    setIsAuthenticated(false);
  }, []);

  /**
   * Initial application boot:
   * 1. Bootstrap CSRF cookie.
   * 2. Attempt silent session restoration using the HTTP-only refresh cookie.
   */
  useEffect(() => {
    const unsubscribe = onAuthFailure(handleAuthFailure);

    // Guard against React StrictMode double-invoking boot refresh,
    // which would collide with backend refresh token rotation + blacklisting.
    if (hasBootstrappedRef.current) {
      return () => {
        unsubscribe();
      };
    }
    hasBootstrappedRef.current = true;

    const initializeAuth = async () => {
      try {
        // Bootstrap CSRF protection
        await bootstrapCsrf();

        // Attempt silent refresh via HTTP-only cookie
        const refreshResponse = await authService.refreshToken();
        setAccessToken(refreshResponse.access_token);

        // Retrieve current user profile
        const profile = await authService.getProfile();
        setUser(profile);
        setIsAuthenticated(true);
      } catch {
        // No active or valid session exists — expected for unauthenticated visitors
        clearAccessToken();
        setUser(null);
        setIsAuthenticated(false);
      } finally {
        setIsLoading(false);
      }
    };

    initializeAuth();

    return () => {
      unsubscribe();
    };
  }, [handleAuthFailure]);

  /**
   * User login flow.
   */
  const login = useCallback(async (credentials: LoginPayload) => {
    setError(null);
    try {
      const response = await authService.login(credentials);
      setAccessToken(response.access_token);
      setUser(response.user);
      setIsAuthenticated(true);
    } catch (err) {
      const message = extractApiErrorMessage(err, 'Invalid email or password.');
      setError(message);
      throw err;
    }
  }, []);

  /**
   * User registration flow.
   */
  const register = useCallback(async (payload: RegisterPayload) => {
    setError(null);
    try {
      const response = await authService.register(payload);
      setAccessToken(response.access_token);
      setUser(response.user);
      setIsAuthenticated(true);
    } catch (err) {
      const message = extractApiErrorMessage(err, 'Registration failed. Please check your information.');
      setError(message);
      throw err;
    }
  }, []);

  /**
   * User logout flow.
   */
  const logout = useCallback(async () => {
    try {
      await authService.logout();
    } catch (err) {
      console.warn('[AuthContext] Error during server logout:', err);
    } finally {
      clearAccessToken();
      setUser(null);
      setIsAuthenticated(false);
      setError(null);
    }
  }, []);

  /**
   * User profile update flow.
   */
  const updateProfile = useCallback(async (payload: UserProfileUpdatePayload) => {
    setError(null);
    try {
      const updated = await authService.updateProfile(payload);
      setUser(updated);
    } catch (err) {
      const message = extractApiErrorMessage(err, 'Failed to update profile.');
      setError(message);
      throw err;
    }
  }, []);

  const value: AuthContextType = {
    user,
    isAuthenticated,
    isLoading,
    error,
    login,
    register,
    logout,
    refreshProfile,
    updateProfile,
    clearError,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};
