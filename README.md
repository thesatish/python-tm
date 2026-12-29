# Task Management API (FastAPI + MongoDB)

Production-grade REST API for task management built with **FastAPI**, **MongoDB** (async PyMongo driver), strict **Pydantic v2** validation, **JWT authentication**, and interactive **Swagger / OpenAPI** documentation.

---

## Features

- **Authentication & Authorization**
  - User **Signup** (`POST /api/v1/auth/signup`) with bcrypt password hashing and strong password complexity rules
  - **Login** via JSON (`POST /api/v1/auth/login`) and OAuth2 form (`POST /api/v1/auth/token`) for one-click **Swagger UI Authorize**
  - **JWT Access & Refresh Tokens** (`POST /api/v1/auth/refresh`) with strict claim/type/expiry validation
  - Current user profile (`GET /api/v1/auth/me`) & password change (`POST /api/v1/auth/change-password`)
  - Strict per-user ownership isolation on every task query
- **Full Task CRUD & Analytics**
  - Create (`POST`), List (`GET`), Get (`GET /{id}`), Full Replace (`PUT /{id}`), Partial Update (`PATCH /{id}`), Status Update (`PATCH /{id}/status`), Delete (`DELETE /{id}`)
  - Filtering by `status`, `priority`, `tag`, `is_archived`, `due_after`, `due_before`
  - Case-insensitive search across `title` and `description` (with regex-injection protection)
  - Sorting (`created_at`, `updated_at`, `due_date`, domain-aware `priority` rank, `title`)
  - Pagination metadata (`total`, `page`, `page_size`, `total_pages`, `has_next`, `has_prev`)
  - Aggregated task statistics (`GET /api/v1/tasks/stats`) via MongoDB `$facet` pipeline
  - Automatic `completed_at` timestamp tracking when transitioning to/from `done`
- **Production Readiness**
  - Layered architecture (`api` → `services` → `repositories` → `core`)
  - Async MongoDB pooling with idempotent index creation on startup
  - Strict Pydantic v2 validation (`extra="forbid"`, whitespace trimming, tag normalization, future due-date check on create, ObjectId validation, bcrypt 72-byte safety check)
  - Uniform JSON error envelope with `X-Request-ID` correlation IDs and security headers
  - Health (`/health`) and MongoDB readiness (`/health/ready`) probes
  - Multi-stage non-root `Dockerfile` and `docker-compose.yml`
  - Comprehensive `pytest` test suite

---

## Project Structure

```text
fastapicrud/
├── app/
│   ├── main.py              # FastAPI factory, lifespan, middleware, OpenAPI config
│   ├── core/
│   │   ├── config.py        # Pydantic Settings (.env loading & prod safety checks)
│   │   ├── database.py      # AsyncMongoClient lifecycle & index management
│   │   ├── exceptions.py    # Domain exceptions & global JSON error handlers
│   │   ├── logging.py       # Structured logging with request correlation ID
│   │   └── security.py      # bcrypt hashing & JWT access/refresh helpers
│   ├── schemas/
│   │   ├── common.py        # Error envelope, pagination, health schemas
│   │   ├── auth.py          # Signup, login, refresh, password change, user schemas
│   │   └── task.py          # Task CRUD, enums, validation, stats schemas
│   ├── repositories/
│   │   ├── user_repo.py     # MongoDB users collection queries
│   │   └── task_repo.py     # MongoDB tasks collection queries & aggregations
│   ├── services/
│   │   ├── auth_service.py  # Auth business logic
│   │   └── task_service.py  # Task ownership & lifecycle business logic
│   └── api/
│       ├── deps.py          # DB, service, Bearer auth, ObjectId dependencies
│       └── v1/
│           ├── router.py    # v1 router aggregator
│           ├── health.py    # /health & /health/ready
│           ├── auth.py      # /api/v1/auth/*
│           └── tasks.py     # /api/v1/tasks/*
├── tests/
│   ├── conftest.py          # Async test fixtures with isolated MongoDB test DB
│   ├── test_health.py
│   ├── test_auth.py
│   └── test_tasks.py
├── .env.example
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── requirements.txt
└── README.md
```

---

## Quick Start

### Option 1: Run Locally with `uv` (Recommended)

**Prerequisites:** Python 3.11+, MongoDB running locally (e.g., `mongodb://localhost:27017`).

