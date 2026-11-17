/**
 * Comment Management API Service (Plain-text only).
 */

import { apiClient } from './api';
import { PaginatedResponse } from '../types/api';
import { Comment, CommentCreatePayload, CommentUpdatePayload } from '../types/comment';

export const commentService = {
  /**
   * List paginated comments on an issue ordered chronologically.
   */
  async listComments(
    projectId: string,
    issueId: string,
    page?: number,
    pageSize?: number
  ): Promise<PaginatedResponse<Comment>> {
    const params: Record<string, number> = {};
    if (page) params.page = page;
    if (pageSize) params.page_size = pageSize;

    const response = await apiClient.get<PaginatedResponse<Comment>>(
      `/projects/${projectId}/issues/${issueId}/comments/`,
      { params }
    );
    return response.data;
  },

  /**
   * Post a new plain-text comment (1-5000 characters).
   */
  async createComment(
    projectId: string,
    issueId: string,
    payload: CommentCreatePayload
  ): Promise<Comment> {
    const response = await apiClient.post<Comment>(
      `/projects/${projectId}/issues/${issueId}/comments/`,
      payload
    );
    return response.data;
  },

  /**
   * Edit an existing comment (Author only).
   */
  async updateComment(
    projectId: string,
    issueId: string,
    commentId: string,
    payload: CommentUpdatePayload
  ): Promise<Comment> {
    const response = await apiClient.patch<Comment>(
      `/projects/${projectId}/issues/${issueId}/comments/${commentId}/`,
      payload
    );
    return response.data;
  },

  /**
   * Delete a comment (Author or Project ADMIN).
   */
  async deleteComment(
    projectId: string,
    issueId: string,
    commentId: string
  ): Promise<void> {
    await apiClient.delete(
      `/projects/${projectId}/issues/${issueId}/comments/${commentId}/`
    );
  },
};
