"""Authentication and account management service."""

import re
from pathlib import Path
from typing import Any
from uuid import uuid4

from bson import ObjectId
from fastapi import UploadFile
from pymongo.errors import DuplicateKeyError

from app.core.config import get_settings
from app.core.exceptions import (
    BadRequestException,
    ConflictException,
    ForbiddenException,
    NotFoundException,
    UnauthorizedException,
)
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.repositories.user_repo import UserRepository
from app.schemas.auth import (
    AuthResponse,
    ChangePasswordRequest,
    SignupRequest,
    TokenResponse,
    UserResponse,
)

ALLOWED_AVATAR_TYPES: dict[str, tuple[str, str]] = {
    "image/jpeg": ("jpg", "image/jpeg"),
    "image/png": ("png", "image/png"),
    "image/webp": ("webp", "image/webp"),
}
EXT_TO_MEDIA_TYPE: dict[str, str] = {
    "jpg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
}
AVATAR_FILENAME_RE = re.compile(r"^[a-f0-9]{24}_[a-f0-9]{32}\.(jpg|png|webp)$")


def _detect_image_extension(data: bytes) -> str | None:
    """Inspect magic bytes to confirm actual image format (ignores spoofed headers)."""
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def _get_upload_dir() -> Path:
    directory = Path(get_settings().upload_dir).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _remove_avatar_file(filename: str | None) -> None:
    if not filename or not AVATAR_FILENAME_RE.match(filename):
        return
    upload_dir = _get_upload_dir()
    candidate = (upload_dir / filename).resolve()
    if candidate.parent == upload_dir and candidate.is_file():
        candidate.unlink(missing_ok=True)


def resolve_avatar_file(filename: str) -> tuple[Path, str]:
    """Validate an avatar filename strictly and return (path, media_type)."""
    if not AVATAR_FILENAME_RE.match(filename):
        raise BadRequestException("Invalid avatar filename.")
    upload_dir = _get_upload_dir()
    candidate = (upload_dir / filename).resolve()
    if candidate.parent != upload_dir or not candidate.is_file():
        raise NotFoundException("Avatar not found.")
    ext = candidate.suffix.lstrip(".").lower()
    return candidate, EXT_TO_MEDIA_TYPE[ext]


def serialize_user(doc: dict[str, Any]) -> UserResponse:
    """Map a MongoDB user document to a public UserResponse schema."""
    return UserResponse(
        id=str(doc["_id"]),
        full_name=doc["full_name"],
        email=doc["email"],
        is_active=bool(doc.get("is_active", True)),
        avatar_url=doc.get("avatar_url"),
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
    )


def _issue_token_pair(user_id: str, email: str) -> tuple[str, str, int]:
    access_token, expires_in = create_access_token(
        subject=user_id,
        extra_claims={"email": email},
    )
    refresh_token, _ = create_refresh_token(subject=user_id)
    return access_token, refresh_token, expires_in


