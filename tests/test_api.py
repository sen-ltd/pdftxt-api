"""API-level tests using FastAPI's synchronous TestClient."""

from __future__ import annotations

import pathlib

import pytest
from fastapi.testclient import TestClient

from pdftxt_api.main import app

FIXTURES = pathlib.Path(__file__).parent / "fixtures"


@pytest.fixture()
def client() -> TestClient:
    return TestClient(app)


def _sample() -> bytes:
    return (FIXTURES / "sample.pdf").read_bytes()


def test_health(client: TestClient) -> None:
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert "version" in body


def test_landing_page_is_html(client: TestClient) -> None:
    r = client.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert "pdftxt-api" in r.text
    assert "/extract" in r.text


def test_openapi_schema(client: TestClient) -> None:
    r = client.get("/openapi.json")
    assert r.status_code == 200
    schema = r.json()
    assert "/extract" in schema["paths"]
    assert "/health" in schema["paths"]


def test_extract_json_success(client: TestClient) -> None:
    r = client.post(
        "/extract",
        files={"file": ("sample.pdf", _sample(), "application/pdf")},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["page_count"] == 3
    assert len(body["pages"]) == 3
    assert body["pages"][0]["page"] == 1
    assert "Hello world" in body["pages"][0]["text"]
    assert "second page" in body["pages"][1]["text"]
    assert "Hello world" in body["text"]


def test_extract_metadata_present(client: TestClient) -> None:
    r = client.post(
        "/extract",
        files={"file": ("sample.pdf", _sample(), "application/pdf")},
    )
    assert r.status_code == 200
    meta = r.json()["metadata"]
    assert meta["pages"] == 3
    assert meta["title"] == "pdftxt-api sample"
    assert meta["author"] == "SEN test suite"


def test_extract_plain_format(client: TestClient) -> None:
    r = client.post(
        "/extract?format=plain",
        files={"file": ("sample.pdf", _sample(), "application/pdf")},
    )
    assert r.status_code == 200
    assert "text/plain" in r.headers["content-type"]
    assert "Hello world" in r.text
    assert "second page" in r.text


def test_extract_non_pdf_returns_415(client: TestClient) -> None:
    r = client.post(
        "/extract",
        files={"file": ("not-a-pdf.txt", b"not a pdf", "application/pdf")},
    )
    assert r.status_code == 415
    body = r.json()
    assert body["error"] == "unsupported_media_type"
    assert "magic bytes" in body["detail"]


def test_extract_non_pdf_fixture_file(client: TestClient) -> None:
    content = (FIXTURES / "not-a-pdf.txt").read_bytes()
    r = client.post(
        "/extract",
        files={"file": ("not-a-pdf.txt", content, "text/plain")},
    )
    assert r.status_code == 415


def test_extract_corrupt_pdf_returns_422(client: TestClient) -> None:
    # Proper magic bytes but unparseable body.
    corrupt = b"%PDF-1.4\n<<not a real pdf>>\n"
    r = client.post(
        "/extract",
        files={"file": ("broken.pdf", corrupt, "application/pdf")},
    )
    assert r.status_code == 422
    assert r.json()["error"] == "unprocessable_pdf"


def test_extract_missing_file_field_returns_422(client: TestClient) -> None:
    r = client.post("/extract")
    # FastAPI / Starlette use 422 for missing multipart field validation.
    assert r.status_code == 422


def test_extract_oversize_returns_413(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    # Force the limit down to 1 byte so any real PDF trips it.
    monkeypatch.setenv("MAX_UPLOAD_MB", "0")
    # MAX_UPLOAD_MB=0 means 0 bytes allowed.
    r = client.post(
        "/extract",
        files={"file": ("sample.pdf", _sample(), "application/pdf")},
    )
    assert r.status_code == 413
    body = r.json()
    assert body["error"] == "payload_too_large"


def test_extract_format_validation(client: TestClient) -> None:
    r = client.post(
        "/extract?format=xml",
        files={"file": ("sample.pdf", _sample(), "application/pdf")},
    )
    assert r.status_code == 422  # query validation


def test_extract_wrong_magic_bytes_still_rejected(client: TestClient) -> None:
    # Client lies about MIME type; server should still reject.
    r = client.post(
        "/extract",
        files={"file": ("trick.pdf", b"<html>hi</html>", "application/pdf")},
    )
    assert r.status_code == 415
