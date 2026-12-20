"""What public sources say about a medicine name. Off unless GEMINI_API_KEY is set.

Only the medicine name and strength leave the app. Google Search through Gemini comes first.
If that gives nothing, the US label database (openFDA) and Wikipedia are asked. Either way
this is background reading, and it has no influence on the result.
"""

import json
import logging
import re
import threading
import time
import urllib.parse

from app.config import Settings
from app.services import gemini
from app.services.gemini import clean, clean_list
from app.services.web import WebError, fetch_json

logger = logging.getLogger("mediguard")
LABEL = "External reference, not proof of authenticity"
_KEEP_SECONDS, _KEEP_ITEMS = 24 * 60 * 60, 200
_known: dict[str, tuple[float, dict]] = {}
_lock = threading.Lock()
_NO_ENTRY = "answer 404"  # how both public sources say that they have no such page

_PROMPT = """Search the web for this medicine: {name}.
Answer with one JSON object and nothing else:
{{"active_ingredient": "", "usual_use": "", "is_real_product": "yes" | "no" | "unclear",
"alerts": ["public recall or counterfeit alert, with its date"]}}
Use only what you find in reliable sources, such as regulators and manufacturers. Use empty
values for what you do not find. Give no advice on taking the medicine."""


def look_up(name: str, strength: str | None, settings: Settings) -> dict:
    """Always answers. `status` is "done", "nothing_found", "failed" or "not_configured"."""
    if not gemini.is_configured(settings):
        return answer("not_configured")
    wanted = clean(f"{name} {strength or ''}")[:200]
    with _lock:
        at, known = _known.get(wanted.lower(), (0, None))
    if known and time.monotonic() - at < _KEEP_SECONDS:
        return known
    found = _ask_google(wanted, settings) or _ask_public_sources(name, settings)
    if found["status"] != "failed":
        with _lock:
            if len(_known) >= _KEEP_ITEMS:
                _known.clear()
            _known[wanted.lower()] = (time.monotonic(), found)
    return found


def answer(status: str, **values) -> dict:
    return {
        "status": status,
        "label": LABEL,
        "active_ingredient": None,
        "usual_use": None,
        "is_real_product": None,
        "alerts": [],
        "sources": [],
        "searches": [],
        **values,
    }


def _ask_google(wanted: str, settings: Settings) -> dict | None:
    try:
        reply = gemini.ask(
            [{"text": _PROMPT.format(name=wanted)}], settings, tools=[{"google_search": {}}]
        )
        # JSON mode cannot be used together with a search, so the object is cut out of the text.
        block = re.search(r"\{.*\}", gemini.text_of(reply), re.DOTALL)
        found = json.loads(block.group()) if block else None
        if not isinstance(found, dict):
            return None
        searched = reply["candidates"][0].get("groundingMetadata") or {}
        pages = [chunk.get("web") or {} for chunk in searched.get("groundingChunks") or []]
    except (WebError, ValueError, TypeError, AttributeError, KeyError) as exc:
        reason = exc if isinstance(exc, WebError) else type(exc).__name__
        logger.warning("The web search through Gemini failed: %s", reason)
        return None
    sources = [s for page in pages if (s := _source(page.get("title"), page.get("uri")))][:6]
    if not sources:
        return None  # an answer without sources cannot be checked by the reader
    real = found.get("is_real_product")
    return answer(
        "done",
        active_ingredient=clean(found.get("active_ingredient") or "") or None,
        usual_use=clean(found.get("usual_use") or "") or None,
        is_real_product=real if real in ("yes", "no", "unclear") else "unclear",
        alerts=list(clean_list(found.get("alerts"))),
        sources=sources,
        searches=list(clean_list(searched.get("webSearchQueries"))),
    )


def _source(title: object, url: object) -> dict | None:
    if not isinstance(url, str) or not url.startswith("https://"):
        return None  # never a link that could run something
    return {"title": clean(title or urllib.parse.urlsplit(url).hostname), "url": url[:1000]}


def _ask_public_sources(name: str, settings: Settings) -> dict:
    brand = " ".join(re.findall(r"[A-Za-z]{3,}", name)[:3])
    if not brand:
        return answer("nothing_found")
    found, failures = answer("nothing_found"), 0
    for ask in (_ask_openfda, _ask_wikipedia):
        try:
            values = ask(brand, settings)
        except WebError as exc:
            failures += str(exc) != _NO_ENTRY
            continue
        except (KeyError, IndexError, TypeError, AttributeError):
            failures += 1
            continue
        sources = [*found["sources"], *(s for s in values.pop("sources") if s)]
        new = {key: value for key, value in values.items() if value and not found[key]}
        found = {**found, **new, "status": "done", "sources": sources}
    return answer("failed") if failures == 2 else found


def _ask_openfda(brand: str, settings: Settings) -> dict:
    reply = fetch_json(
        "https://api.fda.gov/drug/label.json",
        params={
            "search": f'openfda.brand_name:"{brand}" OR openfda.generic_name:"{brand}"',
            "limit": "1",
        },
        timeout=settings.gemini_timeout_seconds,
    )
    label = reply["results"][0]
    names = label.get("openfda", {})

    def first(values: list | None) -> str | None:
        return clean(values[0]) or None if values else None

    search = urllib.parse.urlencode({"query": brand})
    return {
        "active_ingredient": first(names.get("substance_name")),
        "usual_use": first(label.get("indications_and_usage") or label.get("purpose")),
        "is_real_product": "yes",
        "sources": [
            _source(
                f"US drug label: {first(names.get('brand_name')) or brand}",
                f"https://dailymed.nlm.nih.gov/dailymed/search.cfm?{search}",
            )
        ],
    }


def _ask_wikipedia(brand: str, settings: Settings) -> dict:
    title = urllib.parse.quote(brand.capitalize().replace(" ", "_"), safe="")
    page = fetch_json(
        f"https://en.wikipedia.org/api/rest_v1/page/summary/{title}",
        timeout=settings.gemini_timeout_seconds,
    )
    if page.get("type") != "standard":
        raise WebError(_NO_ENTRY)  # a page that only lists other pages
    url = page["content_urls"]["desktop"]["page"]
    return {
        "usual_use": clean(page["extract"]) or None,
        "sources": [_source(f"Wikipedia: {page['title']}", url)],
    }
