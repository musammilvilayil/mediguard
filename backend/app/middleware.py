"""Wraps every request: a size limit, and one log line without private data."""

import logging
import time
import traceback
from pathlib import Path

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.errors import error_response, unexpected_error

logger = logging.getLogger("mediguard")


class BodySizeLimit:
    """Refuses oversized requests before any of the body is read or written to disk."""

    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            headers = Headers(scope=scope)
            length = headers.get("content-length")
            if length is None and "transfer-encoding" in headers:
                response = error_response(
                    411, "length_required", "The request must state its size."
                )
                return await response(scope, receive, send)
            if length is not None and int(length) > self.max_bytes:
                response = error_response(
                    413, "file_too_large", "The photo is too large. Use a smaller one."
                )
                return await response(scope, receive, send)
        await self.app(scope, receive, send)


class RequestLog:
    """Logs the route, the answer and the time, such as "GET /api/reports 200 12 ms".

    Not the address, the user, the ids or what was searched for. An unexpected error is also
    answered here, because the server would otherwise log it with its full text, which can
    contain what somebody typed.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        started, status = time.perf_counter(), 0

        async def watch(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, watch)
        except Exception as exc:
            logger.error("Unexpected error in %s: %s", _route(scope), without_text(exc))
            if not status:
                await unexpected_error()(scope, receive, watch)
        # Docker asks for this one every few seconds.
        if status != 200 or _route(scope) != "/api/health":
            milliseconds = (time.perf_counter() - started) * 1000
            logger.info("%s %s %d %.0f ms", scope["method"], _route(scope), status, milliseconds)


def _route(scope: Scope) -> str:
    """ "/api/verifications/{verification_id}", never the id itself."""
    path = getattr(scope.get("route"), "path", None)
    if path is None:
        return "(no such address)"
    # A route does not know the prefix that it was added with.
    return f"/api{path}" if scope["path"].startswith("/api/") else path


def without_text(exc: BaseException) -> str:
    """The kind of error and where it happened, without its message."""
    frames = traceback.extract_tb(exc.__traceback__)[-4:]
    places = " < ".join(f"{Path(f.filename).name}:{f.lineno}" for f in reversed(frames))
    return f"{type(exc).__name__} at {places}"
