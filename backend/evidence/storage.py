"""Pluggable evidence file storage with local filesystem implementation."""

import hashlib
from pathlib import Path
from typing import Protocol
from uuid import uuid4

from backend.exceptions import NotFoundError, ValidationError


class EvidenceStorage(Protocol):
    """Abstract storage interface allowing seamless swap to object storage later."""

    def save(self, content: bytes, *, extension: str = "") -> tuple[str, str]:
        """Persist bytes and return (storage_key, sha256_hex)."""

    def read(self, storage_key: str) -> bytes:
        """Read bytes for a validated storage_key."""


class LocalFilesystemStorage:
    """Isolated local filesystem storage using randomized UUID keys."""

    def __init__(self, root_dir: Path) -> None:
        self._root = root_dir.resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    def _safe_resolve(self, storage_key: str) -> Path:
        if ".." in storage_key or storage_key.startswith(("/", "\\")):
            raise ValidationError("Invalid storage key.")
        candidate = (self._root / storage_key).resolve()
        if not str(candidate).startswith(str(self._root)):
            raise ValidationError("Storage path traversal rejected.")
        return candidate

    def save(self, content: bytes, *, extension: str = "") -> tuple[str, str]:
        if not content:
            raise ValidationError("Uploaded file is empty.")
        clean_ext = ""
        if extension:
            clean_ext = "." + "".join(ch for ch in extension.lstrip(".") if ch.isalnum())[:10]
        storage_key = f"{uuid4().hex}{clean_ext}"
        target = self._safe_resolve(storage_key)
        target.write_bytes(content)
        checksum = hashlib.sha256(content).hexdigest()
        return storage_key, checksum

    def read(self, storage_key: str) -> bytes:
        target = self._safe_resolve(storage_key)
        if not target.is_file():
            raise NotFoundError("Evidence file not found in storage.")
        return target.read_bytes()
