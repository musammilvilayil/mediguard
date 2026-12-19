"""Refuses oversized requests before any of the body is read or written to disk."""

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from app.errors import error_response


class BodySizeLimit:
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
