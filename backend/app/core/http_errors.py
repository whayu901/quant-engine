"""Map domain exceptions (app/core/exceptions.py) to HTTP responses.

Services (the ViewModel layer) raise domain exceptions and never import FastAPI.
Routers (the View layer) stay thin; this handler is the single place where a
domain error becomes an HTTP status. Body shape matches FastAPI's default
`{"detail": ...}` so existing clients keep working.
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .exceptions import (
    DomainException,
    AuthenticationException,
    AuthorizationException,
    ValidationException,
    ResourceNotFoundException,
    ResourceAlreadyExistsException,
    ConflictException,
    PayloadTooLargeException,
    BusinessRuleViolationException,
    InvalidStateException,
    QuotaExceededException,
    ExternalServiceException,
    RateLimitException,
)

# Order matters: subclasses before their parents.
_STATUS: list[tuple[type[DomainException], int]] = [
    (ResourceNotFoundException, 404),
    (AuthenticationException, 401),
    (AuthorizationException, 403),
    (ValidationException, 422),
    (ResourceAlreadyExistsException, 409),
    (ConflictException, 409),
    (PayloadTooLargeException, 413),
    (InvalidStateException, 409),
    (QuotaExceededException, 429),
    (RateLimitException, 429),
    (ExternalServiceException, 502),
    (BusinessRuleViolationException, 400),
]


def status_for(exc: DomainException) -> int:
    for cls, code in _STATUS:
        if isinstance(exc, cls):
            return code
    return 400


async def _handle(_: Request, exc: DomainException) -> JSONResponse:
    # Field-level errors (auth forms) keep the `{"message", "field"}` detail shape
    # the frontend already reads; everything else uses a plain string detail.
    field = exc.details.get("field") if exc.details else None
    detail = {"message": exc.message, "field": field} if field else exc.message
    return JSONResponse(status_code=status_for(exc),
                        content={"detail": detail, "code": exc.code})


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainException, _handle)
