"""Test fixtures.

``sample.pdf`` is checked in, but we also regenerate it on demand if it's
missing so a fresh clone + ``pytest`` still works. Generation uses reportlab,
a dev-only dep.
"""

from __future__ import annotations

import pathlib

FIXTURE_DIR = pathlib.Path(__file__).parent / "fixtures"
SAMPLE_PDF = FIXTURE_DIR / "sample.pdf"
NOT_A_PDF = FIXTURE_DIR / "not-a-pdf.txt"


def _build_sample_pdf() -> None:
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas

    FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(SAMPLE_PDF), pagesize=letter)
    c.setTitle("pdftxt-api sample")
    c.setAuthor("SEN test suite")

    c.drawString(72, 720, "Page 1: Hello world")
    c.showPage()

    c.drawString(72, 720, "Page 2: This is the second page")
    c.showPage()

    c.drawString(72, 720, "Page 3: And a third one for good measure")
    c.showPage()

    c.save()


def _build_not_a_pdf() -> None:
    FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
    NOT_A_PDF.write_text("this is plain text, not a pdf\n", encoding="utf-8")


def pytest_configure(config) -> None:  # noqa: D401 - pytest hook
    if not SAMPLE_PDF.exists():
        _build_sample_pdf()
    if not NOT_A_PDF.exists():
        _build_not_a_pdf()
