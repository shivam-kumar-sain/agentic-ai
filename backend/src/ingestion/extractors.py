"""Document text extraction for the ingestion pipeline."""

from __future__ import annotations

import asyncio
from pathlib import Path

from src.core.exceptions import AppValidationError


class DocumentExtractor:
    """Extracts plain text from supported document formats."""

    supported_extensions = {"pdf", "txt", "md", "markdown", "html", "htm"}

    async def extract(self, path: Path, extension: str) -> str:
        extension = extension.lower().lstrip(".")
        if extension not in self.supported_extensions:
            raise AppValidationError(f"Unsupported document type: .{extension}")

        if extension == "pdf":
            text = await asyncio.to_thread(self._extract_pdf, path)
        elif extension in {"html", "htm"}:
            text = await asyncio.to_thread(self._extract_html, path)
        else:
            text = await asyncio.to_thread(self._extract_text, path)

        text = text.replace("\x00", "").strip()
        if not text:
            raise AppValidationError("No extractable text found in the document")
        return text

    @staticmethod
    def _extract_pdf(path: Path) -> str:
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception as exc:  # pragma: no cover - depends on PDF
                raise AppValidationError("Encrypted PDFs are not supported") from exc
        return "\n\n".join(page.extract_text() or "" for page in reader.pages)

    @staticmethod
    def _extract_html(path: Path) -> str:
        from bs4 import BeautifulSoup

        html = path.read_text(encoding="utf-8", errors="replace")
        soup = BeautifulSoup(html, "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        return soup.get_text(separator="\n")

    @staticmethod
    def _extract_text(path: Path) -> str:
        raw = path.read_bytes()
        for encoding in ("utf-8-sig", "utf-8", "latin-1"):
            try:
                return raw.decode(encoding)
            except UnicodeDecodeError:
                continue
        return raw.decode("utf-8", errors="replace")
