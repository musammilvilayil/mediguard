from typing import Annotated

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings
from app.database.seed import DEMO_USERS, demo_is_on
from app.schemas.core import Features
from app.services import gemini

router = APIRouter(tags=["features"])


@router.get("/features", response_model=Features)
def features(settings: Annotated[Settings, Depends(get_settings)]) -> dict:
    """What this installation offers. The website asks once and shows or hides parts."""
    demo = DEMO_USERS if demo_is_on(settings) else ()
    return {
        "gemini": gemini.is_configured(settings),
        "demo_accounts": [
            {
                "name": user.full_name,
                "role": user.role,
                "email": user.email,
                "password": user.password,
            }
            for user in demo
        ],
        "anonymous_hours": settings.check_pass_hours,
    }
