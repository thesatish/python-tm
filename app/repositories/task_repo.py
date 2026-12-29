"""Async MongoDB data access for the tasks collection."""

import re
from datetime import UTC, datetime
from typing import Any

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING, ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase

from app.core.database import TASKS_COLLECTION
from app.schemas.task import SortOrder, TaskPriority, TaskSortField, TaskStatus

PRIORITY_RANK_EXPR: dict[str, Any] = {
    "$switch": {
        "branches": [
            {"case": {"$eq": ["$priority", TaskPriority.URGENT.value]}, "then": 4},
            {"case": {"$eq": ["$priority", TaskPriority.HIGH.value]}, "then": 3},
            {"case": {"$eq": ["$priority", TaskPriority.MEDIUM.value]}, "then": 2},
            {"case": {"$eq": ["$priority", TaskPriority.LOW.value]}, "then": 1},
        ],
        "default": 0,
    }
}


class TaskRepository:
    """Encapsulates all MongoDB queries for task documents, strictly scoped by owner_id."""

    def __init__(self, db: AsyncDatabase) -> None:
        self.collection = db[TASKS_COLLECTION]

    async def create(self, document: dict[str, Any]) -> dict[str, Any]:
        result = await self.collection.insert_one(document)
        document["_id"] = result.inserted_id
        return document

    async def get_by_id(self, task_id: ObjectId, owner_id: ObjectId) -> dict[str, Any] | None:
        return await self.collection.find_one({"_id": task_id, "owner_id": owner_id})

    async def list_tasks(
        self,
        *,
        owner_id: ObjectId,
        status: TaskStatus | None = None,
        priority: TaskPriority | None = None,
        tag: str | None = None,
        search: str | None = None,
        is_archived: bool | None = None,
        due_before: datetime | None = None,
        due_after: datetime | None = None,
        sort_by: TaskSortField = TaskSortField.CREATED_AT,
        sort_order: SortOrder = SortOrder.DESC,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        query: dict[str, Any] = {"owner_id": owner_id}

        if status is not None:
            query["status"] = status.value
        if priority is not None:
            query["priority"] = priority.value
        if tag is not None:
            query["tags"] = tag.strip().lower()
        if is_archived is not None:
            query["is_archived"] = is_archived
        if search:
            # Escape user input to prevent regex injection and ReDoS attacks
            escaped = re.escape(search.strip())
            query["$or"] = [
                {"title": {"$regex": escaped, "$options": "i"}},
                {"description": {"$regex": escaped, "$options": "i"}},
            ]
        if due_before is not None or due_after is not None:
            due_filter: dict[str, Any] = {}
            if due_after is not None:
                due_filter["$gte"] = due_after
            if due_before is not None:
                due_filter["$lte"] = due_before
            query["due_date"] = due_filter

        direction = ASCENDING if sort_order == SortOrder.ASC else DESCENDING
        skip = (page - 1) * page_size
        total = await self.collection.count_documents(query)

        if sort_by == TaskSortField.PRIORITY:
            pipeline = [
                {"$match": query},
                {"$addFields": {"_priority_rank": PRIORITY_RANK_EXPR}},
                {"$sort": {"_priority_rank": direction, "created_at": DESCENDING}},
                {"$skip": skip},
                {"$limit": page_size},
                {"$project": {"_priority_rank": 0}},
            ]
            cursor = await self.collection.aggregate(pipeline)
            items = [doc async for doc in cursor]
            return items, total

        cursor = (
            self.collection.find(query)
            .sort([(sort_by.value, direction), ("_id", DESCENDING)])
            .skip(skip)
            .limit(page_size)
        )
        items = [doc async for doc in cursor]
        return items, total

    async def update(
        self,
        task_id: ObjectId,
        owner_id: ObjectId,
        updates: dict[str, Any],
    ) -> dict[str, Any] | None:
        return await self.collection.find_one_and_update(
            {"_id": task_id, "owner_id": owner_id},
            {"$set": updates},
            return_document=ReturnDocument.AFTER,
        )

    async def delete(self, task_id: ObjectId, owner_id: ObjectId) -> bool:
        result = await self.collection.delete_one({"_id": task_id, "owner_id": owner_id})
        return result.deleted_count == 1

    async def get_stats(self, owner_id: ObjectId) -> dict[str, Any]:
        now = datetime.now(UTC)
        pipeline = [
            {"$match": {"owner_id": owner_id}},
            {
                "$facet": {
                    "total": [{"$count": "count"}],
                    "archived": [
                        {"$match": {"is_archived": True}},
                        {"$count": "count"},
                    ],
                    "overdue": [
                        {
                            "$match": {
                                "is_archived": False,
                                "due_date": {"$ne": None, "$lt": now},
                                "status": {
                                    "$nin": [TaskStatus.DONE.value, TaskStatus.CANCELLED.value]
                                },
                            }
                        },
                        {"$count": "count"},
                    ],
                    "by_status": [
                        {"$group": {"_id": "$status", "count": {"$sum": 1}}},
                    ],
                    "by_priority": [
                        {"$group": {"_id": "$priority", "count": {"$sum": 1}}},
                    ],
                }
            },
        ]
        cursor = await self.collection.aggregate(pipeline)
        results = [doc async for doc in cursor]
        facet = results[0] if results else {}

        def _count(key: str) -> int:
            entries = facet.get(key) or []
            return int(entries[0]["count"]) if entries else 0

        status_counts = {s: 0 for s in TaskStatus}
        for row in facet.get("by_status") or []:
            if row["_id"] in TaskStatus._value2member_map_:
                status_counts[TaskStatus(row["_id"])] = int(row["count"])

        priority_counts = {p: 0 for p in TaskPriority}
        for row in facet.get("by_priority") or []:
            if row["_id"] in TaskPriority._value2member_map_:
                priority_counts[TaskPriority(row["_id"])] = int(row["count"])

        return {
            "total": _count("total"),
            "archived": _count("archived"),
            "overdue": _count("overdue"),
            "by_status": status_counts,
            "by_priority": priority_counts,
        }
