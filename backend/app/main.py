from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.errors import register_error_handlers
from app.middleware import BodySizeLimit
from app.routes import admin, auth, health, verifications


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="MediGuard API",
        version="0.1.0",
        description=(
            "Preliminary screening of medicine package photos. "
            "Results are not laboratory confirmation."
        ),
    )
    register_error_handlers(app)
    # Room for the form around the photo. The route checks the photo's own size exactly.
    app.add_middleware(BodySizeLimit, max_bytes=settings.max_upload_bytes + 64 * 1024)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin],
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Authorization", "Content-Type"],
    )
    for module in (health, auth, verifications, admin):
        app.include_router(module.router, prefix="/api")
    return app
