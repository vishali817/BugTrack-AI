/**
 * Authentication and User Profile API Service.
 */

import { apiClient } from './api';
import {
  User,
  LoginPayload,
  RegisterPayload,
  AuthResponse,
  RefreshResponse,
  UserProfileUpdatePayload,
} from '../types/auth';

export const authService = {
  /**
   * Authenticate user with email and password.
   */
  async login(payload: LoginPayload): Promise<AuthResponse> {
    const response = await apiClient.post<AuthResponse>('/auth/login/', payload);
    return response.data;
  },

  /**
   * Register a new user account.
   */
  async register(payload: RegisterPayload): Promise<AuthResponse> {
    const response = await apiClient.post<AuthResponse>('/auth/register/', payload);
    return response.data;
  },

  /**
   * Exchange the HTTP-only refresh cookie for a fresh access token.
   */
  async refreshToken(): Promise<RefreshResponse> {
    const response = await apiClient.post<RefreshResponse>('/auth/refresh/');
    return response.data;
  },

  /**
   * Blacklist refresh token and invalidate session.
   */
  async logout(): Promise<{ detail: string }> {
    const response = await apiClient.post<{ detail: string }>('/auth/logout/');
    return response.data;
  },

  /**
   * Retrieve profile of the currently authenticated user.
   */
  async getProfile(): Promise<User> {
    const response = await apiClient.get<User>('/auth/me/');
    return response.data;
  },

  /**
   * Update profile fields (first_name, last_name, avatar_url) for current user.
   */
  async updateProfile(payload: UserProfileUpdatePayload): Promise<User> {
    const response = await apiClient.patch<User>('/auth/me/', payload);
    return response.data;
  },
};