```bash
# 1. Create virtual environment and install dependencies
uv venv --python 3.11
source .venv/bin/activate
uv pip install -r requirements.txt

# 2. Configure environment variables
cp .env.example .env
# Generate a strong JWT secret and update JWT_SECRET_KEY in .env:
python -c "import secrets; print(secrets.token_urlsafe(48))"

# 3. Start MongoDB (macOS Homebrew example)
brew services start mongodb-community
# Or run directly:
# mongod --dbpath ./data/db

# 4. Run the API server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

> Using `pip` instead of `uv`? Run `python3.11 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`.

### Option 2: Run with Docker Compose

```bash
cp .env.example .env
# Optionally export a strong JWT_SECRET_KEY before running in production
docker compose up --build
```

The API will be available at `http://localhost:8000` and MongoDB at `localhost:27017`.

---

## Angular Frontend Client (`frontend/`)

An Angular 21 standalone + signals client is included in [`frontend/`](frontend/) with login, signup (live password strength checklist), JWT auto-refresh interceptor, protected task dashboard (CRUD, stats, filtering, search, sorting, pagination, archive/restore, delete confirmation), and account/password settings.

```bash
# In a second terminal while FastAPI is running on http://localhost:8000:
cd frontend
npm install   # (already installed if run during setup)
npm start
```

