"""Small requests to fixed internet addresses. Nothing here may stop a check."""

import json
import urllib.error
import urllib.parse
import urllib.request

_MAX_ANSWER = 4 * 1024 * 1024


class WebError(Exception):
    """The request failed. The message never holds the address, which can contain a search."""


def fetch_json(
    url: str,
    *,
    timeout: float,
    body: dict | None = None,
    headers: dict[str, str] | None = None,
    params: dict[str, str] | None = None,
) -> dict:
    if not url.startswith("https://"):
        raise WebError("only https is allowed")
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(  # noqa: S310 (https only, checked above)
        url,
        data=json.dumps(body).encode() if body is not None else None,
        headers={
            "User-Agent": "MediGuard/1.0 (package screening)",
            "Accept": "application/json",
            **({"Content-Type": "application/json"} if body is not None else {}),
            **(headers or {}),
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as answer:  # noqa: S310
            found = json.loads(answer.read(_MAX_ANSWER))
    except urllib.error.HTTPError as exc:
        raise WebError(f"answer {exc.code}") from None
    except (OSError, ValueError) as exc:  # no connection, too slow, or not JSON
        raise WebError(type(exc).__name__) from None
    if not isinstance(found, dict):
        raise WebError("unexpected answer")
    return found
