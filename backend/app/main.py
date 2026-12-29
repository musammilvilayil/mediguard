import logging
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.errors import register_error_handlers
from app.middleware import BodySizeLimit, RequestLog
from app.routes import (
    activity,
    admin,
    auth,
    codes,
    expert_reviews,
    features,
    health,
    medicines,
    notifications,
    prices,
    reports,
    stats,
    verifications,
)
from app.services.limits import Limits
from app.services.retention import clear_daily
from app.services.verification import warm_up

_ROUTES = (
    health,
    features,
    auth,
    verifications,
    prices,
    codes,
    medicines,
    expert_reviews,
    notifications,
    reports,
    stats,
    admin,
    activity,
)


@asynccontextmanager
async def _lifespan(_app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    stop = threading.Event()
    if settings.app_env != "test":
        threading.Thread(target=warm_up, args=(settings,), daemon=True).start()
        threading.Thread(target=clear_daily, args=(settings, stop), daemon=True).start()
    yield
    stop.set()


def create_app() -> FastAPI:
    settings = get_settings()
    logging.basicConfig(format="%(levelname)s %(name)s %(message)s")
    logging.getLogger("mediguard").setLevel(logging.INFO)
    app = FastAPI(
        title="MediGuard API",
        version="0.1.0",
        lifespan=_lifespan,
        description=(
            "Preliminary screening of medicine package photos. "
            "Results are not laboratory confirmation."
        ),
    )
    app.state.limits = Limits(settings)
    register_error_handlers(app)
    # The last one added sees a request first.
    # Room for the form around the photo. The route checks the photo's own size exactly.
    app.add_middleware(BodySizeLimit, max_bytes=settings.max_upload_bytes + 64 * 1024)
    app.add_middleware(RequestLog)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin],
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Check-Key", "X-Check-Pass"],
        expose_headers=["Content-Disposition", "Retry-After"],
    )
    for module in _ROUTES:
        app.include_router(module.router, prefix="/api")
    return app
