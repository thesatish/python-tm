"""Tests for health probes, root metadata, and Swagger/OpenAPI schema."""

import httpx


async def test_root_returns_docs_links(client: httpx.AsyncClient) -> None:
    resp = await client.get("/")
    assert resp.status_code == 200
    body = resp.json()
    assert body["docs"] == "/docs"
    assert body["openapi"] == "/openapi.json"
    assert "X-Request-ID" in resp.headers
    assert resp.headers["X-Content-Type-Options"] == "nosniff"


async def test_liveness_probe(client: httpx.AsyncClient) -> None:
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


async def test_readiness_probe_connected(client: httpx.AsyncClient) -> None:
    resp = await client.get("/health/ready")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"


async def test_swagger_and_openapi_available(client: httpx.AsyncClient) -> None:
    docs_resp = await client.get("/docs")
    assert docs_resp.status_code == 200
    assert "swagger" in docs_resp.text.lower()

    openapi_resp = await client.get("/openapi.json")
    assert openapi_resp.status_code == 200
    schema = openapi_resp.json()
    assert schema["info"]["title"] == "Task Management API"
    assert "/api/v1/auth/signup" in schema["paths"]
    assert "/api/v1/auth/login" in schema["paths"]
    assert "/api/v1/auth/token" in schema["paths"]
    assert "/api/v1/tasks" in schema["paths"]
    assert "OAuth2PasswordBearer" in schema["components"]["securitySchemes"]
