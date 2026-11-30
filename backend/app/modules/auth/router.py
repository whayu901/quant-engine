"""Auth — View layer: HTTP endpoints only (rate limits live here because they
are an HTTP concern; the rules live in AuthService)."""

from typing import Union

from fastapi import APIRouter, Depends, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.orm import Session

from ... import models, schemas
from ...database import get_db
from ...deps import get_current_user
from .repository import AuthRepository
from .service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])
limiter = Limiter(key_func=get_remote_address)


def auth_service(db: Session = Depends(get_db)) -> AuthService:
    return AuthService(AuthRepository(db))


@router.post("/register", response_model=schemas.AuthResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")  # prevent account-creation abuse
def register(request: Request,
             body: Union[schemas.RegisterRetailIn, schemas.RegisterEnterpriseIn, schemas.RegisterIn],
             svc: AuthService = Depends(auth_service)):
    """Register a retail user, an enterprise org + admin, or the legacy payload."""
    return svc.register(body)


@router.post("/login", response_model=schemas.AuthResponse)
@limiter.limit("10/minute")  # prevent brute force
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(),
          svc: AuthService = Depends(auth_service)):
    """OAuth2 password flow (form fields: username = email, password)."""
    return svc.login(form.username, form.password)


@router.post("/login/json", response_model=schemas.AuthResponse)
@limiter.limit("10/minute")
def login_json(request: Request, body: schemas.LoginIn,
               svc: AuthService = Depends(auth_service)):
    """JSON login for the frontend."""
    return svc.login(body.email, body.password)


@router.get("/me", response_model=schemas.UserOut)
def me(user: models.User = Depends(get_current_user)):
    return user
