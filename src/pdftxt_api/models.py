"""Pydantic response models for the API layer."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class PageTextModel(BaseModel):
    page: int = Field(..., description="1-indexed page number")
    text: str = Field(..., description="Extracted text for this page")


class PdfMetadataModel(BaseModel):
    title: Optional[str] = Field(None, description="Document title, if present")
    author: Optional[str] = Field(None, description="Document author, if present")
    pages: int = Field(..., description="Total number of pages")


class ExtractResponse(BaseModel):
    text: str = Field(..., description="Full document text, pages joined with blank line")
    page_count: int = Field(..., description="Number of pages processed")
    pages: List[PageTextModel]
    metadata: PdfMetadataModel


class ErrorResponse(BaseModel):
    error: str
    detail: str


class HealthResponse(BaseModel):
    status: str
    version: str
