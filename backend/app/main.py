from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.errors import register_error_handlers
from app.routes import admin, auth, health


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
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin],
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Authorization", "Content-Type"],
    )
    for module in (health, auth, admin):
        app.include_router(module.router, prefix="/api")
    return app
