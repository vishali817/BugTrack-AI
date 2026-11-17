/**
 * Project Membership API Service.
 */

import { apiClient } from './api';
import {
  ProjectMembership,
  AddMemberPayload,
  UpdateMemberRolePayload,
} from '../types/project';

export const memberService = {
  /**
   * List all members belonging to a project.
   */
  async listMembers(projectId: string): Promise<ProjectMembership[]> {
    const response = await apiClient.get<ProjectMembership[]>(`/projects/${projectId}/members/`);
    return response.data;
  },

  /**
   * Add an existing registered user to the project by email (ADMIN only).
   */
  async addExistingMember(projectId: string, payload: AddMemberPayload): Promise<ProjectMembership> {
    const response = await apiClient.post<ProjectMembership>(
      `/projects/${projectId}/members/`,
      payload
    );
    return response.data;
  },

  /**
   * Update a member's role (ADMIN only).
   * Guarded on the backend against demoting the last remaining ADMIN.
   */
  async updateMemberRole(
    projectId: string,
    userId: string,
    payload: UpdateMemberRolePayload
  ): Promise<ProjectMembership> {
    const response = await apiClient.patch<ProjectMembership>(
      `/projects/${projectId}/members/${userId}/`,
      payload
    );
    return response.data;
  },

  /**
   * Remove a member from the project (ADMIN only).
   * Guarded on the backend against removing the last remaining ADMIN.
   */
  async removeMember(projectId: string, userId: string): Promise<void> {
    await apiClient.delete(`/projects/${projectId}/members/${userId}/`);
  },
};
