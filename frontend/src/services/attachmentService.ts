/**
 * Attachment Management API Service.
 *
 * Implements:
 * - Direct multipart FormData upload allowing browser boundary generation.
 * - Authenticated Bearer blob stream download with delayed object URL revocation.
 * - Attachment deletion with transaction-safe backend cascade.
 */

import { apiClient } from './api';
import { PaginatedResponse } from '../types/api';
import { Attachment, UploadProgressCallback } from '../types/attachment';

export const attachmentService = {
  /**
   * List paginated attachment metadata records for an issue.
   */
  async listAttachments(
    projectId: string,
    issueId: string,
    page?: number,
    pageSize?: number
  ): Promise<PaginatedResponse<Attachment>> {
    const params: Record<string, number> = {};
    if (page) params.page = page;
    if (pageSize) params.page_size = pageSize;

    const response = await apiClient.get<PaginatedResponse<Attachment>>(
      `/projects/${projectId}/issues/${issueId}/attachments/`,
      { params }
    );
    return response.data;
  },

  /**
   * Upload an attachment file using multipart/form-data.
   * Note: The Content-Type header is intentionally omitted to allow Axios and the browser
   * to automatically generate the multipart boundary string.
   */
  async uploadAttachment(
    projectId: string,
    issueId: string,
    file: File,
    onProgress?: UploadProgressCallback
  ): Promise<Attachment> {
    const formData = new FormData();
    formData.append('file', file);

    const response = await apiClient.post<Attachment>(
      `/projects/${projectId}/issues/${issueId}/attachments/`,
      formData,
      {
        onUploadProgress: (progressEvent) => {
          if (onProgress && progressEvent.total) {
            const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total);
            onProgress(percent);
          }
        },
      }
    );
    return response.data;
  },

  /**
   * Securely download an attachment as an authenticated binary blob stream.
   * Generates a temporary object URL and uses a 2000ms delayed revocation to ensure
   * the browser has sufficient opportunity to begin the download stream.
   */
  async downloadAttachment(
    projectId: string,
    issueId: string,
    attachmentId: string,
    originalFilename: string
  ): Promise<void> {
    const response = await apiClient.get<Blob>(
      `/projects/${projectId}/issues/${issueId}/attachments/${attachmentId}/download/`,
      {
        responseType: 'blob',
      }
    );

    const rawContentType = response.headers['content-type'];
    const contentType = typeof rawContentType === 'string' ? rawContentType : 'application/octet-stream';
    const blob = new Blob([response.data], { type: contentType });
    const downloadUrl = window.URL.createObjectURL(blob);

    const anchor = document.createElement('a');
    anchor.href = downloadUrl;
    anchor.setAttribute('download', originalFilename);
    anchor.style.display = 'none';
    document.body.appendChild(anchor);
    anchor.click();
    document.body.removeChild(anchor);

    // Delayed revocation ensures browser starts the download stream reliably before cleanup
    setTimeout(() => {
      window.URL.revokeObjectURL(downloadUrl);
    }, 2000);
  },

  /**
   * Delete an attachment (Uploader or Project ADMIN).
   */
  async deleteAttachment(
    projectId: string,
    issueId: string,
    attachmentId: string
  ): Promise<void> {
    await apiClient.delete(
      `/projects/${projectId}/issues/${issueId}/attachments/${attachmentId}/`
    );
  },
};
