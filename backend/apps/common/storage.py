"""
Attachment Storage Abstraction for BugTrack AI.

Supports:
- LocalFileSystemStorageService (development & isolated tests)
- SupabaseS3StorageService (Supabase Storage S3-compatible private bucket)
"""

from abc import ABC, abstractmethod
import logging
import os
import posixpath
import uuid
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.core.files.uploadedfile import UploadedFile

logger = logging.getLogger(__name__)

ALLOWED_MIME_TYPES = {
    'image/png': ('.png',),
    'image/jpeg': ('.jpg', '.jpeg'),
    'image/webp': ('.webp',),
    'application/pdf': ('.pdf',),
    'text/plain': ('.txt',),
    'application/json': ('.json',),
    'text/csv': ('.csv',),
}

MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB

# Signatures for known dangerous executable binaries and scripts
DANGEROUS_EXECUTABLE_SIGNATURES = (
    b'MZ',                                                            # Windows DOS / PE (.exe, .dll, .sys)
    b'\x7fELF',                                                       # Linux / Unix ELF executable
    b'\xca\xfe\xba\xbe', b'\xfe\xed\xfa\xce', b'\xfe\xed\xfa\xcf',   # Mach-O binaries (macOS / iOS)
    b'\xcf\xfa\xed\xfe',
    b'#!',                                                            # Shell / interpreter script
)


class AttachmentStorageService(ABC):
    """Abstract interface for storing, streaming, and deleting issue attachments."""

    def validate_file(self, file: UploadedFile):
        """
        Comprehensive file validation shared across all storage backends:
          1. File existence and non-empty filename.
          2. Size limit enforcement (max 10 MB, non-zero).
          3. MIME type whitelist check.
          4. Extension matching the claimed MIME type.
          5. Strict rejection of executable headers (even if renamed to an allowed extension).
          6. Deep content inspection (magic bytes) matching genuine format.
        """
        if not file.name:
            raise ValidationError("Attachment must have a valid filename.")

        if file.size <= 0:
            raise ValidationError("Empty files (0 bytes) cannot be attached.")

        if file.size > MAX_FILE_SIZE_BYTES:
            raise ValidationError(
                f"File size exceeds maximum allowed limit of {MAX_FILE_SIZE_BYTES // (1024 * 1024)}MB."
            )

        ext = os.path.splitext(file.name)[1].lower()
        content_type = getattr(file, 'content_type', '')

        # 1. Content-Type whitelist check
        if content_type not in ALLOWED_MIME_TYPES:
            raise ValidationError(
                f"Unsupported file type: {content_type}. Allowed types: {list(ALLOWED_MIME_TYPES.keys())}"
            )

        # 2. File extension validation against allowed extensions for this MIME type
        allowed_exts = ALLOWED_MIME_TYPES[content_type]
        if ext not in allowed_exts:
            raise ValidationError(
                f"File extension '{ext}' does not match content type '{content_type}'. "
                f"Allowed extension(s): {list(allowed_exts)}"
            )

        # 3. Read header bytes for actual content signature inspection
        try:
            head = file.read(512)
        finally:
            file.seek(0)

        # 4. Strict executable check: Disallow any executable format regardless of filename or MIME
        if any(head.startswith(sig) for sig in DANGEROUS_EXECUTABLE_SIGNATURES):
            raise ValidationError(
                "Executable binaries and executable scripts are strictly forbidden."
            )

        # 5. Magic signature verification for media and documents
        if content_type == 'image/png':
            if not head.startswith(b'\x89PNG\r\n\x1a\n'):
                raise ValidationError("File content is not a valid PNG image.")
        elif content_type == 'image/jpeg':
            if not head.startswith(b'\xff\xd8\xff'):
                raise ValidationError("File content is not a valid JPEG image.")
        elif content_type == 'image/webp':
            if not (len(head) >= 12 and head[:4] == b'RIFF' and head[8:12] == b'WEBP'):
                raise ValidationError("File content is not a valid WEBP image.")
        elif content_type == 'application/pdf':
            if not head.startswith(b'%PDF-'):
                raise ValidationError("File content is not a valid PDF document.")
        elif content_type in ('text/plain', 'text/csv', 'application/json'):
            # Text files must not contain binary null bytes
            if b'\x00' in head:
                raise ValidationError("Binary content is not allowed in text/csv/json files.")
            try:
                head.decode('utf-8')
            except UnicodeDecodeError:
                try:
                    head.decode('latin-1')
                except Exception:
                    raise ValidationError("File content is not valid text encoding.")

    @abstractmethod
    def save(self, file: UploadedFile, subfolder: str = "") -> str:
        """Persist file securely, returning the relative storage path/key."""
        pass

    @abstractmethod
    def open_file(self, relative_path: str):
        """Return a binary file-like stream for authorized download."""
        pass

    @abstractmethod
    def delete(self, relative_path: str) -> bool:
        """Remove the file from storage."""
        pass


