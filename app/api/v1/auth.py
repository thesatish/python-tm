"""Authentication and user account endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile, status
from fastapi.responses import FileResponse
from fastapi.security import OAuth2PasswordRequestForm

from app.api.deps import AuthServiceDep, CurrentUserDep
from app.schemas.auth import (
    AuthResponse,
    ChangePasswordRequest,
    LoginRequest,
    RefreshTokenRequest,
    SignupRequest,
    TokenResponse,
    UserResponse,
)
from app.schemas.common import ErrorResponse, MessageResponse
from app.services.auth_service import resolve_avatar_file, serialize_user

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/signup",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
    description=(
        "Creates a new user in MongoDB with a bcrypt-hashed password and returns "
        "a JWT access/refresh token pair alongside the created user profile."
    ),
    responses={
        status.HTTP_409_CONFLICT: {
            "model": ErrorResponse,
            "description": "Email already registered.",
        },
        status.HTTP_422_UNPROCESSABLE_CONTENT: {
            "model": ErrorResponse,
            "description": "Validation error.",
        },
    },
)
async def signup(payload: SignupRequest, service: AuthServiceDep) -> AuthResponse:
    return await service.signup(payload)


@router.post(
    "/login",
    response_model=AuthResponse,
    status_code=status.HTTP_200_OK,
    summary="Log in with email and password (JSON)",
    description="Authenticates an existing user and issues new JWT access and refresh tokens.",
    responses={
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponse,
            "description": "Invalid credentials.",
        },
        status.HTTP_403_FORBIDDEN: {
            "model": ErrorResponse,
            "description": "Account deactivated.",
        },
    },
)
async def login(payload: LoginRequest, service: AuthServiceDep) -> AuthResponse:
    return await service.login(payload.email, payload.password)


@router.post(
    "/token",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="OAuth2 password flow token endpoint (Swagger Authorize)",
    description=(
        "Standard OAuth2 form-encoded token endpoint used by Swagger UI's **Authorize** button. "
        "Pass your registered email address in the `username` field."
    ),
    responses={
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponse,
            "description": "Invalid credentials.",
        },
        status.HTTP_403_FORBIDDEN: {
            "model": ErrorResponse,
            "description": "Account deactivated.",
        },
    },
)
async def login_for_access_token(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    service: AuthServiceDep,
) -> TokenResponse:
    return await service.login_oauth2(form_data.username.strip().lower(), form_data.password)


@router.post(
    "/refresh",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Refresh access token",
    description="Exchanges a valid refresh JWT for a fresh access/refresh token pair.",
    responses={
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponse,
            "description": "Invalid or expired token.",
        },
    },
)
async def refresh_token(payload: RefreshTokenRequest, service: AuthServiceDep) -> TokenResponse:
    return await service.refresh_tokens(payload.refresh_token)


@router.get(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Get current user profile",
    description="Returns the profile of the currently authenticated user.",
    responses={
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponse,
            "description": "Missing or invalid token.",
        },
    },
)
async def get_me(current_user: CurrentUserDep) -> UserResponse:
    return serialize_user(current_user)


@router.post(
    "/change-password",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Change password",
    description="Verifies the current password and updates it to a new strong password.",
    responses={
        status.HTTP_400_BAD_REQUEST: {
            "model": ErrorResponse,
            "description": "New password matches current.",
        },
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponse,
            "description": "Incorrect current password.",
        },
        status.HTTP_422_UNPROCESSABLE_CONTENT: {
            "model": ErrorResponse,
            "description": "Weak password.",
        },
    },
)
async def change_password(
    payload: ChangePasswordRequest,
    current_user: CurrentUserDep,
    service: AuthServiceDep,
) -> MessageResponse:
    await service.change_password(current_user, payload)
    return MessageResponse(message="Password updated successfully.")


@router.post(
    "/me/avatar",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Upload or replace profile picture",
    description=(
        "Accepts a JPEG, PNG, or WebP image (up to 2 MB by default), verifies its binary "
        "signature, stores it with a random filename, and updates the user's `avatar_url`."
    ),
    responses={
        status.HTTP_400_BAD_REQUEST: {
            "model": ErrorResponse,
            "description": "Unsupported type, invalid image content, or file too large.",
        },
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponse,
            "description": "Missing or invalid token.",
        },
    },
)
async def upload_avatar(
    current_user: CurrentUserDep,
    service: AuthServiceDep,
    file: Annotated[UploadFile, File(description="JPEG, PNG, or WebP image file.")],
) -> UserResponse:
    return await service.upload_avatar(current_user, file)


@router.delete(
    "/me/avatar",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Remove profile picture",
    description="Deletes the current user's uploaded profile picture and resets `avatar_url`.",
    responses={
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponse,
            "description": "Missing or invalid token.",
        },
    },
)
async def delete_avatar(
    current_user: CurrentUserDep,
    service: AuthServiceDep,
) -> UserResponse:
    return await service.delete_avatar(current_user)


@router.get(
    "/avatars/{filename}",
    status_code=status.HTTP_200_OK,
    summary="Fetch a user profile picture",
    description="Serves an uploaded profile picture with strict filename validation.",
    responses={
        status.HTTP_400_BAD_REQUEST: {
            "model": ErrorResponse,
            "description": "Invalid filename format.",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponse,
            "description": "Avatar not found.",
        },
    },
)
async def get_avatar(filename: str) -> FileResponse:
    path, media_type = resolve_avatar_file(filename)
    return FileResponse(
        path,
        media_type=media_type,
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )
