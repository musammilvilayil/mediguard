"""Slows down password guessing and keeps one account from filling the queue.

The counts are kept in memory, which is enough because there is one API process. A restart
clears them.
"""

import math
import threading
import time
from collections import deque
from collections.abc import Callable, Hashable

from fastapi import Request

from app.config import Settings
from app.database.models import User
from app.errors import ApiError

# More keys than this means an attack from many addresses, so old ones are cleared out.
_MANY_KEYS = 10_000


class RateLimit:
    """At most `limit` uses per key within `seconds`."""

    def __init__(
        self, limit: int, seconds: float, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.limit, self.seconds, self._clock = limit, seconds, clock
        self._uses: dict[Hashable, deque[float]] = {}
        self._lock = threading.Lock()

    def use(self, key: Hashable) -> float:
        """Counts one use. Returns 0, or how many seconds to wait if there were too many."""
        with self._lock:
            now = self._clock()
            if len(self._uses) >= _MANY_KEYS:
                self._clear_old(now)
            uses = self._uses.setdefault(key, deque())
            while uses and uses[0] <= now - self.seconds:
                uses.popleft()
            if len(uses) >= self.limit:
                return uses[0] + self.seconds - now
            uses.append(now)
            return 0

    def forget(self, key: Hashable) -> None:
        with self._lock:
            self._uses.pop(key, None)

    def give_back(self, key: Hashable) -> None:
        """Takes back the latest use, when it turned out to be a harmless one."""
        with self._lock:
            if uses := self._uses.get(key):
                uses.pop()

    def _clear_old(self, now: float) -> None:
        self._uses = {k: u for k, u in self._uses.items() if u and u[-1] > now - self.seconds}


class Limits:
    def __init__(self, settings: Settings) -> None:
        self._behind_proxy = settings.behind_proxy
        quarter = 15 * 60
        self._guesses = RateLimit(settings.max_wrong_passwords, quarter)
        # Many people can share one address, so this is ten times as generous.
        self._guesses_from = RateLimit(settings.max_wrong_passwords * 10, quarter)
        self._accounts_from = RateLimit(settings.max_new_accounts_per_hour, 60 * 60)
        ten_minutes = 10 * 60
        self._checks = RateLimit(settings.max_checks_per_10_minutes, ten_minutes)
        self._anonymous_checks = RateLimit(
            settings.max_anonymous_checks_per_10_minutes, ten_minutes
        )
        self._anonymous_reports = RateLimit(settings.max_anonymous_reports_per_hour, 60 * 60)
        self._searches = RateLimit(settings.max_searches_per_minute, 60)
        self._scans = RateLimit(settings.max_scans_per_10_minutes, ten_minutes)

    def address(self, request: Request) -> str:
        """nginx states the visitor's address. Without a proxy anybody could write that header."""
        stated = request.headers.get("x-real-ip") if self._behind_proxy else None
        return stated or (request.client.host if request.client else "unknown")

    def before_sign_in(self, request: Request, email: str) -> None:
        """Counted before the password is checked, so that many tries at once do not slip by."""
        address = self.address(request)
        wait = self._guesses_from.use(address) or self._guesses.use((address, email))
        if wait:
            raise _too_many("too_many_attempts", "Too many wrong passwords.", wait)

    def after_sign_in(self, request: Request, email: str) -> None:
        address = self.address(request)
        self._guesses.forget((address, email))
        self._guesses_from.give_back(address)

    def before_registration(self, request: Request) -> None:
        if wait := self._accounts_from.use(self.address(request)):
            raise _too_many("too_many_accounts", "Too many new accounts from this network.", wait)

    def before_check(self, request: Request, user: User | None, kind: str = "check") -> None:
        """Previews, checks and web lookups are counted apart, each with the same limit."""
        if user:
            wait = self._checks.use((kind, user.user_id))
        else:
            wait = self._anonymous_checks.use((kind, self.address(request)))
        if wait:
            raise _too_many("too_many_checks", "That was a lot of photos in a short time.", wait)

    def before_search(self, request: Request) -> None:
        if wait := self._searches.use(self.address(request)):
            raise _too_many("too_many_searches", "That was a lot of searches.", wait)

    def before_scan(self, request: Request) -> None:
        if wait := self._scans.use(self.address(request)):
            raise _too_many("too_many_scans", "That was a lot of codes in a short time.", wait)

    def before_anonymous_report(self, request: Request) -> None:
        if wait := self._anonymous_reports.use(self.address(request)):
            raise _too_many("too_many_reports", "Too many requests from this network.", wait)


def _too_many(code: str, problem: str, wait: float) -> ApiError:
    minutes = math.ceil(wait / 60)
    when = "in a minute" if minutes == 1 else f"in {minutes} minutes"
    return ApiError(
        429,
        code,
        f"{problem} Try again {when}.",
        retryable=True,
        headers={"Retry-After": str(math.ceil(wait))},
    )


def get_limits(request: Request) -> Limits:
    return request.app.state.limits
