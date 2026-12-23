import logging
import os

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from supabase import AuthApiError, create_client

router = APIRouter(prefix="/auth", tags=["Authentication"])
bearer = HTTPBearer(auto_error=False)
logger = logging.getLogger(__name__)


class LoginRequest(BaseModel):
    email: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=1024)


def auth_client():
    url = os.getenv("SUPABASE_URL", "").strip()
    key = os.getenv("SUPABASE_PUBLISHABLE_KEY", "").strip()
    if not url or not key:
        raise HTTPException(503, "Authentication is not configured.")
    return create_client(url, key).auth


def unauthorized():
    return HTTPException(401, "Authentication required.", headers={"WWW-Authenticate": "Bearer"})


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if credentials is None:
        raise unauthorized()
    try:
        result = auth_client().get_user(credentials.credentials)
    except AuthApiError as error:
        if error.status in (400, 401, 403):
            raise unauthorized() from None
        logger.warning("Authentication provider error (%s)", error.status)
        raise HTTPException(503, "Authentication service unavailable.") from None
    except HTTPException:
        raise
    except Exception as error:
        logger.warning("Authentication provider failed (%s)", type(error).__name__)
        raise HTTPException(503, "Authentication service unavailable.") from None

    if not result or not result.user:
        raise unauthorized()
    return str(result.user.id)


def is_admin(user_id: str) -> bool:
    admin_ids = os.getenv("AICHAT_ADMIN_USER_IDS", "").split(",")
    return user_id in {entry.strip() for entry in admin_ids if entry.strip()}


def require_admin(user_id: str = Depends(current_user)):
    if not is_admin(user_id):
        raise HTTPException(403, "Administrator access required.")


@router.post("/login")
def login(body: LoginRequest, response: Response):
    try:
        result = auth_client().sign_in_with_password(
            {"email": body.email.strip(), "password": body.password}
        )
    except AuthApiError as error:
        if error.status in (400, 401, 403):
            raise unauthorized() from None
        if error.status == 429:
            raise HTTPException(429, "Too many sign-in attempts.") from None
        logger.warning("Sign-in provider error (%s)", error.status)
        raise HTTPException(503, "Authentication service unavailable.") from None
    except HTTPException:
        raise
    except Exception as error:
        logger.warning("Sign-in provider failed (%s)", type(error).__name__)
        raise HTTPException(503, "Authentication service unavailable.") from None

    if not result.session or not result.user:
        raise unauthorized()
    response.headers["Cache-Control"] = "no-store"
    return {"access_token": result.session.access_token, "is_admin": is_admin(str(result.user.id))}
