"""Lightweight page fetcher with in-memory caching."""
import re
import time
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlparse

import httpx

# ── Result type ────────────────────────────────────────────────────────────


@dataclass
class ScrapeResult:
    url: str
    domain: str
    status_code: int
    html: str
    title: Optional[str]
    content_type: Optional[str]
    content_length: Optional[int]


# ── Simple TTL cache ──────────────────────────────────────────────────────

_cache: dict[str, tuple[ScrapeResult, float]] = {}
CACHE_TTL: int = 300  # seconds


def _get_cached(url: str) -> ScrapeResult | None:
    if url in _cache:
        result, ts = _cache[url]
        if time.time() - ts < CACHE_TTL:
            return result
        del _cache[url]
    return None


def _set_cached(url: str, result: ScrapeResult) -> None:
    _cache[url] = (result, time.time())


# ── Fetch logic ───────────────────────────────────────────────────────────


async def fetch_page(url: str) -> ScrapeResult:
    """
    Fetch a web page via httpx.  Returns cached version when available.
    """
    cached = _get_cached(url)
    if cached is not None:
        return cached

    parsed = urlparse(url)
    domain = parsed.netloc

    async with httpx.AsyncClient(
        timeout=30.0,
        follow_redirects=True,
        headers={"User-Agent": "WebGate/1.0 (AI Content Access Platform)"},
    ) as client:
        resp = await client.get(url)

    html = resp.text

    # Extract <title> cheaply
    title: Optional[str] = None
    match = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    if match:
        title = match.group(1).strip()

    result = ScrapeResult(
        url=str(resp.url),
        domain=domain,
        status_code=resp.status_code,
        html=html,
        title=title,
        content_type=resp.headers.get("content-type"),
        content_length=len(html),
    )

    _set_cached(url, result)
    return result
