"""Shared schemas for pagination, status messages, error contracts, and ObjectId helpers."""

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class MessageResponse(BaseModel):
    """Simple confirmation response payload."""

    message: str = Field(..., examples=["Operation completed successfully."])


class ErrorDetail(BaseModel):
    """Structured error body returned by all exception handlers."""

    code: str = Field(..., examples=["VALIDATION_ERROR"])
    message: str = Field(..., examples=["Request validation failed."])
    details: Any = Field(default=None)
    request_id: str = Field(..., examples=["d3b07384-d113-4ec6-aa6d-7b9d6c1e2f3a"])


class ErrorResponse(BaseModel):
    """Top-level error envelope documented across all OpenAPI endpoints."""

    error: ErrorDetail


class PaginationMeta(BaseModel):
    """Pagination metadata for list endpoints."""

    total: int = Field(..., ge=0, description="Total number of matching records.")
    page: int = Field(..., ge=1, description="Current 1-based page number.")
    page_size: int = Field(..., ge=1, description="Number of items per page.")
    total_pages: int = Field(..., ge=0, description="Total number of pages.")
    has_next: bool = Field(..., description="Whether a next page exists.")
    has_prev: bool = Field(..., description="Whether a previous page exists.")


class PaginatedResponse(BaseModel, Generic[T]):
    """Generic paginated list response."""

    model_config = ConfigDict(from_attributes=True)

    items: list[T]
    meta: PaginationMeta


class HealthResponse(BaseModel):
    """Health/readiness check response."""

    status: str = Field(..., examples=["ok"])
    service: str = Field(..., examples=["Task Management API"])
    version: str = Field(..., examples=["1.0.0"])
    environment: str = Field(..., examples=["development"])
    database: str | None = Field(default=None, examples=["connected"])
