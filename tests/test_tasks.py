"""Tests for Task CRUD endpoints, filtering, sorting, pagination, stats, and isolation."""

from datetime import UTC, datetime, timedelta

import httpx
from bson import ObjectId

from app.core.database import TASKS_COLLECTION, db_manager
from tests.conftest import signup_and_get_headers


def future_iso(days: int = 7) -> str:
    return (datetime.now(UTC) + timedelta(days=days)).isoformat().replace("+00:00", "Z")


async def test_tasks_require_authentication(client: httpx.AsyncClient) -> None:
    resp = await client.get("/api/v1/tasks")
    assert resp.status_code == 401


async def test_full_task_crud_lifecycle(client: httpx.AsyncClient) -> None:
    headers, auth = await signup_and_get_headers(client, email="crud@example.com")

    # CREATE
    create_resp = await client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "title": "  Ship FastAPI service  ",
            "description": "Add Docker and MongoDB indexes",
            "priority": "high",
            "due_date": future_iso(10),
            "tags": ["Backend", "Docker", "backend"],
        },
    )
    assert create_resp.status_code == 201
    task = create_resp.json()
    task_id = task["id"]
    assert task["owner_id"] == auth["user"]["id"]
    assert task["title"] == "Ship FastAPI service"
    assert task["status"] == "todo"
    assert task["tags"] == ["backend", "docker"]
    assert task["is_archived"] is False
    assert task["completed_at"] is None

    # GET single
    get_resp = await client.get(f"/api/v1/tasks/{task_id}", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == task_id

    # Invalid ObjectId returns 400
    bad_id = await client.get("/api/v1/tasks/not-a-valid-id", headers=headers)
    assert bad_id.status_code == 400

    # PATCH partial update & explicit null clear
    patch_resp = await client.patch(
        f"/api/v1/tasks/{task_id}",
        headers=headers,
        json={"title": "Ship FastAPI v1", "description": None},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["title"] == "Ship FastAPI v1"
    assert patch_resp.json()["description"] is None

    # PATCH status to done sets completed_at
    status_resp = await client.patch(
        f"/api/v1/tasks/{task_id}/status",
        headers=headers,
        json={"status": "done"},
    )
    assert status_resp.status_code == 200
    assert status_resp.json()["completed_at"] is not None

    # PATCH status back to in_progress clears completed_at
    reopen_resp = await client.patch(
        f"/api/v1/tasks/{task_id}/status",
        headers=headers,
        json={"status": "in_progress"},
    )
    assert reopen_resp.status_code == 200
    assert reopen_resp.json()["completed_at"] is None

    # PUT full replace
    put_resp = await client.put(
        f"/api/v1/tasks/{task_id}",
        headers=headers,
        json={
            "title": "Replaced task",
            "description": "Fully replaced",
            "status": "done",
            "priority": "urgent",
            "due_date": future_iso(5),
            "tags": ["release"],
            "is_archived": True,
        },
    )
    assert put_resp.status_code == 200
    replaced = put_resp.json()
    assert replaced["title"] == "Replaced task"
    assert replaced["priority"] == "urgent"
    assert replaced["is_archived"] is True
    assert replaced["completed_at"] is not None

    # DELETE
    del_resp = await client.delete(f"/api/v1/tasks/{task_id}", headers=headers)
    assert del_resp.status_code == 204

    # Verify deleted
    missing = await client.get(f"/api/v1/tasks/{task_id}", headers=headers)
    assert missing.status_code == 404


async def test_task_validation_errors(client: httpx.AsyncClient) -> None:
    headers, _ = await signup_and_get_headers(client, email="val@example.com")

    # Past due date rejected on create
    past_due = (datetime.now(UTC) - timedelta(days=1)).isoformat().replace("+00:00", "Z")
    resp = await client.post(
        "/api/v1/tasks",
        headers=headers,
        json={"title": "Past task", "due_date": past_due},
    )
    assert resp.status_code == 422

    # Invalid tag characters
    bad_tag = await client.post(
        "/api/v1/tasks",
        headers=headers,
        json={"title": "Bad tag", "tags": ["invalid tag!"]},
    )
    assert bad_tag.status_code == 422

    # Empty title after whitespace strip
    blank_title = await client.post(
        "/api/v1/tasks",
        headers=headers,
        json={"title": "   "},
    )
    assert blank_title.status_code == 422

    # Unknown field rejected
    extra_field = await client.post(
        "/api/v1/tasks",
        headers=headers,
        json={"title": "Valid title", "unknown_field": 123},
    )
    assert extra_field.status_code == 422

    # Create valid task to test PATCH validations
    created = (
        await client.post("/api/v1/tasks", headers=headers, json={"title": "Patch target"})
    ).json()

    empty_patch = await client.patch(f"/api/v1/tasks/{created['id']}", headers=headers, json={})
    assert empty_patch.status_code == 422

    null_title = await client.patch(
        f"/api/v1/tasks/{created['id']}",
        headers=headers,
        json={"title": None},
    )
    assert null_title.status_code == 422


async def test_user_ownership_isolation(client: httpx.AsyncClient) -> None:
    headers_a, _ = await signup_and_get_headers(client, email="alice@example.com")
    headers_b, _ = await signup_and_get_headers(client, email="bob@example.com")

    task_a = (
        await client.post("/api/v1/tasks", headers=headers_a, json={"title": "Alice secret"})
    ).json()
    task_id = task_a["id"]

    # Bob cannot read, update, or delete Alice's task
    assert (await client.get(f"/api/v1/tasks/{task_id}", headers=headers_b)).status_code == 404
    assert (
        await client.patch(
            f"/api/v1/tasks/{task_id}",
            headers=headers_b,
            json={"title": "Hacked"},
        )
    ).status_code == 404
    assert (await client.delete(f"/api/v1/tasks/{task_id}", headers=headers_b)).status_code == 404


async def test_list_filtering_search_priority_sort_and_pagination(
    client: httpx.AsyncClient,
) -> None:
    headers, _ = await signup_and_get_headers(client, email="list@example.com")

    payloads = [
        {"title": "Low task", "priority": "low", "tags": ["ops"]},
        {"title": "Urgent [auth] fix", "priority": "urgent", "tags": ["security", "ops"]},
        {"title": "Medium task", "priority": "medium", "status": "done", "tags": ["backend"]},
        {"title": "High task", "priority": "high", "status": "in_progress", "tags": ["backend"]},
    ]
    for payload in payloads:
        resp = await client.post("/api/v1/tasks", headers=headers, json=payload)
        assert resp.status_code == 201

    # Priority sort uses domain rank (urgent > high > medium > low), not alphabetical
    sorted_resp = await client.get(
        "/api/v1/tasks?sort_by=priority&sort_order=desc&page=1&page_size=2",
        headers=headers,
    )
    assert sorted_resp.status_code == 200
    data = sorted_resp.json()
    assert [t["priority"] for t in data["items"]] == ["urgent", "high"]
    assert data["meta"]["total"] == 4
    assert data["meta"]["total_pages"] == 2
    assert data["meta"]["has_next"] is True
    assert data["meta"]["has_prev"] is False

    # Search escapes regex metacharacters safely
    search_resp = await client.get("/api/v1/tasks?search=[auth]", headers=headers)
    assert search_resp.status_code == 200
    assert len(search_resp.json()["items"]) == 1
    assert search_resp.json()["items"][0]["title"] == "Urgent [auth] fix"

    # Filter by tag + status
    tag_resp = await client.get("/api/v1/tasks?tag=backend&status=in_progress", headers=headers)
    assert tag_resp.status_code == 200
    assert len(tag_resp.json()["items"]) == 1

    # Invalid date range
    bad_range = await client.get(
        f"/api/v1/tasks?due_after={future_iso(10)}&due_before={future_iso(2)}",
        headers=headers,
    )
    assert bad_range.status_code == 400


async def test_task_stats_aggregation(client: httpx.AsyncClient) -> None:
    headers, auth = await signup_and_get_headers(client, email="stats@example.com")
    owner_oid = ObjectId(auth["user"]["id"])

    await client.post(
        "/api/v1/tasks",
        headers=headers,
        json={"title": "Open high task", "priority": "high", "due_date": future_iso(3)},
    )
    done_task = (
        await client.post(
            "/api/v1/tasks",
            headers=headers,
            json={"title": "Done task", "status": "done", "priority": "low"},
        )
    ).json()
    await client.patch(
        f"/api/v1/tasks/{done_task['id']}",
        headers=headers,
        json={"is_archived": True},
    )

    # Insert one overdue task directly to test overdue counting
    now = datetime.now(UTC)
    await db_manager.db[TASKS_COLLECTION].insert_one(
        {
            "owner_id": owner_oid,
            "title": "Overdue task",
            "description": None,
            "status": "todo",
            "priority": "urgent",
            "due_date": now - timedelta(days=2),
            "tags": [],
            "is_archived": False,
            "completed_at": None,
            "created_at": now,
            "updated_at": now,
        }
    )

    resp = await client.get("/api/v1/tasks/stats", headers=headers)
    assert resp.status_code == 200
    stats = resp.json()
    assert stats["total"] == 3
    assert stats["archived"] == 1
    assert stats["overdue"] == 1
    assert stats["by_status"]["todo"] == 2
    assert stats["by_status"]["done"] == 1
    assert stats["by_priority"]["urgent"] == 1
    assert stats["by_priority"]["high"] == 1
    assert stats["by_priority"]["low"] == 1
