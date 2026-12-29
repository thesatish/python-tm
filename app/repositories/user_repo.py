"""Async MongoDB data access for the users collection."""

from datetime import UTC, datetime
from typing import Any

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase

from app.core.database import USERS_COLLECTION


class UserRepository:
    """Encapsulates all MongoDB queries for user documents."""

    def __init__(self, db: AsyncDatabase) -> None:
        self.collection = db[USERS_COLLECTION]

    async def create(self, *, full_name: str, email: str, password_hash: str) -> dict[str, Any]:
        now = datetime.now(UTC)
        document: dict[str, Any] = {
            "full_name": full_name,
            "email": email.lower(),
            "password_hash": password_hash,
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        }
        result = await self.collection.insert_one(document)
        document["_id"] = result.inserted_id
        return document

    async def get_by_email(self, email: str) -> dict[str, Any] | None:
        return await self.collection.find_one({"email": email.lower()})

    async def get_by_id(self, user_id: ObjectId) -> dict[str, Any] | None:
        return await self.collection.find_one({"_id": user_id})

    async def update_password(self, user_id: ObjectId, password_hash: str) -> dict[str, Any] | None:
        return await self.collection.find_one_and_update(
            {"_id": user_id},
            {"$set": {"password_hash": password_hash, "updated_at": datetime.now(UTC)}},
            return_document=ReturnDocument.AFTER,
        )

    async def update_avatar(
        self,
        user_id: ObjectId,
        avatar_url: str | None,
        avatar_filename: str | None,
    ) -> dict[str, Any] | None:
        return await self.collection.find_one_and_update(
            {"_id": user_id},
            {
                "$set": {
                    "avatar_url": avatar_url,
                    "avatar_filename": avatar_filename,
                    "updated_at": datetime.now(UTC),
                }
            },
            return_document=ReturnDocument.AFTER,
        )
