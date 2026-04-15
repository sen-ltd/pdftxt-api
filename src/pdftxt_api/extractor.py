"""Pure extraction module. No FastAPI imports here.

Wraps ``pypdf`` to pull text page-by-page plus metadata. Returns a plain
dataclass so the web layer can shape it into whichever response it wants.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from typing import List, Optional

from pypdf import PdfReader
from pypdf.errors import PdfReadError, PdfStreamError

PDF_MAGIC = b"%PDF-"


class NotAPdfError(ValueError):
    """Raised when the byte payload does not look like a PDF."""


class CorruptPdfError(ValueError):
    """Raised when pypdf refuses to parse the document."""


@dataclass
class PageText:
    page: int  # 1-indexed, matches how humans count PDF pages
    text: str


@dataclass
class PdfMetadata:
    title: Optional[str] = None
    author: Optional[str] = None
    pages: int = 0


@dataclass
class ExtractionResult:
    text: str
    page_count: int
    pages: List[PageText] = field(default_factory=list)
    metadata: PdfMetadata = field(default_factory=PdfMetadata)


def looks_like_pdf(data: bytes) -> bool:
    """Check PDF magic bytes. Client-reported MIME type is not trusted."""
    return data[:5] == PDF_MAGIC


def _clean(value: object) -> Optional[str]:
    if value is None:
        return None
    s = str(value).strip()
    return s or None


def extract_text(data: bytes) -> ExtractionResult:
    """Extract text and metadata from a PDF byte payload.

    Raises
    ------
    NotAPdfError
        If ``data`` does not start with the PDF magic bytes.
    CorruptPdfError
        If pypdf fails to parse the document.
    """
    if not looks_like_pdf(data):
        raise NotAPdfError("payload does not start with %PDF- magic bytes")

    try:
        reader = PdfReader(io.BytesIO(data), strict=False)
    except (PdfReadError, PdfStreamError, ValueError, OSError) as exc:
        raise CorruptPdfError(f"pypdf failed to parse document: {exc}") from exc

    pages: List[PageText] = []
    for idx, page in enumerate(reader.pages, start=1):
        try:
            page_text = page.extract_text() or ""
        except Exception as exc:  # pypdf raises a variety of types on bad pages
            raise CorruptPdfError(
                f"pypdf failed on page {idx}: {exc}"
            ) from exc
        pages.append(PageText(page=idx, text=page_text))

    full_text = "\n\n".join(p.text for p in pages if p.text)

    meta = PdfMetadata(pages=len(pages))
    raw_meta = reader.metadata
    if raw_meta is not None:
        meta.title = _clean(raw_meta.get("/Title"))
        meta.author = _clean(raw_meta.get("/Author"))

    return ExtractionResult(
        text=full_text,
        page_count=len(pages),
        pages=pages,
        metadata=meta,
    )
