"""Task CRUD, filtering, sorting, and analytics schemas with strict validation."""

import re
from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

TAG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{0,29}$")
MAX_TAGS = 10


class TaskStatus(StrEnum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    DONE = "done"
    CANCELLED = "cancelled"


class TaskPriority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class TaskSortField(StrEnum):
    CREATED_AT = "created_at"
    UPDATED_AT = "updated_at"
    DUE_DATE = "due_date"
    PRIORITY = "priority"
    TITLE = "title"


class SortOrder(StrEnum):
    ASC = "asc"
    DESC = "desc"


def _normalize_due_date(value: datetime | None, *, forbid_past: bool = False) -> datetime | None:
    if value is None:
        return None
    normalized = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
    if forbid_past and normalized < datetime.now(UTC):
        raise ValueError("due_date must be in the future.")
    return normalized


def _normalize_tags(tags: list[str] | None) -> list[str]:
    if tags is None:
        return []
    if len(tags) > MAX_TAGS:
        raise ValueError(f"A task can have at most {MAX_TAGS} tags.")
    normalized: list[str] = []
    seen: set[str] = set()
    for raw_tag in tags:
        tag = raw_tag.strip().lower()
        if not TAG_PATTERN.match(tag):
            raise ValueError(
                f"Invalid tag '{raw_tag}'. Tags must be 1-30 chars containing only "
                "letters, digits, hyphens, or underscores."
            )
        if tag not in seen:
            seen.add(tag)
            normalized.append(tag)
    return normalized


class TaskCreate(BaseModel):
    """Payload to create a new task."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(
        ...,
        min_length=1,
        max_length=150,
        description="Concise task title (1-150 characters).",
        examples=["Implement JWT refresh endpoint"],
    )
    description: str | None = Field(
        default=None,
        max_length=5000,
        description="Detailed task description (optional, max 5000 characters).",
        examples=["Add /api/v1/auth/refresh with strict token type validation."],
    )
    status: TaskStatus = Field(default=TaskStatus.TODO, examples=[TaskStatus.TODO])
    priority: TaskPriority = Field(default=TaskPriority.MEDIUM, examples=[TaskPriority.HIGH])
    due_date: datetime | None = Field(
        default=None,
        description="Optional ISO-8601 due date (must be in the future).",
        examples=["2027-01-15T18:00:00Z"],
    )
    tags: list[str] = Field(
        default_factory=list,
        max_length=MAX_TAGS,
        description="Up to 10 unique lowercase tags.",
        examples=[["backend", "security"]],
    )

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str | None) -> str | None:
        if value == "":
            return None
        return value

    @field_validator("due_date")
    @classmethod
    def validate_due_date(cls, value: datetime | None) -> datetime | None:
        return _normalize_due_date(value, forbid_past=True)

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, value: list[str]) -> list[str]:
        return _normalize_tags(value)


class TaskReplace(BaseModel):
    """Payload to fully replace an existing task (PUT)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(..., min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=5000)
    status: TaskStatus = Field(...)
    priority: TaskPriority = Field(...)
    due_date: datetime | None = Field(default=None)
    tags: list[str] = Field(default_factory=list, max_length=MAX_TAGS)
    is_archived: bool = Field(default=False)

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str | None) -> str | None:
        if value == "":
            return None
        return value

    @field_validator("due_date")
    @classmethod
    def validate_due_date(cls, value: datetime | None) -> datetime | None:
        return _normalize_due_date(value, forbid_past=False)

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, value: list[str]) -> list[str]:
        return _normalize_tags(value)


class TaskUpdate(BaseModel):
    """Payload to partially update an existing task (PATCH)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=5000)
    status: TaskStatus | None = Field(default=None)
    priority: TaskPriority | None = Field(default=None)
    due_date: datetime | None = Field(default=None)
    tags: list[str] | None = Field(default=None, max_length=MAX_TAGS)
    is_archived: bool | None = Field(default=None)

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str | None) -> str | None:
        if value == "":
            return None
        return value

    @field_validator("due_date")
    @classmethod
    def validate_due_date(cls, value: datetime | None) -> datetime | None:
        return _normalize_due_date(value, forbid_past=False)

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return _normalize_tags(value)

    @model_validator(mode="after")
    def validate_update_payload(self) -> "TaskUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided for update.")
        non_nullable = ("title", "status", "priority", "tags", "is_archived")
        for field_name in non_nullable:
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"'{field_name}' cannot be null.")
        return self


class TaskStatusUpdate(BaseModel):
    """Lightweight payload for updating only a task's status."""

    model_config = ConfigDict(extra="forbid")

    status: TaskStatus = Field(..., examples=[TaskStatus.DONE])


class TaskResponse(BaseModel):
    """Task document serialized for API consumers."""

    id: str = Field(
        ...,
        description="MongoDB ObjectId string.",
        examples=["676f1c2e9a4f8b001234abcd"],
    )
    owner_id: str = Field(..., description="Owner user MongoDB ObjectId string.")
    title: str
    description: str | None = None
    status: TaskStatus
    priority: TaskPriority
    due_date: datetime | None = None
    tags: list[str]
    is_archived: bool
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class TaskStatsResponse(BaseModel):
    """Aggregated task statistics for the authenticated user."""

    total: int = Field(..., ge=0)
    archived: int = Field(..., ge=0)
    overdue: int = Field(..., ge=0)
    by_status: dict[TaskStatus, int]
    by_priority: dict[TaskPriority, int]
