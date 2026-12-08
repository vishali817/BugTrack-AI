/**
 * Attachment types for BugTrack AI.
 */

import { UserSummary } from './auth';

export interface Attachment {
  id: string;
  issue_id: string;
  uploader: UserSummary | null;
  original_filename: string;
  file_type: string;
  file_size_bytes: number;
  created_at: string;
}

export type UploadProgressCallback = (progressPercent: number) => void;
