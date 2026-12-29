"""Authentication and user account schemas with strict validation."""

import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

PASSWORD_UPPER_RE = re.compile(r"[A-Z]")
PASSWORD_LOWER_RE = re.compile(r"[a-z]")
PASSWORD_DIGIT_RE = re.compile(r"\d")
PASSWORD_SPECIAL_RE = re.compile(r"[!@#$%^&*()_+\-=\[\]{};':\"\\|,.<>/?`~]")
CONTROL_CHAR_RE = re.compile(r"[\x00-\x1f\x7f]")


def validate_strong_password(password: str) -> str:
    """Enforce strong password complexity and bcrypt's 72-byte UTF-8 ceiling."""
    if len(password.encode("utf-8")) > 72:
        raise ValueError("Password must not exceed 72 UTF-8 bytes.")
    if not PASSWORD_UPPER_RE.search(password):
        raise ValueError("Password must contain at least one uppercase letter.")
    if not PASSWORD_LOWER_RE.search(password):
        raise ValueError("Password must contain at least one lowercase letter.")
    if not PASSWORD_DIGIT_RE.search(password):
        raise ValueError("Password must contain at least one digit.")
    if not PASSWORD_SPECIAL_RE.search(password):
        raise ValueError("Password must contain at least one special character.")
    return password


class SignupRequest(BaseModel):
    """Payload to register a new user account."""

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(
        ...,
        min_length=2,
        max_length=100,
        description="User's display or full name (2-100 characters).",
        examples=["Aarav Sharma"],
    )
    email: EmailStr = Field(
        ...,
        max_length=254,
        description="Unique email address (normalized to lowercase).",
        examples=["aarav.sharma@example.com"],
    )
    password: str = Field(
        ...,
        min_length=8,
        max_length=72,
        description=(
            "Password (8-72 chars, must include uppercase, lowercase, digit, "
            "and special character)."
        ),
        examples=["StrongPass!123"],
    )

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must contain at least 2 non-whitespace characters.")
        if CONTROL_CHAR_RE.search(cleaned):
            raise ValueError("Full name must not contain control characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("password")
    @classmethod
    def check_password_strength(cls, value: str) -> str:
        return validate_strong_password(value)


class LoginRequest(BaseModel):
    """JSON payload to authenticate an existing user."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(
        ...,
        max_length=254,
        examples=["aarav.sharma@example.com"],
    )
    password: str = Field(
        ...,
        min_length=1,
        max_length=72,
        examples=["StrongPass!123"],
    )

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class RefreshTokenRequest(BaseModel):
    """Payload to exchange a valid refresh token for a new token pair."""

    model_config = ConfigDict(extra="forbid")

    refresh_token: str = Field(
        ...,
        min_length=10,
        description="Valid JWT refresh token issued during login or signup.",
    )


class ChangePasswordRequest(BaseModel):
    """Payload to change the authenticated user's password."""

    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(..., min_length=1, max_length=72)
    new_password: str = Field(..., min_length=8, max_length=72)

    @field_validator("new_password")
    @classmethod
    def check_new_password_strength(cls, value: str) -> str:
        return validate_strong_password(value)

    def validate_not_same(self) -> None:
        if self.current_password == self.new_password:
            raise ValueError("New password must be different from the current password.")


class UserResponse(BaseModel):
    """Public representation of a user account (never exposes password hash)."""

    id: str = Field(
        ...,
        description="MongoDB ObjectId string.",
        examples=["676f1c2e9a4f8b001234abcd"],
    )
    full_name: str = Field(..., examples=["Aarav Sharma"])
    email: EmailStr = Field(..., examples=["aarav.sharma@example.com"])
    is_active: bool = Field(..., examples=[True])
    avatar_url: str | None = Field(
        default=None,
        description="URL path to the user's uploaded profile picture.",
        examples=["/api/v1/auth/avatars/676f1c2e9a4f8b001234abcd_0123456789abcdef.png"],
    )
    created_at: datetime
    updated_at: datetime


class TokenResponse(BaseModel):
    """OAuth2-compatible token response."""

    access_token: str = Field(..., description="Short-lived JWT access token.")
    refresh_token: str = Field(..., description="Long-lived JWT refresh token.")
    token_type: str = Field(default="bearer", examples=["bearer"])
    expires_in: int = Field(..., description="Access token lifetime in seconds.", examples=[1800])


class AuthResponse(TokenResponse):
    """Authentication response combining issued tokens and the user profile."""

    user: UserResponse
