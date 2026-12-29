"""Shared FastAPI dependencies for database access, authentication, and path validation."""

from typing import Annotated, Any

from bson import ObjectId
from fastapi import Depends, Path
from fastapi.security import OAuth2PasswordBearer
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import get_settings
from app.core.database import db_manager
from app.core.exceptions import (
    BadRequestException,
    ForbiddenException,
    UnauthorizedException,
)
from app.core.security import decode_token
from app.repositories.task_repo import TaskRepository
from app.repositories.user_repo import UserRepository
from app.services.auth_service import AuthService
from app.services.task_service import TaskService

settings = get_settings()

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl=f"{settings.api_v1_prefix}/auth/token",
    description="Use your email as `username` and your password to obtain a JWT bearer token.",
)


def get_database() -> AsyncDatabase:
    """Return the active async MongoDB database instance."""
    return db_manager.db


DatabaseDep = Annotated[AsyncDatabase, Depends(get_database)]


def get_user_repo(db: DatabaseDep) -> UserRepository:
    return UserRepository(db)


def get_task_repo(db: DatabaseDep) -> TaskRepository:
    return TaskRepository(db)


def get_auth_service(
    user_repo: Annotated[UserRepository, Depends(get_user_repo)],
) -> AuthService:
    return AuthService(user_repo)


def get_task_service(
    task_repo: Annotated[TaskRepository, Depends(get_task_repo)],
) -> TaskService:
    return TaskService(task_repo)


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    user_repo: Annotated[UserRepository, Depends(get_user_repo)],
) -> dict[str, Any]:
    """Validate Bearer JWT access token and load the active user document from MongoDB."""
    payload = decode_token(token, expected_type="access")
    subject = str(payload["sub"])
    if not ObjectId.is_valid(subject):
        raise UnauthorizedException("Invalid authentication token subject.")

    user = await user_repo.get_by_id(ObjectId(subject))
    if user is None:
        raise UnauthorizedException("User account no longer exists.")
    if not user.get("is_active", True):
        raise ForbiddenException("This account has been deactivated.")
    return user


CurrentUserDep = Annotated[dict[str, Any], Depends(get_current_user)]
AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
TaskServiceDep = Annotated[TaskService, Depends(get_task_service)]


def parse_object_id(
    task_id: str = Path(
        ...,
        description="24-character hexadecimal MongoDB ObjectId of the task.",
        examples=["676f1c2e9a4f8b001234abcd"],
    ),
) -> ObjectId:
    """Validate and convert a path string parameter into a MongoDB ObjectId."""
    if not ObjectId.is_valid(task_id):
        raise BadRequestException(f"Invalid task ID format: '{task_id}'.")
    return ObjectId(task_id)


TaskIdDep = Annotated[ObjectId, Depends(parse_object_id)]
