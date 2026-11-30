"""Auth — ViewModel layer: registration and login rules.

Returns `AuthResponse` DTOs and raises domain exceptions; the router maps
nothing itself (see app/core/http_errors.py). Errors on a specific form field
carry `details={"field": ...}` so the API keeps its `{"message", "field"}` shape.
"""

from __future__ import annotations

from datetime import datetime
from typing import Union

from ... import models, schemas, security
from ...core.exceptions import (
    AuthenticationException,
    AuthorizationException,
    BusinessRuleViolationException,
    ConflictException,
)
from ...validators import validate_email, validate_password
from .repository import AuthRepository

RegisterBody = Union[schemas.RegisterRetailIn, schemas.RegisterEnterpriseIn, schemas.RegisterIn]

DEFAULT_ROLE = "admin"   # the registering user owns their new org
DEFAULT_PLAN = "free"


class AuthService:
    def __init__(self, repo: AuthRepository):
        self.repo = repo

    # --- helpers -----------------------------------------------------------

    @staticmethod
    def _tokens_for(user: models.User) -> schemas.AuthResponse:
        # TODO(auth): refresh token should get its own (longer) expiry.
        return schemas.AuthResponse(
            access_token=security.create_token(user.id),
            refresh_token=security.create_token(user.id),
            token_type="bearer",
            user=schemas.UserOut(id=user.id, email=user.email, name=user.name,
                                 role=user.role, org_id=user.org_id),
            status="success",
        )

    @staticmethod
    def _registration_fields(body: RegisterBody) -> tuple[str, str, str | None, str]:
        """(email, password, name, org_name) for the three accepted payloads."""
        if isinstance(body, schemas.RegisterRetailIn):
            return body.email, body.password, body.name, f"{body.name}'s Organization"
        if isinstance(body, schemas.RegisterEnterpriseIn):
            return body.admin_email, body.password, body.admin_name, body.organization_name
        return body.email, body.password, None, body.org_name  # legacy RegisterIn

    # --- use cases ---------------------------------------------------------------

    def register(self, body: RegisterBody) -> schemas.AuthResponse:
        email, password, name, org_name = self._registration_fields(body)

        ok, err = validate_email(email)
        if not ok:
            raise BusinessRuleViolationException("email_format", err, {"field": "email"})
        ok, err = validate_password(password)
        if not ok:
            raise BusinessRuleViolationException("password_strength", err, {"field": "password"})
        if self.repo.find_user_by_email(email):
            raise ConflictException("An account with this email already exists", {"field": "email"})

        try:
            org = self.repo.create_org(org_name, DEFAULT_PLAN)
            user = self.repo.create_user(org.id, email, name, security.hash_pw(password), DEFAULT_ROLE)
            self.repo.commit()
            self.repo.refresh(user)
        except Exception:
            self.repo.rollback()
            raise
        return self._tokens_for(user)

    def login(self, email: str, password: str) -> schemas.AuthResponse:
        user = self.repo.find_user_by_email(email)
        if not user or not security.verify_pw(password, user.hashed_password):
            raise AuthenticationException("Invalid email or password", {"field": "credentials"})
        if hasattr(user, "is_active") and not user.is_active:
            raise AuthorizationException("Account is deactivated. Please contact support.",
                                         {"field": "account"})
        if hasattr(user, "last_login"):
            user.last_login = datetime.utcnow()
            self.repo.commit()
        return self._tokens_for(user)
