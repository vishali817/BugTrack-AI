/**
 * Issue and Audit History API Service.
 */

import { apiClient } from './api';
import { PaginatedResponse } from '../types/api';
import {
  IssueListItem,
  IssueDetail,
  IssueCreatePayload,
  IssueUpdatePayload,
  IssueFilters,
} from '../types/issue';
import { IssueHistory } from '../types/history';

export const issueService = {
  /**
   * List issues in a project with optional filters, search, ordering, and pagination.
   */
  async listIssues(
    projectId: string,
    filters?: IssueFilters
  ): Promise<PaginatedResponse<IssueListItem>> {
    const params: Record<string, string | number> = {};

    if (filters) {
      if (filters.status) params.status = filters.status;
      if (filters.priority) params.priority = filters.priority;
      if (filters.severity) params.severity = filters.severity;
      if (filters.category) params.category = filters.category;
      if (filters.assignee_id) params.assignee_id = filters.assignee_id;
      if (filters.reporter_id) params.reporter_id = filters.reporter_id;
      if (filters.search && filters.search.trim()) params.search = filters.search.trim();
      if (filters.ordering) params.ordering = filters.ordering;
      if (filters.page) params.page = filters.page;
      if (filters.page_size) params.page_size = filters.page_size;
    }

    const response = await apiClient.get<PaginatedResponse<IssueListItem>>(
      `/projects/${projectId}/issues/`,
      { params }
    );
    return response.data;
  },

  /**
   * Efficiently queries total matching issue count for dashboard metrics without downloading issue rows.
   */
  async getIssueCount(
    projectId: string,
    filters?: Pick<IssueFilters, 'status' | 'priority'>
  ): Promise<number> {
    const params: Record<string, string | number> = { page_size: 1 };
    if (filters?.status) params.status = filters.status;
    if (filters?.priority) params.priority = filters.priority;

    const response = await apiClient.get<PaginatedResponse<IssueListItem>>(
      `/projects/${projectId}/issues/`,
      { params }
    );
    return response.data.count;
  },

  /**
   * Retrieve full details of an issue by ID.
   */
  async getIssue(projectId: string, issueId: string): Promise<IssueDetail> {
    const response = await apiClient.get<IssueDetail>(
      `/projects/${projectId}/issues/${issueId}/`
    );
    return response.data;
  },

  /**
   * Create a new issue in a project.
   */
  async createIssue(projectId: string, payload: IssueCreatePayload): Promise<IssueDetail> {
    const response = await apiClient.post<IssueDetail>(
      `/projects/${projectId}/issues/`,
      payload
    );
    return response.data;
  },

  /**
   * Partially update an existing issue. Permissions enforced by backend CanModifyIssue.
   */
  async updateIssue(
    projectId: string,
    issueId: string,
    payload: IssueUpdatePayload
  ): Promise<IssueDetail> {
    const response = await apiClient.patch<IssueDetail>(
      `/projects/${projectId}/issues/${issueId}/`,
      payload
    );
    return response.data;
  },

  /**
   * Retrieve chronological audit history records for an issue.
   */
  async getIssueHistory(projectId: string, issueId: string): Promise<IssueHistory[]> {
    const response = await apiClient.get<IssueHistory[]>(
      `/projects/${projectId}/issues/${issueId}/history/`
    );
    return response.data;
  },
};
