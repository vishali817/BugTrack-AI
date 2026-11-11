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
    'image/png': '.png',
    'image/jpeg': '.jpg',
    'image/webp': '.webp',
    'application/pdf': '.pdf',
    'text/plain': '.txt',
    'application/json': '.json',
    'text/csv': '.csv',
}

MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB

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
        if file.size > MAX_FILE_SIZE_BYTES:
            raise ValidationError(f"File size exceeds maximum allowed limit of {MAX_FILE_SIZE_BYTES // (1024 * 1024)}MB.")

        content_type = getattr(file, 'content_type', '')
        if content_type not in ALLOWED_MIME_TYPES:
            raise ValidationError(f"Unsupported file type: {content_type}. Allowed types: {list(ALLOWED_MIME_TYPES.keys())}")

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
