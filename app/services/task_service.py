"""Task management business logic service."""

import math
from datetime import UTC, datetime
from typing import Any

from bson import ObjectId

from app.core.exceptions import BadRequestException, NotFoundException
from app.repositories.task_repo import TaskRepository
from app.schemas.common import PaginatedResponse, PaginationMeta
from app.schemas.task import (
    SortOrder,
    TaskCreate,
    TaskPriority,
    TaskReplace,
    TaskResponse,
    TaskSortField,
    TaskStatsResponse,
    TaskStatus,
    TaskUpdate,
)


def serialize_task(doc: dict[str, Any]) -> TaskResponse:
    """Map a MongoDB task document to TaskResponse."""
    return TaskResponse(
        id=str(doc["_id"]),
        owner_id=str(doc["owner_id"]),
        title=doc["title"],
        description=doc.get("description"),
        status=TaskStatus(doc["status"]),
        priority=TaskPriority(doc["priority"]),
        due_date=doc.get("due_date"),
        tags=list(doc.get("tags", [])),
        is_archived=bool(doc.get("is_archived", False)),
        completed_at=doc.get("completed_at"),
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
    )


def _normalize_filter_datetime(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


class TaskService:
    """Coordinates task validation, ownership scoping, and persistence."""

    def __init__(self, task_repo: TaskRepository) -> None:
        self.task_repo = task_repo

    async def create_task(self, owner_id: ObjectId, payload: TaskCreate) -> TaskResponse:
        now = datetime.now(UTC)
        completed_at = now if payload.status == TaskStatus.DONE else None
        document: dict[str, Any] = {
            "owner_id": owner_id,
            "title": payload.title,
            "description": payload.description,
            "status": payload.status.value,
            "priority": payload.priority.value,
            "due_date": payload.due_date,
            "tags": payload.tags,
            "is_archived": False,
            "completed_at": completed_at,
            "created_at": now,
            "updated_at": now,
        }
        created = await self.task_repo.create(document)
        return serialize_task(created)

    async def get_task(self, task_id: ObjectId, owner_id: ObjectId) -> TaskResponse:
        doc = await self.task_repo.get_by_id(task_id, owner_id)
        if doc is None:
            raise NotFoundException("Task not found.")
        return serialize_task(doc)

    async def list_tasks(
        self,
        *,
        owner_id: ObjectId,
        status: TaskStatus | None,
        priority: TaskPriority | None,
        tag: str | None,
        search: str | None,
        is_archived: bool | None,
        due_before: datetime | None,
        due_after: datetime | None,
        sort_by: TaskSortField,
        sort_order: SortOrder,
        page: int,
        page_size: int,
    ) -> PaginatedResponse[TaskResponse]:
        norm_before = _normalize_filter_datetime(due_before)
        norm_after = _normalize_filter_datetime(due_after)
        if norm_before and norm_after and norm_after > norm_before:
            raise BadRequestException("'due_after' must be earlier than or equal to 'due_before'.")

        docs, total = await self.task_repo.list_tasks(
            owner_id=owner_id,
            status=status,
            priority=priority,
            tag=tag,
            search=search,
            is_archived=is_archived,
            due_before=norm_before,
            due_after=norm_after,
            sort_by=sort_by,
            sort_order=sort_order,
            page=page,
            page_size=page_size,
        )
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return PaginatedResponse[TaskResponse](
            items=[serialize_task(doc) for doc in docs],
            meta=PaginationMeta(
                total=total,
                page=page,
                page_size=page_size,
                total_pages=total_pages,
                has_next=page < total_pages,
                has_prev=page > 1 and total_pages > 0,
            ),
        )

    async def replace_task(
        self,
        task_id: ObjectId,
        owner_id: ObjectId,
        payload: TaskReplace,
    ) -> TaskResponse:
        existing = await self.task_repo.get_by_id(task_id, owner_id)
        if existing is None:
            raise NotFoundException("Task not found.")

        now = datetime.now(UTC)
        completed_at = existing.get("completed_at")
        if payload.status == TaskStatus.DONE and completed_at is None:
            completed_at = now
        elif payload.status != TaskStatus.DONE:
            completed_at = None

        updates: dict[str, Any] = {
            "title": payload.title,
            "description": payload.description,
            "status": payload.status.value,
            "priority": payload.priority.value,
            "due_date": payload.due_date,
            "tags": payload.tags,
            "is_archived": payload.is_archived,
            "completed_at": completed_at,
            "updated_at": now,
        }
        updated = await self.task_repo.update(task_id, owner_id, updates)
        if updated is None:
            raise NotFoundException("Task not found.")
        return serialize_task(updated)

    async def update_task(
        self,
        task_id: ObjectId,
        owner_id: ObjectId,
        payload: TaskUpdate,
    ) -> TaskResponse:
        existing = await self.task_repo.get_by_id(task_id, owner_id)
        if existing is None:
            raise NotFoundException("Task not found.")

        now = datetime.now(UTC)
        updates: dict[str, Any] = {"updated_at": now}

        for field_name in payload.model_fields_set:
            value = getattr(payload, field_name)
            if isinstance(value, (TaskStatus, TaskPriority)):
                updates[field_name] = value.value
            else:
                updates[field_name] = value

        if "status" in payload.model_fields_set:
            if payload.status == TaskStatus.DONE:
                updates["completed_at"] = existing.get("completed_at") or now
            else:
                updates["completed_at"] = None

        updated = await self.task_repo.update(task_id, owner_id, updates)
        if updated is None:
            raise NotFoundException("Task not found.")
        return serialize_task(updated)

    async def update_task_status(
        self,
        task_id: ObjectId,
        owner_id: ObjectId,
        new_status: TaskStatus,
    ) -> TaskResponse:
        return await self.update_task(task_id, owner_id, TaskUpdate(status=new_status))

    async def delete_task(self, task_id: ObjectId, owner_id: ObjectId) -> None:
        deleted = await self.task_repo.delete(task_id, owner_id)
        if not deleted:
            raise NotFoundException("Task not found.")

    async def get_stats(self, owner_id: ObjectId) -> TaskStatsResponse:
        stats = await self.task_repo.get_stats(owner_id)
        return TaskStatsResponse(**stats)
