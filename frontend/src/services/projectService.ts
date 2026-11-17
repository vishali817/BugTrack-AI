/**
 * Project Management API Service.
 */

import { apiClient } from './api';
import {
  Project,
  ProjectListItem,
  CreateProjectPayload,
  UpdateProjectPayload,
} from '../types/project';

export const projectService = {
  /**
   * List all projects the requesting user belongs to.
   */
  async listProjects(): Promise<ProjectListItem[]> {
    const response = await apiClient.get<ProjectListItem[]>('/projects/');
    return response.data;
  },

  /**
   * Create a new project. Creator is auto-assigned ADMIN role.
   */
  async createProject(payload: CreateProjectPayload): Promise<Project> {
    const response = await apiClient.post<Project>('/projects/', payload);
    return response.data;
  },

  /**
   * Retrieve full details of a project by ID.
   */
  async getProject(projectId: string): Promise<Project> {
    const response = await apiClient.get<Project>(`/projects/${projectId}/`);
    return response.data;
  },

  /**
   * Update project name or description (ADMIN only).
   */
  async updateProject(projectId: string, payload: UpdateProjectPayload): Promise<Project> {
    const response = await apiClient.patch<Project>(`/projects/${projectId}/`, payload);
    return response.data;
  },

  /**
   * Delete a project and cascade all its issues and attachments (ADMIN only).
   */
  async deleteProject(projectId: string): Promise<void> {
    await apiClient.delete(`/projects/${projectId}/`);
  },
};
