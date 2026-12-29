"""Async MongoDB connection lifecycle management using PyMongo AsyncMongoClient."""

import logging

from pymongo import ASCENDING, DESCENDING, AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import PyMongoError

from app.core.config import Settings

logger = logging.getLogger(__name__)

USERS_COLLECTION = "users"
TASKS_COLLECTION = "tasks"


class MongoDatabaseManager:
    """Manages a shared AsyncMongoClient and database handle across the app lifecycle."""

    def __init__(self) -> None:
        self._client: AsyncMongoClient | None = None
        self._db: AsyncDatabase | None = None

    @property
    def client(self) -> AsyncMongoClient:
        if self._client is None:
            raise RuntimeError("MongoDB client is not initialized.")
        return self._client

    @property
    def db(self) -> AsyncDatabase:
        if self._db is None:
            raise RuntimeError("MongoDB database is not initialized.")
        return self._db

    async def connect(self, settings: Settings) -> None:
        """Open connection pool, verify connectivity, and ensure required indexes exist."""
        self._client = AsyncMongoClient(
            settings.mongodb_uri,
            minPoolSize=settings.mongodb_min_pool_size,
            maxPoolSize=settings.mongodb_max_pool_size,
            serverSelectionTimeoutMS=settings.mongodb_timeout_ms,
            connectTimeoutMS=settings.mongodb_timeout_ms,
            tz_aware=True,
        )
        self._db = self._client[settings.mongodb_db_name]

        await self.ping()
        await self.ensure_indexes()
        logger.info("Connected to MongoDB database '%s'.", settings.mongodb_db_name)

    async def close(self) -> None:
        """Close the MongoDB client pool gracefully."""
        if self._client is not None:
            await self._client.close()
            self._client = None
            self._db = None
            logger.info("MongoDB connection closed.")

    async def ping(self) -> bool:
        """Verify MongoDB server reachability."""
        try:
            await self.client.admin.command("ping")
            return True
        except PyMongoError:
            logger.exception("MongoDB ping failed.")
            raise

    async def ensure_indexes(self) -> None:
        """Create indexes idempotently for optimal query speed and uniqueness constraints."""
        users = self.db[USERS_COLLECTION]
        await users.create_index([("email", ASCENDING)], unique=True, name="uniq_users_email")
        await users.create_index([("created_at", DESCENDING)], name="idx_users_created_at")

        tasks = self.db[TASKS_COLLECTION]
        await tasks.create_index(
            [("owner_id", ASCENDING), ("created_at", DESCENDING)],
            name="idx_tasks_owner_created",
        )
        await tasks.create_index(
            [("owner_id", ASCENDING), ("status", ASCENDING), ("priority", ASCENDING)],
            name="idx_tasks_owner_status_priority",
        )
        await tasks.create_index(
            [("owner_id", ASCENDING), ("due_date", ASCENDING)],
            name="idx_tasks_owner_due_date",
        )
        await tasks.create_index(
            [("owner_id", ASCENDING), ("is_archived", ASCENDING)],
            name="idx_tasks_owner_archived",
        )


db_manager = MongoDatabaseManager()