Open [http://localhost:4200](http://localhost:4200). Local dev requests to `/api/*` are proxied to `http://localhost:8000` via `frontend/proxy.conf.json`, and `http://localhost:4200` is also allowed in `CORS_ORIGINS`.

---

## Swagger & OpenAPI Documentation

Once the server is running:

- **Swagger UI:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **ReDoc:** [http://localhost:8000/redoc](http://localhost:8000/redoc)
- **OpenAPI JSON:** [http://localhost:8000/openapi.json](http://localhost:8000/openapi.json)

### Authenticating inside Swagger UI

1. Open `/docs` and execute **`POST /api/v1/auth/signup`** to create an account.
2. Click the green **Authorize** button at the top right.
3. Enter your **email address** in the `username` field and your **password** in the `password` field, then click **Authorize**.
4. Swagger stores your bearer token and automatically sends it with all `/api/v1/tasks/*` and `/api/v1/auth/me` requests.

---

## API Endpoints Overview

### Health
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `GET` | `/health` | Public | Liveness probe |
| `GET` | `/health/ready` | Public | Readiness probe (pings MongoDB) |

### Authentication (`/api/v1/auth`)
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `POST` | `/api/v1/auth/signup` | Public | Register a new user & return tokens |
| `POST` | `/api/v1/auth/login` | Public | Login with JSON email + password |
| `POST` | `/api/v1/auth/token` | Public | OAuth2 form login (Swagger Authorize) |
| `POST` | `/api/v1/auth/refresh` | Public | Rotate tokens using a refresh JWT |
| `GET` | `/api/v1/auth/me` | Bearer | Get current user profile |
| `POST` | `/api/v1/auth/me/avatar` | Bearer | Upload/replace profile picture (JPEG/PNG/WebP, max 2 MB) |
| `DELETE` | `/api/v1/auth/me/avatar` | Bearer | Remove current user's profile picture |
| `GET` | `/api/v1/auth/avatars/{filename}` | Public | Fetch uploaded profile picture |
| `POST` | `/api/v1/auth/change-password` | Bearer | Update account password |

### Tasks (`/api/v1/tasks`)
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `POST` | `/api/v1/tasks` | Bearer | Create a task |
| `GET` | `/api/v1/tasks` | Bearer | List tasks (filter, search, sort, paginate) |
| `GET` | `/api/v1/tasks/stats` | Bearer | Aggregated task metrics |
| `GET` | `/api/v1/tasks/{task_id}` | Bearer | Get a task by ObjectId |
| `PUT` | `/api/v1/tasks/{task_id}` | Bearer | Replace a task completely |
| `PATCH` | `/api/v1/tasks/{task_id}` | Bearer | Partially update a task |
| `PATCH` | `/api/v1/tasks/{task_id}/status` | Bearer | Update only task status |
| `DELETE` | `/api/v1/tasks/{task_id}` | Bearer | Permanently delete a task |

---

## Validation Rules Summary

| Field | Rules |
|-------|-------|
| `full_name` | 2–100 chars, stripped, non-blank, no control characters |
| `email` | Valid email format, max 254 chars, normalized lowercase, unique index in MongoDB |
| `password` | 8–72 chars (max 72 UTF-8 bytes), requires uppercase, lowercase, digit, and special character |
| `title` | 1–150 chars, stripped, non-empty |
| `description` | Optional, max 5000 chars (`""` normalized to `null`) |
| `status` | Enum: `todo`, `in_progress`, `done`, `cancelled` |
| `priority` | Enum: `low`, `medium`, `high`, `urgent` |
| `due_date` | ISO-8601 datetime (normalized to UTC); must be in the future on `POST` create |
| `tags` | Max 10 unique lowercase tags, 1–30 chars matching `^[a-z0-9][a-z0-9_-]{0,29}$` |
| `task_id` | Valid 24-hex MongoDB ObjectId |
| All request bodies | `extra="forbid"` rejects unknown/unexpected fields with HTTP `422` |

---

## Example `curl` Workflow

```bash
# 1. Signup
curl -s -X POST http://localhost:8000/api/v1/auth/signup \
  -H "Content-Type: application/json" \
  -d '{
    "full_name": "Aarav Sharma",
    "email": "aarav@example.com",
    "password": "StrongPass!123"
  }'

# 2. Login and save access token
TOKEN=$(curl -s -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "aarav@example.com", "password": "StrongPass!123"}' \
  | python -c "import sys, json; print(json.load(sys.stdin)['access_token'])")

# 3. Create a task
curl -s -X POST http://localhost:8000/api/v1/tasks \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Deploy API to production",
    "description": "Configure MongoDB Atlas URI and strong JWT secret.",
    "priority": "high",
    "due_date": "2027-06-01T12:00:00Z",
    "tags": ["DevOps", "Backend"]
  }'

# 4. List tasks with filters, search, sorting, and pagination
curl -s "http://localhost:8000/api/v1/tasks?priority=high&search=deploy&sort_by=priority&sort_order=desc&page=1&page_size=10" \
  -H "Authorization: Bearer $TOKEN"

# 5. Get task stats
curl -s http://localhost:8000/api/v1/tasks/stats \
  -H "Authorization: Bearer $TOKEN"
```

---

## Error Response Format

All error responses share one predictable JSON structure:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Request validation failed.",
    "details": [
      {
        "field": "password",
        "message": "Value error, Password must contain at least one uppercase letter.",
        "type": "value_error"
      }
    ],
    "request_id": "d3b07384-d113-4ec6-aa6d-7b9d6c1e2f3a"
  }
}
```

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `APP_NAME` | `Task Management API` | API title shown in Swagger |
| `ENVIRONMENT` | `development` | `development`, `staging`, `production`, or `test` |
| `DEBUG` | `false` | Must be `false` when `ENVIRONMENT=production` |
| `MONGODB_URI` | `mongodb://localhost:27017` | MongoDB URI (`mongodb://` or `mongodb+srv://`) |
| `MONGODB_DB_NAME` | `task_management_db` | Database name |
| `JWT_SECRET_KEY` | dev placeholder | Minimum 32 chars; placeholder blocked in `production` |
| `JWT_ALGORITHM` | `HS256` | `HS256`, `HS384`, or `HS512` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | Access token TTL |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | Refresh token TTL |
| `BCRYPT_ROUNDS` | `12` | bcrypt cost factor (4–16) |
| `CORS_ORIGINS` | localhost origins | JSON array or comma-separated list |
| `DEFAULT_PAGE_SIZE` / `MAX_PAGE_SIZE` | `20` / `100` | Pagination limits |

---

## Running Tests & Linting

Tests run against an isolated MongoDB database (`task_management_test_db`) that is cleaned up after each test:

```bash
# Ensure MongoDB is running locally, then:
pytest -v

# Lint check
ruff check app tests
```

## Production Checklist

- Set `ENVIRONMENT=production` and `DEBUG=false`.
- Set a strong random `JWT_SECRET_KEY` (48+ bytes via `secrets.token_urlsafe(48)`).
- Restrict `CORS_ORIGINS` to your actual frontend domains.
- Enable TLS/HTTPS at your reverse proxy (Nginx, Caddy, Cloudflare, AWS ALB).
- Use MongoDB Atlas or a secured replica set with authentication and automated backups.
- Add rate limiting at the edge/gateway (e.g., Nginx, API Gateway, or Redis-backed limiter) on `/auth/*` endpoints.