class LocalFileSystemStorageService(AttachmentStorageService):
    """Protected local filesystem storage implementation."""

    def __init__(self, base_root: str = None):
        self.base_root = base_root or str(settings.PROTECTED_ATTACHMENTS_ROOT)
        os.makedirs(self.base_root, exist_ok=True)

    def save(self, file: UploadedFile, subfolder: str = "") -> str:
        self.validate_file(file)

        # Generate unique, non-colliding filename
        ext = os.path.splitext(file.name)[1].lower()
        unique_name = f"{uuid.uuid4().hex}{ext}"

        target_dir = os.path.join(self.base_root, subfolder)
        os.makedirs(target_dir, exist_ok=True)

        destination_path = os.path.join(target_dir, unique_name)
        with open(destination_path, 'wb+') as destination:
            for chunk in file.chunks():
                destination.write(chunk)

        return os.path.join(subfolder, unique_name).replace('\\', '/')

    def retrieve_path(self, relative_path: str) -> str:
        full_path = os.path.join(self.base_root, relative_path)
        # Prevent directory traversal attacks
        real_base = os.path.realpath(self.base_root)
        real_target = os.path.realpath(full_path)
        if not real_target.startswith(real_base) or not os.path.exists(real_target):
            raise FileNotFoundError("Requested attachment file not found.")
        return real_target

    def open_file(self, relative_path: str):
        return open(self.retrieve_path(relative_path), 'rb')

    def delete(self, relative_path: str) -> bool:
        try:
            full_path = self.retrieve_path(relative_path)
            if os.path.exists(full_path):
                os.remove(full_path)
                return True
        except FileNotFoundError:
            pass
        return False


