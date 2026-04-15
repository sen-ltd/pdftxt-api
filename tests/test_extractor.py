"""Unit tests for the pure extraction module (no FastAPI involved)."""

from __future__ import annotations

import pathlib

import pytest

from pdftxt_api.extractor import (
    CorruptPdfError,
    NotAPdfError,
    PDF_MAGIC,
    extract_text,
    looks_like_pdf,
)

FIXTURES = pathlib.Path(__file__).parent / "fixtures"


def _sample_bytes() -> bytes:
    return (FIXTURES / "sample.pdf").read_bytes()


def test_looks_like_pdf_true() -> None:
    assert looks_like_pdf(PDF_MAGIC + b"1.4\n...")
    assert looks_like_pdf(_sample_bytes())


def test_looks_like_pdf_false() -> None:
    assert not looks_like_pdf(b"hello world")
    assert not looks_like_pdf(b"")
    assert not looks_like_pdf(b"PK\x03\x04 zip file")


def test_extract_text_returns_page_boundaries() -> None:
    result = extract_text(_sample_bytes())
    assert result.page_count == 3
    assert len(result.pages) == 3
    assert result.pages[0].page == 1
    assert result.pages[1].page == 2
    assert result.pages[2].page == 3
    assert "Hello world" in result.pages[0].text
    assert "second page" in result.pages[1].text
    assert "third one" in result.pages[2].text


def test_extract_text_joins_full_text() -> None:
    result = extract_text(_sample_bytes())
    assert "Hello world" in result.text
    assert "second page" in result.text
    assert "third one" in result.text


def test_extract_text_metadata() -> None:
    result = extract_text(_sample_bytes())
    assert result.metadata.pages == 3
    assert result.metadata.title == "pdftxt-api sample"
    assert result.metadata.author == "SEN test suite"


def test_extract_text_rejects_non_pdf() -> None:
    with pytest.raises(NotAPdfError):
        extract_text(b"this is not a pdf at all")


def test_extract_text_rejects_corrupt_pdf() -> None:
    # Valid magic bytes but garbage body.
    with pytest.raises(CorruptPdfError):
        extract_text(b"%PDF-1.4\n<<garbage>>\n")