class AuthService:
    """Handles signup, login, token refresh, and password updates."""

    def __init__(self, user_repo: UserRepository) -> None:
        self.user_repo = user_repo

    async def signup(self, payload: SignupRequest) -> AuthResponse:
        existing = await self.user_repo.get_by_email(payload.email)
        if existing is not None:
            raise ConflictException("An account with this email address already exists.")

        password_hash = hash_password(payload.password)
        try:
            user_doc = await self.user_repo.create(
                full_name=payload.full_name,
                email=payload.email,
                password_hash=password_hash,
            )
        except DuplicateKeyError as exc:
            raise ConflictException("An account with this email address already exists.") from exc

        user = serialize_user(user_doc)
        access_token, refresh_token, expires_in = _issue_token_pair(user.id, user.email)
        return AuthResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=expires_in,
            user=user,
        )

    async def _authenticate_user(self, email: str, password: str) -> dict[str, Any]:
        user_doc = await self.user_repo.get_by_email(email)
        if user_doc is None or not verify_password(password, user_doc.get("password_hash", "")):
            raise UnauthorizedException("Invalid email or password.")
        if not user_doc.get("is_active", True):
            raise ForbiddenException("This account has been deactivated.")
        return user_doc

    async def login(self, email: str, password: str) -> AuthResponse:
        user_doc = await self._authenticate_user(email, password)
        user = serialize_user(user_doc)
        access_token, refresh_token, expires_in = _issue_token_pair(user.id, user.email)
        return AuthResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=expires_in,
            user=user,
        )

    async def login_oauth2(self, username: str, password: str) -> TokenResponse:
        user_doc = await self._authenticate_user(username, password)
        user_id = str(user_doc["_id"])
        access_token, refresh_token, expires_in = _issue_token_pair(user_id, user_doc["email"])
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=expires_in,
        )

    async def refresh_tokens(self, refresh_token: str) -> TokenResponse:
        payload = decode_token(refresh_token, expected_type="refresh")
        subject = str(payload["sub"])
        if not ObjectId.is_valid(subject):
            raise UnauthorizedException("Invalid token subject.")

        user_doc = await self.user_repo.get_by_id(ObjectId(subject))
        if user_doc is None:
            raise UnauthorizedException("User account no longer exists.")
        if not user_doc.get("is_active", True):
            raise ForbiddenException("This account has been deactivated.")

        access_token, new_refresh_token, expires_in = _issue_token_pair(
            str(user_doc["_id"]), user_doc["email"]
        )
        return TokenResponse(
            access_token=access_token,
            refresh_token=new_refresh_token,
            token_type="bearer",
            expires_in=expires_in,
        )

    async def change_password(
        self,
        current_user: dict[str, Any],
        payload: ChangePasswordRequest,
    ) -> None:
        if not verify_password(payload.current_password, current_user.get("password_hash", "")):
            raise UnauthorizedException("Current password is incorrect.")
        try:
            payload.validate_not_same()
        except ValueError as exc:
            raise BadRequestException(str(exc)) from exc

        new_hash = hash_password(payload.new_password)
        await self.user_repo.update_password(current_user["_id"], new_hash)

    async def upload_avatar(self, current_user: dict[str, Any], file: UploadFile) -> UserResponse:
        settings = get_settings()
        content_type = (file.content_type or "").lower().strip()
        if content_type not in ALLOWED_AVATAR_TYPES:
            raise BadRequestException("Only JPEG, PNG, and WebP images are allowed.")

        max_bytes = settings.max_avatar_size_mb * 1024 * 1024
        data = await file.read(max_bytes + 1)
        if not data:
            raise BadRequestException("Uploaded image file is empty.")
        if len(data) > max_bytes:
            raise BadRequestException(
                f"Image exceeds the maximum allowed size of {settings.max_avatar_size_mb} MB."
            )

        detected_ext = _detect_image_extension(data)
        expected_ext, _ = ALLOWED_AVATAR_TYPES[content_type]
        if detected_ext is None or detected_ext != expected_ext:
            raise BadRequestException(
                "Invalid image content. File must be a valid JPEG, PNG, or WebP image."
            )

        filename = f"{current_user['_id']}_{uuid4().hex}.{detected_ext}"
        upload_dir = _get_upload_dir()
        target_path = upload_dir / filename
        target_path.write_bytes(data)

        avatar_url = f"{settings.api_v1_prefix}/auth/avatars/{filename}"
        updated = await self.user_repo.update_avatar(current_user["_id"], avatar_url, filename)
        if updated is None:
            target_path.unlink(missing_ok=True)
            raise NotFoundException("User account no longer exists.")

        # Remove previous avatar only after the DB update succeeds
        _remove_avatar_file(current_user.get("avatar_filename"))
        return serialize_user(updated)

    async def delete_avatar(self, current_user: dict[str, Any]) -> UserResponse:
        old_filename = current_user.get("avatar_filename")
        updated = await self.user_repo.update_avatar(current_user["_id"], None, None)
        if updated is None:
            raise NotFoundException("User account no longer exists.")
        _remove_avatar_file(old_filename)
        return serialize_user(updated)