class SupabaseS3StorageService(AttachmentStorageService):
    """
    S3-compatible private object storage adapter for Supabase Storage.

    Uses boto3 configured with SigV4 and path-style addressing, storing
    objects privately under UUID-based keys. Because Supabase S3 credentials
    bypass Storage RLS, all authorization checks remain enforced by Django.
    """

    def __init__(
        self,
        bucket_name: str = None,
        endpoint_url: str = None,
        region_name: str = None,
        access_key_id: str = None,
        secret_access_key: str = None,
        client=None,
    ):
        self.bucket_name = (
            bucket_name
            if bucket_name is not None
            else getattr(settings, 'SUPABASE_S3_BUCKET_NAME', '')
        )
        self.endpoint_url = (
            endpoint_url
            if endpoint_url is not None
            else getattr(settings, 'SUPABASE_S3_ENDPOINT_URL', '')
        )
        self.region_name = (
            region_name
            if region_name is not None
            else getattr(settings, 'SUPABASE_S3_REGION', '')
        )
        self.access_key_id = (
            access_key_id
            if access_key_id is not None
            else getattr(settings, 'SUPABASE_S3_ACCESS_KEY_ID', '')
        )
        self.secret_access_key = (
            secret_access_key
            if secret_access_key is not None
            else getattr(settings, 'SUPABASE_S3_SECRET_ACCESS_KEY', '')
        )

        if client is not None:
            if not self.bucket_name:
                raise ImproperlyConfigured("SUPABASE_S3_BUCKET_NAME must be configured.")
            self.client = client
        else:
            missing = [
                name
                for name, val in (
                    ('SUPABASE_S3_BUCKET_NAME', self.bucket_name),
                    ('SUPABASE_S3_ENDPOINT_URL', self.endpoint_url),
                    ('SUPABASE_S3_REGION', self.region_name),
                    ('SUPABASE_S3_ACCESS_KEY_ID', self.access_key_id),
                    ('SUPABASE_S3_SECRET_ACCESS_KEY', self.secret_access_key),
                )
                if not val
            ]
            if missing:
                raise ImproperlyConfigured(
                    f"Missing required Supabase S3 storage configuration: {', '.join(missing)}"
                )

            import boto3
            from botocore.config import Config

            self.client = boto3.client(
                's3',
                endpoint_url=self.endpoint_url,
                region_name=self.region_name,
                aws_access_key_id=self.access_key_id,
                aws_secret_access_key=self.secret_access_key,
                config=Config(
                    signature_version='s3v4',
                    s3={'addressing_style': 'path'},
                ),
            )

    @staticmethod
    def _normalize_key(relative_path: str) -> str:
        """Validate object keys and strictly reject path-traversal or absolute paths."""
        raw = (relative_path or '').strip()
        if not raw or raw.startswith('/') or raw.startswith('\\'):
            raise FileNotFoundError("Invalid attachment object key.")
        cleaned = raw.replace('\\', '/')
        if '..' in cleaned.split('/'):
            raise FileNotFoundError("Invalid attachment object key.")
        normalized = posixpath.normpath(cleaned)
        if normalized in ('', '.') or normalized.startswith('..'):
            raise FileNotFoundError("Invalid attachment object key.")
        return normalized

    def save(self, file: UploadedFile, subfolder: str = "") -> str:
        self.validate_file(file)

        ext = os.path.splitext(file.name)[1].lower()
        unique_name = f"{uuid.uuid4().hex}{ext}"
        safe_subfolder = subfolder.replace('\\', '/').strip('/')
        object_key = f"{safe_subfolder}/{unique_name}" if safe_subfolder else unique_name
        object_key = self._normalize_key(object_key)

        content_type = getattr(file, 'content_type', None) or 'application/octet-stream'
        file.seek(0)
        try:
            self.client.put_object(
                Bucket=self.bucket_name,
                Key=object_key,
                Body=file.read(),
                ContentType=content_type,
            )
        finally:
            file.seek(0)

        return object_key

    def open_file(self, relative_path: str):
        object_key = self._normalize_key(relative_path)
        try:
            response = self.client.get_object(Bucket=self.bucket_name, Key=object_key)
            return response['Body']
        except Exception as exc:
            resp = getattr(exc, 'response', None)
            if isinstance(resp, dict):
                error_code = str(resp.get('Error', {}).get('Code', ''))
                http_status = resp.get('ResponseMetadata', {}).get('HTTPStatusCode')
                if http_status == 404 or error_code in ('NoSuchKey', 'NotFound', '404'):
                    raise FileNotFoundError("Requested attachment file not found.") from exc
            if isinstance(exc, FileNotFoundError):
                raise
            raise

    def delete(self, relative_path: str) -> bool:
        try:
            object_key = self._normalize_key(relative_path)
            self.client.delete_object(Bucket=self.bucket_name, Key=object_key)
            return True
        except FileNotFoundError:
            return False
        except Exception as exc:
            logger.warning("Failed to delete Supabase S3 attachment %r: %s", relative_path, exc)
            return False
