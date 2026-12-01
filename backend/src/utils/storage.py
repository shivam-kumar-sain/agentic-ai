"""Async file storage with validation and size enforcement."""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from pathlib import Path

import anyio
from fastapi import UploadFile

from src.core.config import Settings
from src.core.exceptions import AppValidationError, PayloadTooLargeError


@dataclass(frozen=True)
class StoredFile:
    path: Path
    filename: str
    original_filename: str
    content_type: str
    extension: str
    size_bytes: int
    sha256: str


class FileStorage:
    def __init__(self, settings: Settings) -> None:
        self._base_path = settings.upload_path
        self._max_bytes = settings.max_upload_size_mb * 1024 * 1024
        self._allowed = settings.allowed_upload_extensions_list

    def _validate(self, original_filename: str) -> tuple[str, str]:
        safe_name = Path(original_filename).name
        extension = Path(safe_name).suffix.lower()
        if not extension:
            raise AppValidationError("Uploaded file must have a file extension")
        if extension not in self._allowed:
            raise AppValidationError(
                f"Unsupported file type {extension}. "
                f"Allowed: {', '.join(self._allowed)}"
            )
        return safe_name, extension.lstrip(".")

    async def save(self, *, user_id: uuid.UUID, upload: UploadFile) -> StoredFile:
        original_filename, extension = self._validate(upload.filename or "")
        user_dir = self._base_path / str(user_id)
        user_dir.mkdir(parents=True, exist_ok=True)
        target = user_dir / f"{uuid.uuid4().hex}.{extension}"

        digest = hashlib.sha256()
        size = 0
        try:
            async with await anyio.open_file(target, "wb") as handle:
                while True:
                    chunk = await upload.read(1024 * 1024)
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > self._max_bytes:
                        raise PayloadTooLargeError(
                            f"File exceeds the {self._max_bytes // (1024 * 1024)} MB limit"
                        )
                    digest.update(chunk)
                    await handle.write(chunk)
        except Exception:
            target.unlink(missing_ok=True)
            raise

        if size == 0:
            target.unlink(missing_ok=True)
            raise AppValidationError("Uploaded file is empty")

        return StoredFile(
            path=target,
            filename=target.name,
            original_filename=original_filename,
            content_type=upload.content_type or "application/octet-stream",
            extension=extension,
            size_bytes=size,
            sha256=digest.hexdigest(),
        )

    @staticmethod
    async def delete(path: Path | str) -> None:
        await anyio.to_thread.run_sync(lambda: Path(path).unlink(missing_ok=True))
