import React, { useState, useEffect, useCallback, useRef } from 'react';
import {
  Paperclip,
  Upload,
  Download,
  Trash2,
  FileText,
  Image as ImageIcon,
  FileCode2,
  RefreshCw,
} from 'lucide-react';
import { attachmentService } from '../../services/attachmentService';
import { Attachment } from '../../types/attachment';
import { ProjectRole } from '../../types/project';
import { useAuth } from '../../hooks/useAuth';
import { canDeleteAttachment } from '../../utils/permissions';
import { extractApiErrorMessage, extractFieldErrors } from '../../utils/errors';
import { formatDate, formatRelativeTime, formatFileSize } from '../../utils/formatters';
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '../../components/common/Card';
import { Button } from '../../components/common/Button';
import { Badge } from '../../components/common/Badge';
import { Pagination } from '../../components/common/Pagination';
import { Spinner } from '../../components/common/Spinner';
import { EmptyState } from '../../components/common/EmptyState';
import { ErrorAlert } from '../../components/common/ErrorAlert';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';

export interface IssueAttachmentsSectionProps {
  projectId: string;
  issueId: string;
  currentUserRole: ProjectRole | null;
  onActivityChanged?: () => void | Promise<void>;
}

const ATTACHMENTS_PAGE_SIZE = 20;
const MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024; // 10 MB
const ALLOWED_EXTENSIONS = ['.png', '.jpg', '.jpeg', '.webp', '.pdf', '.txt', '.json', '.csv'];

function getFileExtension(filename: string): string {
  const dotIdx = filename.lastIndexOf('.');
  if (dotIdx === -1) return '';
  return filename.slice(dotIdx).toLowerCase();
}

function getFileIcon(mimeType: string) {
  if (mimeType.startsWith('image/')) {
    return <ImageIcon className="w-5 h-5 text-indigo-600" />;
  }
  if (mimeType === 'application/json' || mimeType === 'text/csv') {
    return <FileCode2 className="w-5 h-5 text-emerald-600" />;
  }
  return <FileText className="w-5 h-5 text-sky-600" />;
}

