"""One error shape for the whole API: {"detail", "code", "retryable"}."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from starlette.exceptions import HTTPException

logger = logging.getLogger("mediguard")


class ApiError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        detail: str,
        *,
        retryable: bool = False,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.code = code
        self.detail = detail
        self.retryable = retryable
        self.headers = headers


def error_response(
    status_code: int, code: str, detail: str, *, retryable: bool = False, headers=None, **extra
) -> JSONResponse:
    body = {"detail": detail, "code": code, "retryable": retryable, **extra}
    return JSONResponse(body, status_code=status_code, headers=headers)


async def _api_error(_request: Request, exc: ApiError) -> JSONResponse:
    return error_response(
        exc.status_code, exc.code, exc.detail, retryable=exc.retryable, headers=exc.headers
    )


async def _http_error(_request: Request, exc: HTTPException) -> JSONResponse:
    return error_response(
        exc.status_code, f"http_{exc.status_code}", str(exc.detail), headers=exc.headers
    )


async def _validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
    # Pydantic's own error list repeats the submitted values, which would send
    # passwords back in the response. Return only where and why.
    fields = [
        {"field": ".".join(str(part) for part in error["loc"][1:]), "message": error["msg"]}
        for error in exc.errors()
    ]
    return error_response(
        422, "invalid_input", "Some of the information sent is not valid.", fields=fields
    )


async def _database_error(request: Request, exc: Exception) -> JSONResponse:
    # The exception text can contain query values, so only its type is logged.
    logger.error("Database unavailable on %s: %s", request.url.path, type(exc).__name__)
    return error_response(
        503,
        "database_unavailable",
        "The service could not reach its database. Nothing was verified. Try again in a moment.",
        retryable=True,
    )


async def _unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unexpected %s on %s", type(exc).__name__, request.url.path)
    return error_response(
        500,
        "internal_error",
        "Something went wrong on our side. Nothing was verified. Try again in a moment.",
        retryable=True,
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, _api_error)
    app.add_exception_handler(HTTPException, _http_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    for database_error in (OperationalError, InterfaceError, PoolTimeoutError):
        app.add_exception_handler(database_error, _database_error)
    app.add_exception_handler(Exception, _unexpected_error)
