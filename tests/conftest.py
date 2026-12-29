"""Pytest fixtures backed by an isolated MongoDB test database."""

import os
from collections.abc import AsyncIterator

# Set test environment defaults before importing application modules
os.environ["ENVIRONMENT"] = "test"
os.environ["DEBUG"] = "false"
os.environ["BCRYPT_ROUNDS"] = "4"
os.environ["UPLOAD_DIR"] = "/tmp/fastapicrud_test_uploads"
os.environ["MONGODB_DB_NAME"] = os.getenv("MONGODB_TEST_DB_NAME", "task_management_test_db")
os.environ["MONGODB_URI"] = os.getenv("MONGODB_TEST_URI", "mongodb://localhost:27017")
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-automated-pytest-suite-1234567890"

import httpx
import pytest_asyncio

from app.core.config import get_settings
from app.core.database import TASKS_COLLECTION, USERS_COLLECTION, db_manager
from app.main import create_app


@pytest_asyncio.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    """Provide an AsyncClient wired to a fresh FastAPI app and clean MongoDB test DB."""
    get_settings.cache_clear()
    settings = get_settings()
    app = create_app()

    await db_manager.connect(settings)
    await db_manager.db[TASKS_COLLECTION].delete_many({})
    await db_manager.db[USERS_COLLECTION].delete_many({})

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac

    await db_manager.db[TASKS_COLLECTION].delete_many({})
    await db_manager.db[USERS_COLLECTION].delete_many({})
    await db_manager.close()


async def signup_and_get_headers(
    client: httpx.AsyncClient,
    *,
    full_name: str = "Aarav Sharma",
    email: str = "aarav@example.com",
    password: str = "StrongPass!123",
) -> tuple[dict[str, str], dict]:
    """Helper to register a user and return (auth_headers, response_json)."""
    resp = await client.post(
        "/api/v1/auth/signup",
        json={"full_name": full_name, "email": email, "password": password},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data