export const IssueAttachmentsSection: React.FC<IssueAttachmentsSectionProps> = ({
  projectId,
  issueId,
  currentUserRole,
  onActivityChanged,
}) => {
  const { user } = useAuth();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [attachments, setAttachments] = useState<Attachment[]>([]);
  const [totalCount, setTotalCount] = useState(0);
  const [page, setPage] = useState(1);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Upload state
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number>(0);
  const [uploadingFileName, setUploadingFileName] = useState<string>('');
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadSuccess, setUploadSuccess] = useState<string | null>(null);

  // Download & delete state
  const [downloadingId, setDownloadingId] = useState<string | null>(null);
  const [deletingAttachment, setDeletingAttachment] = useState<Attachment | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const fetchAttachments = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await attachmentService.listAttachments(
        projectId,
        issueId,
        page,
        ATTACHMENTS_PAGE_SIZE
      );
      setAttachments(data.results);
      setTotalCount(data.count);
    } catch (err: unknown) {
      setError(extractApiErrorMessage(err, 'Failed to load attachments.'));
    } finally {
      setIsLoading(false);
    }
  }, [projectId, issueId, page]);

  useEffect(() => {
    fetchAttachments();
  }, [fetchAttachments]);

  const validateSelectedFile = (file: File): string | null => {
    if (!file.name) {
      return 'Attachment must have a valid filename.';
    }
    if (file.size <= 0) {
      return 'Empty files (0 bytes) cannot be uploaded.';
    }
    if (file.size > MAX_FILE_SIZE_BYTES) {
      return `File "${file.name}" exceeds the 10 MB maximum size limit (${formatFileSize(
        file.size
      )}).`;
    }
    const ext = getFileExtension(file.name);
    if (!ALLOWED_EXTENSIONS.includes(ext)) {
      return `Unsupported file extension "${ext || 'none'}". Allowed formats: PNG, JPEG, WEBP, PDF, TXT, JSON, CSV.`;
    }
    return null;
  };

  const handleFileSelected = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    // Reset input value so the same file can be re-selected after an error
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
    if (!file) return;

    setUploadError(null);
    setUploadSuccess(null);
    setActionError(null);

    const validationError = validateSelectedFile(file);
    if (validationError) {
      setUploadError(validationError);
      return;
    }

    setIsUploading(true);
    setUploadProgress(0);
    setUploadingFileName(file.name);

    try {
      const created = await attachmentService.uploadAttachment(
        projectId,
        issueId,
        file,
        (percent) => setUploadProgress(percent)
      );
      setUploadSuccess(`Uploaded "${created.original_filename}" successfully.`);
      setPage(1);
      await fetchAttachments();
      if (onActivityChanged) await onActivityChanged();
    } catch (err: unknown) {
      const fieldErrors = extractFieldErrors(err);
      setUploadError(
        fieldErrors.file || extractApiErrorMessage(err, 'Failed to upload attachment.')
      );
    } finally {
      setIsUploading(false);
      setUploadProgress(0);
      setUploadingFileName('');
    }
  };

  const handleDownload = async (attachment: Attachment) => {
    setActionError(null);
    setDownloadingId(attachment.id);
    try {
      await attachmentService.downloadAttachment(
        projectId,
        issueId,
        attachment.id,
        attachment.original_filename
      );
    } catch (err: unknown) {
      setActionError(
        extractApiErrorMessage(err, `Failed to download "${attachment.original_filename}".`)
      );
    } finally {
      setDownloadingId(null);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deletingAttachment) return;
    setActionError(null);
    setUploadSuccess(null);
    setIsDeleting(true);

    try {
      await attachmentService.deleteAttachment(
        projectId,
        issueId,
        deletingAttachment.id
      );
      setDeletingAttachment(null);
      if (attachments.length === 1 && page > 1) {
        setPage((p) => p - 1);
      } else {
        await fetchAttachments();
      }
      if (onActivityChanged) await onActivityChanged();
    } catch (err: unknown) {
      setActionError(extractApiErrorMessage(err, 'Failed to delete attachment.'));
      setDeletingAttachment(null);
    } finally {
      setIsDeleting(false);
    }
  };

  return (
    <Card>
      <CardHeader className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-100">
        <div>
          <div className="flex items-center gap-2">
            <Paperclip className="w-4 h-4 text-indigo-600" />
            <CardTitle>Attachments</CardTitle>
            <Badge variant="default">{totalCount}</Badge>
          </div>
          <CardDescription className="mt-1">
            Allowed: PNG, JPEG, WEBP, PDF, TXT, JSON, CSV (max 10 MB). Authenticated downloads only.
          </CardDescription>
        </div>

        <div className="flex items-center gap-2">
          <Button
            variant="ghost"
            size="sm"
            onClick={fetchAttachments}
            disabled={isLoading || isUploading}
            leftIcon={<RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />}
          >
            Refresh
          </Button>

          <input
            ref={fileInputRef}
            type="file"
            accept={ALLOWED_EXTENSIONS.join(',')}
            onChange={handleFileSelected}
            className="hidden"
            aria-label="Upload attachment file"
          />

          <Button
            size="sm"
            onClick={() => fileInputRef.current?.click()}
            disabled={isUploading}
            isLoading={isUploading}
            leftIcon={<Upload className="w-3.5 h-3.5" />}
          >
            Upload File
          </Button>
        </div>
      </CardHeader>

      <CardContent className="p-5 sm:p-6 space-y-4">
        {/* Upload Progress Bar */}
        {isUploading && (
          <div className="p-3.5 rounded-xl bg-indigo-50/70 border border-indigo-200 space-y-2">
            <div className="flex items-center justify-between text-xs font-medium text-indigo-900">
              <span className="truncate pr-2">Uploading {uploadingFileName}...</span>
              <span>{uploadProgress}%</span>
            </div>
            <div className="w-full h-2 bg-indigo-100 rounded-full overflow-hidden">
              <div
                className="h-full bg-indigo-600 transition-all duration-150"
                style={{ width: `${uploadProgress}%` }}
              />
            </div>
          </div>
        )}

        {uploadSuccess && (
          <ErrorAlert variant="success" onDismiss={() => setUploadSuccess(null)}>
            {uploadSuccess}
          </ErrorAlert>
        )}

        {uploadError && (
          <ErrorAlert
            variant="error"
            title="File upload rejected"
            onDismiss={() => setUploadError(null)}
          >
            {uploadError}
          </ErrorAlert>
        )}

        {actionError && (
          <ErrorAlert
            variant="error"
            title="Attachment action failed"
            onDismiss={() => setActionError(null)}
          >
            {actionError}
          </ErrorAlert>
        )}

        {isLoading ? (
          <div className="py-10 flex items-center justify-center">
            <Spinner size="md" label="Loading attachments..." />
          </div>
        ) : error ? (
          <ErrorAlert variant="error" title="Unable to load attachments">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <span>{error}</span>
              <Button variant="outline" size="sm" onClick={fetchAttachments}>
                Retry
              </Button>
            </div>
          </ErrorAlert>
        ) : attachments.length === 0 ? (
          <EmptyState
            icon={<Paperclip className="w-7 h-7 text-slate-400" />}
            title="No attachments uploaded"
            description="Attach screenshots, logs, JSON payloads, or PDF documents (up to 10 MB)."
            action={
              <Button
                variant="outline"
                size="sm"
                onClick={() => fileInputRef.current?.click()}
                leftIcon={<Upload className="w-3.5 h-3.5" />}
              >
                Select File to Upload
              </Button>
            }
          />
        ) : (
          <div className="space-y-3">
            {attachments.map((att) => {
              const uploaderId = att.uploader?.id || '';
              const uploaderName =
                att.uploader?.full_name || att.uploader?.username || 'Deleted User';
              const allowDelete = canDeleteAttachment(
                currentUserRole,
                uploaderId,
                user?.id
              );
              const isDownloading = downloadingId === att.id;

              return (
                <div
                  key={att.id}
                  className="p-3.5 sm:p-4 rounded-xl border border-slate-200/80 bg-white flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:border-slate-300 transition-colors"
                >
                  <div className="flex items-start sm:items-center gap-3 min-w-0">
                    <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200/70 shrink-0">
                      {getFileIcon(att.file_type)}
                    </div>

                    <div className="min-w-0 space-y-0.5">
                      <div className="text-sm font-semibold text-slate-900 truncate">
                        {att.original_filename}
                      </div>
                      <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-slate-500">
                        <span className="font-medium text-slate-700">
                          {formatFileSize(att.file_size_bytes)}
                        </span>
                        <span>·</span>
                        <span className="font-mono text-[11px]">{att.file_type}</span>
                        <span>·</span>
                        <span>Uploaded by {uploaderName}</span>
                        <span>·</span>
                        <span title={formatDate(att.created_at)}>
                          {formatRelativeTime(att.created_at)}
                        </span>
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 shrink-0 self-end sm:self-center">
                    <Button
                      variant="outline"
                      size="sm"
                      isLoading={isDownloading}
                      onClick={() => handleDownload(att)}
                      leftIcon={<Download className="w-3.5 h-3.5" />}
                    >
                      Download
                    </Button>

                    {allowDelete && (
                      <Button
                        variant="ghost"
                        size="sm"
                        disabled={isDownloading || isDeleting}
                        onClick={() => {
                          setActionError(null);
                          setDeletingAttachment(att);
                        }}
                        leftIcon={<Trash2 className="w-3.5 h-3.5 text-red-500" />}
                        className="text-red-600 hover:text-red-700 hover:bg-red-50"
                        aria-label={`Delete ${att.original_filename}`}
                      >
                        Delete
                      </Button>
                    )}
                  </div>
                </div>
              );
            })}

            <Pagination
              currentPage={page}
              totalCount={totalCount}
              pageSize={ATTACHMENTS_PAGE_SIZE}
              onPageChange={setPage}
              className="border border-slate-200/80 rounded-xl"
            />
          </div>
        )}
      </CardContent>

      <ConfirmDialog
        isOpen={Boolean(deletingAttachment)}
        onClose={() => {
          if (!isDeleting) setDeletingAttachment(null);
        }}
        onConfirm={handleConfirmDelete}
        title="Delete Attachment"
        message={
          deletingAttachment
            ? `Are you sure you want to permanently delete "${deletingAttachment.original_filename}"? The file will be removed from storage and logged in the audit timeline.`
            : ''
        }
        confirmText="Delete File"
        isDestructive
        isLoading={isDeleting}
      />
    </Card>
  );
};
