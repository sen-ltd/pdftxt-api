"""FastAPI app: routes, error shaping, size limits, HTML landing page."""

from __future__ import annotations

import os
from typing import Union

from fastapi import FastAPI, File, Query, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse

from . import __version__
from .extractor import CorruptPdfError, NotAPdfError, extract_text
from .logging import JsonRequestLogger
from .models import (
    ErrorResponse,
    ExtractResponse,
    HealthResponse,
    PageTextModel,
    PdfMetadataModel,
)


def _max_upload_bytes() -> int:
    mb = int(os.environ.get("MAX_UPLOAD_MB", "20"))
    return mb * 1024 * 1024


app = FastAPI(
    title="pdftxt-api",
    version=__version__,
    description=(
        "Small FastAPI service that extracts text from PDFs using pypdf. "
        "One endpoint, ~60 MB Docker image, no JVM."
    ),
)

app.add_middleware(JsonRequestLogger)


def _error(status: int, error: str, detail: str) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content=ErrorResponse(error=error, detail=detail).model_dump(),
    )


LANDING_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>pdftxt-api</title>
<style>
  body { font-family: -apple-system, system-ui, sans-serif; max-width: 720px;
         margin: 2rem auto; padding: 0 1rem; color: #222; line-height: 1.5; }
  h1 { margin-bottom: 0.2rem; }
  code, pre { background: #f4f4f4; border-radius: 4px; }
  code { padding: 1px 4px; }
  pre { padding: 12px; overflow-x: auto; }
  a { color: #0b6; }
  .muted { color: #777; font-size: 0.9rem; }
</style>
</head>
<body>
  <h1>pdftxt-api</h1>
  <p class="muted">FastAPI + pypdf. Extract text from PDFs over HTTP.</p>
  <h2>Endpoints</h2>
  <ul>
    <li><code>POST /extract</code> &mdash; multipart upload, returns JSON</li>
    <li><code>POST /extract?format=plain</code> &mdash; returns <code>text/plain</code></li>
    <li><code>GET  /health</code> &mdash; liveness probe</li>
    <li><code>GET  /docs</code> &mdash; OpenAPI / Swagger UI</li>
  </ul>
  <h2>Try it</h2>
<pre>curl -F "file=@document.pdf" http://localhost:8000/extract | jq</pre>
  <p class="muted">Max upload size is configurable via <code>MAX_UPLOAD_MB</code>.</p>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def landing() -> HTMLResponse:
    return HTMLResponse(LANDING_HTML)


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok", version=__version__)


@app.post(
    "/extract",
    response_model=ExtractResponse,
    responses={
        413: {"model": ErrorResponse, "description": "Upload exceeds size limit"},
        415: {"model": ErrorResponse, "description": "Not a PDF"},
        422: {"model": ErrorResponse, "description": "Malformed PDF"},
    },
)
async def extract(
    request: Request,
    file: UploadFile = File(..., description="PDF file to extract"),
    format: str = Query("json", pattern="^(json|plain)$"),
) -> Union[ExtractResponse, PlainTextResponse, JSONResponse]:
    """Extract text from a PDF upload.

    * ``format=json`` (default): full structured response.
    * ``format=plain``: ``text/plain`` body for piping into grep.
    """
    max_bytes = _max_upload_bytes()

    # Read with a hard cap. We deliberately read into memory: this service
    # targets small documents (default 20 MB). Streaming extraction needs a
    # different engine.
    data = await file.read()
    if len(data) > max_bytes:
        return _error(
            413,
            "payload_too_large",
            f"file exceeds MAX_UPLOAD_MB={max_bytes // (1024 * 1024)}",
        )

    try:
        result = extract_text(data)
    except NotAPdfError as exc:
        return _error(415, "unsupported_media_type", str(exc))
    except CorruptPdfError as exc:
        return _error(422, "unprocessable_pdf", str(exc))

    if format == "plain":
        return PlainTextResponse(result.text)

    return ExtractResponse(
        text=result.text,
        page_count=result.page_count,
        pages=[PageTextModel(page=p.page, text=p.text) for p in result.pages],
        metadata=PdfMetadataModel(
            title=result.metadata.title,
            author=result.metadata.author,
            pages=result.metadata.pages,
        ),
    )
