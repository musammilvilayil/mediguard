"""Which step a running check has reached, so the website can show it.

Kept in memory, because the API runs as one process. With several processes a reader may get
no answer, and the website then shows a general message.
"""

import threading
import time

_KEEP_SECONDS = 300
# Somebody without an account has no number. Their random key is then the only protection.
_steps: dict[tuple[int | None, str], tuple[str, float]] = {}
_lock = threading.Lock()


def set_step(user_id: int | None, key: str, step: str) -> None:
    now = time.monotonic()
    with _lock:
        for old in [k for k, (_, at) in _steps.items() if now - at > _KEEP_SECONDS]:
            del _steps[old]
        _steps[(user_id, key)] = (step, now)


def get_step(user_id: int | None, key: str) -> str | None:
    with _lock:
        return _steps.get((user_id, key), (None, 0))[0]


def clear(user_id: int | None, key: str) -> None:
    with _lock:
        _steps.pop((user_id, key), None)
