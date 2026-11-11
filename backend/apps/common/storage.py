"""
Attachment Storage Abstraction for BugTrack AI.
"""

from abc import ABC, abstractmethod
import os
import uuid
from django.conf import settings
from django.core.files.uploadedfile import UploadedFile
from django.core.exceptions import ValidationError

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
    """Abstract interface for storing and retrieving issue attachments."""

    @abstractmethod
    def save(self, file: UploadedFile, subfolder: str) -> str:
        """Persists file securely, returning the relative storage path/key."""
        pass

    @abstractmethod
    def retrieve_path(self, relative_path: str) -> str:
        """Returns the absolute file path for authorized streaming."""
        pass

    @abstractmethod
    def delete(self, relative_path: str) -> bool:
        """Removes the file from storage."""
        pass


class LocalFileSystemStorageService(AttachmentStorageService):
    """Protected local filesystem storage implementation."""

    def __init__(self, base_root: str = None):
        self.base_root = base_root or str(settings.PROTECTED_ATTACHMENTS_ROOT)
        os.makedirs(self.base_root, exist_ok=True)

    def validate_file(self, file: UploadedFile):
        """
        Comprehensive file validation:
          1. File existence and non-empty filename.
          2. Size limit enforcement (max 10MB).
          3. MIME type whitelist check.
          4. Extension matching the claimed MIME type.
          5. Strict rejection of executable headers (even if renamed to an allowed extension).
          6. Deep content inspection (magic bytes) matching genuine format.
        """
        if not file.name:
            raise ValidationError("Attachment must have a valid filename.")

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

    def delete(self, relative_path: str) -> bool:
        try:
            full_path = self.retrieve_path(relative_path)
            if os.path.exists(full_path):
                os.remove(full_path)
                return True
        except FileNotFoundError:
            pass
        return False
