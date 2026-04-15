# pdftxt-api

A small **FastAPI** service that extracts text from PDFs. One endpoint, one purpose: accept a PDF, return the text. No JVM. No OCR. No 200 MB container.

```bash
# Clone
git clone https://github.com/sen-ltd/pdftxt-api
cd pdftxt-api

# Build & run via Docker
docker build -t pdftxt-api .
docker run --rm -p 8000:8000 pdftxt-api

# In another shell
curl -F "file=@tests/fixtures/sample.pdf" http://localhost:8000/extract | jq
```

![Screenshot](./assets/screenshot.png)

## Why this exists

Every team eventually needs "accept a PDF, give me back the text" for search indexing, AI pipelines, compliance workflows, or just plumbing. The usual answers all feel oversized for what is essentially one function:

- **Apache Tika** — great library, but the server image is ~200 MB of JVM and you now own a Java runtime in your stack.
- **AWS Textract / Google Document AI** — excellent for scanned docs; overkill (and expensive) for PDFs that already have a text layer.
- **Custom microservice around pdfminer** — slower, heavier dep tree.

`pdftxt-api` is a ~60 MB Alpine image built around [`pypdf`](https://pypi.org/project/pypdf/) (the maintained fork of `PyPDF2`). Pure Python, one endpoint, FastAPI-generated OpenAPI spec. It handles the 90% case (PDFs with an embedded text layer) and is upfront about what it can't do (scanned images, complex layout reconstruction).

## Endpoints

| Method | Path | Purpose |
|--------|------|---------|
| `GET`  | `/` | Minimal HTML landing page with a curl example |
| `GET`  | `/health` | Liveness probe: `{"status":"ok","version":"..."}` |
| `POST` | `/extract` | Multipart PDF upload, returns structured JSON |
| `POST` | `/extract?format=plain` | Same, but returns `text/plain` |
| `GET`  | `/docs` | FastAPI auto-generated Swagger UI |
| `GET`  | `/openapi.json` | OpenAPI 3 spec |

### JSON response shape

```json
{
  "text": "Page 1: Hello world\n\nPage 2: This is the second page\n...",
  "page_count": 3,
  "pages": [
    {"page": 1, "text": "Page 1: Hello world"},
    {"page": 2, "text": "Page 2: This is the second page"},
    {"page": 3, "text": "Page 3: And a third one for good measure"}
  ],
  "metadata": {
    "title": "pdftxt-api sample",
    "author": "SEN test suite",
    "pages": 3
  }
}
```

Page boundaries are preserved so callers can map results back to page numbers — useful for citation-style UIs and chunking for embeddings.

### Plain text mode

```bash
curl -sS -F "file=@doc.pdf" "http://localhost:8000/extract?format=plain" | grep -i invoice
```

## Error responses

Every error returns JSON of the shape `{"error": "code", "detail": "human message"}`:

| Status | Code | When |
|--------|------|------|
| 413 | `payload_too_large` | Upload exceeds `MAX_UPLOAD_MB` (default 20) |
| 415 | `unsupported_media_type` | Bytes don't start with `%PDF-` magic |
| 422 | `unprocessable_pdf` | `pypdf` refuses to parse the document |
| 422 | (FastAPI default) | Missing `file` field or invalid `format=` value |

Content-type is validated by **PDF magic bytes**, not the client-reported MIME — a malicious or confused client can't lie its way past the guard.

## Configuration

| Env var | Default | Meaning |
|---------|---------|---------|
| `HOST` | `0.0.0.0` | Bind address |
| `PORT` | `8000` | Bind port |
| `MAX_UPLOAD_MB` | `20` | Reject uploads over this size with 413 |

## Limitations (read before you ship)

- **No OCR.** Scanned PDFs with no text layer come back with empty or near-empty `text`. If you need OCR, reach for Tesseract, Textract, or Document AI — this service is not that.
- **Text, not layout.** `pypdf` gives you the text stream, not a reconstructed 2D layout. Tables and multi-column articles often read in a surprising order. If you need layout analysis, `pdfplumber` or `unstructured` are better fits (at the cost of a much heavier image).
- **In-memory.** The entire upload is buffered before parsing. That's why there's a hard `MAX_UPLOAD_MB` limit. Streaming extraction would need a different engine.

## Development

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn pdftxt_api.main:app --reload
```

The test suite includes a `conftest.py` that builds `tests/fixtures/sample.pdf` via `reportlab` if it's missing. That's the only reason `reportlab` is a dev dep.

### Running tests inside the Docker image

```bash
docker run --rm --entrypoint pytest pdftxt-api -q
```

## License

MIT. See [LICENSE](./LICENSE).

<!-- sen-publish:links -->
## Links

- 📝 dev.to: https://dev.to/sendotltd/a-60-mb-fastapi-service-that-extracts-text-from-pdfs-and-why-it-beats-tika-for-the-90-case-42gf
<!-- /sen-publish:links -->
