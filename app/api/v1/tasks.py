"""Protected Task Management CRUD API endpoints."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUserDep, TaskIdDep, TaskServiceDep
from app.core.config import get_settings
from app.schemas.common import ErrorResponse, PaginatedResponse
from app.schemas.task import (
    SortOrder,
    TaskCreate,
    TaskPriority,
    TaskReplace,
    TaskResponse,
    TaskSortField,
    TaskStatsResponse,
    TaskStatus,
    TaskStatusUpdate,
    TaskUpdate,
)

settings = get_settings()
router = APIRouter(
    prefix="/tasks",
    tags=["Tasks"],
    responses={
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponse,
            "description": "Missing, invalid, or expired access token.",
        },
    },
)


@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a task",
    description="Creates a new task owned by the authenticated user.",
    responses={
        status.HTTP_422_UNPROCESSABLE_CONTENT: {
            "model": ErrorResponse,
            "description": "Validation error.",
        },
    },
)
async def create_task(
    payload: TaskCreate,
    current_user: CurrentUserDep,
    service: TaskServiceDep,
) -> TaskResponse:
    return await service.create_task(current_user["_id"], payload)


@router.get(
    "/stats",
    response_model=TaskStatsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get task statistics",
    description=(
        "Returns aggregated task counts (total, archived, overdue, by status, by priority)."
    ),
)
async def get_task_stats(
    current_user: CurrentUserDep,
    service: TaskServiceDep,
) -> TaskStatsResponse:
    return await service.get_stats(current_user["_id"])


@router.get(
    "",
    response_model=PaginatedResponse[TaskResponse],
    status_code=status.HTTP_200_OK,
    summary="List tasks with filtering, search, sorting, and pagination",
    description=(
        "Retrieves tasks belonging to the authenticated user. Supports filtering by status, "
        "priority, tag, archive state, and due date range, plus search and sorting."
    ),
    responses={
        status.HTTP_400_BAD_REQUEST: {
            "model": ErrorResponse,
            "description": "Invalid filter range.",
        },
    },
)
async def list_tasks(
    current_user: CurrentUserDep,
    service: TaskServiceDep,
    status_filter: Annotated[TaskStatus | None, Query(alias="status")] = None,
    priority: Annotated[TaskPriority | None, Query()] = None,
    tag: Annotated[str | None, Query(min_length=1, max_length=30)] = None,
    search: Annotated[
        str | None,
        Query(
            min_length=1,
            max_length=100,
            description="Case-insensitive match in title or description.",
        ),
    ] = None,
    is_archived: Annotated[bool | None, Query()] = None,
    due_after: Annotated[
        datetime | None,
        Query(description="ISO-8601 lower bound for due_date."),
    ] = None,
    due_before: Annotated[
        datetime | None,
        Query(description="ISO-8601 upper bound for due_date."),
    ] = None,
    sort_by: Annotated[TaskSortField, Query()] = TaskSortField.CREATED_AT,
    sort_order: Annotated[SortOrder, Query()] = SortOrder.DESC,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=settings.max_page_size)] = settings.default_page_size,
) -> PaginatedResponse[TaskResponse]:
    return await service.list_tasks(
        owner_id=current_user["_id"],
        status=status_filter,
        priority=priority,
        tag=tag,
        search=search,
        is_archived=is_archived,
        due_before=due_before,
        due_after=due_after,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{task_id}",
    response_model=TaskResponse,
    status_code=status.HTTP_200_OK,
    summary="Get a single task by ID",
    responses={
        status.HTTP_400_BAD_REQUEST: {
            "model": ErrorResponse,
            "description": "Invalid ObjectId format.",
        },
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse, "description": "Task not found."},
    },
)
async def get_task(
    task_id: TaskIdDep,
    current_user: CurrentUserDep,
    service: TaskServiceDep,
) -> TaskResponse:
    return await service.get_task(task_id, current_user["_id"])


@router.put(
    "/{task_id}",
    response_model=TaskResponse,
    status_code=status.HTTP_200_OK,
    summary="Replace a task (full update)",
    description="Replaces all mutable fields of an existing task owned by the authenticated user.",
    responses={
        status.HTTP_400_BAD_REQUEST: {
            "model": ErrorResponse,
            "description": "Invalid ObjectId format.",
        },
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse, "description": "Task not found."},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {
            "model": ErrorResponse,
            "description": "Validation error.",
        },
    },
)
async def replace_task(
    task_id: TaskIdDep,
    payload: TaskReplace,
    current_user: CurrentUserDep,
    service: TaskServiceDep,
) -> TaskResponse:
    return await service.replace_task(task_id, current_user["_id"], payload)


@router.patch(
    "/{task_id}",
    response_model=TaskResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a task (partial update)",
    description=(
        "Updates one or more fields of an existing task. "
        "Send `null` for `description` or `due_date` to clear them."
    ),
    responses={
        status.HTTP_400_BAD_REQUEST: {
            "model": ErrorResponse,
            "description": "Invalid ObjectId format.",
        },
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse, "description": "Task not found."},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {
            "model": ErrorResponse,
            "description": "Validation error.",
        },
    },
)
async def update_task(
    task_id: TaskIdDep,
    payload: TaskUpdate,
    current_user: CurrentUserDep,
    service: TaskServiceDep,
) -> TaskResponse:
    return await service.update_task(task_id, current_user["_id"], payload)


@router.patch(
    "/{task_id}/status",
    response_model=TaskResponse,
    status_code=status.HTTP_200_OK,
    summary="Update task status",
    description=(
        "Quick endpoint to transition a task's status (automatically maintains `completed_at`)."
    ),
    responses={
        status.HTTP_400_BAD_REQUEST: {
            "model": ErrorResponse,
            "description": "Invalid ObjectId format.",
        },
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse, "description": "Task not found."},
    },
)
async def update_task_status(
    task_id: TaskIdDep,
    payload: TaskStatusUpdate,
    current_user: CurrentUserDep,
    service: TaskServiceDep,
) -> TaskResponse:
    return await service.update_task_status(task_id, current_user["_id"], payload.status)


@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a task",
    description="Permanently deletes a task owned by the authenticated user.",
    responses={
        status.HTTP_400_BAD_REQUEST: {
            "model": ErrorResponse,
            "description": "Invalid ObjectId format.",
        },
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse, "description": "Task not found."},
    },
)
async def delete_task(
    task_id: TaskIdDep,
    current_user: CurrentUserDep,
    service: TaskServiceDep,
) -> None:
    await service.delete_task(task_id, current_user["_id"])
