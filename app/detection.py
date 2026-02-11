"""
Multi-layer AI / bot detection engine.

Scores each request on several independent signals and produces a weighted
confidence score (0 → human, 1 → automated).  Classification bands:

    human          score < 0.40
    suspected_ai   0.40 ≤ score < 0.70
    confirmed_ai   score ≥ 0.70

Design goal: *low false-positive rate* – humans must never be charged.
"""

import re
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Optional

from app.config import settings

# ── Known bot User-Agent patterns ──────────────────────────────────────────

BOT_UA_PATTERNS: list[str] = [
    # HTTP libraries
    r"python-requests",
    r"python-httpx",
    r"httpx/",
    r"aiohttp/",
    r"curl/",
    r"wget/",
    r"go-http-client",
    r"java/",
    r"apache-httpclient",
    r"axios/",
    r"node-fetch",
    r"undici/",
    r"okhttp",
    # Scraping / automation
    r"scrapy/",
    r"headless",
    r"phantom",
    r"selenium",
    r"puppeteer",
    r"playwright",
    # AI crawlers
    r"chatgpt",
    r"gptbot",
    r"claudebot",
    r"anthropic",
    r"openai",
    r"cohere",
    r"bytespider",
    r"ccbot",
    r"perplexity",
    # Major search / social bots
    r"googlebot",
    r"bingbot",
    r"applebot",
    r"facebookexternalhit",
    r"twitterbot",
    r"slackbot",
    r"linkedinbot",
    r"whatsapp",
    r"telegrambot",
    r"discordbot",
    # Generic catch-alls (must come last)
    r"\bbot\b",
    r"crawler",
    r"spider",
    r"scraper",
]

# ── Simplified datacenter IP prefixes (for MVP heuristics) ─────────────────

DATACENTER_IP_PREFIXES: list[str] = [
    "34.",
    "35.",
    "104.",
    "108.",  # GCP
    "52.",
    "54.",
    "18.",
    "3.",  # AWS
    "13.",
    "20.",
    "40.",
    "51.",  # Azure
    "141.",
    "162.",
    "172.",  # Various DC
    "198.",
    "199.",
    "147.",
    "150.",
]

# ── Data classes ───────────────────────────────────────────────────────────


@dataclass
class DetectionSignal:
    """A single scored signal contributing to the overall detection."""

    name: str
    score: float  # 0.0 (human-like) → 1.0 (bot-like)
    weight: float
    reason: str = ""


@dataclass
class DetectionResult:
    """Aggregate detection outcome."""

    score: float
    classification: str  # human | suspected_ai | confirmed_ai
    signals: list[DetectionSignal] = field(default_factory=list)


# ── In-memory request-rate tracker ─────────────────────────────────────────

_request_timestamps: dict[str, list[float]] = defaultdict(list)


def _cleanup_old(ip: str, window: int = 60) -> None:
    cutoff = time.time() - window
    _request_timestamps[ip] = [t for t in _request_timestamps[ip] if t > cutoff]


def _record_request(ip: str) -> None:
    _request_timestamps[ip].append(time.time())
    _cleanup_old(ip)


def _get_rate(ip: str, window: int = 60) -> int:
    _cleanup_old(ip, window)
    return len(_request_timestamps[ip])


# ── Individual signal analyzers ────────────────────────────────────────────


def _analyze_user_agent(ua: Optional[str]) -> DetectionSignal:
    """Weight: 0.25 – User-Agent is the strongest single signal."""
    if not ua:
        return DetectionSignal("user_agent", 0.85, 0.25, "Missing User-Agent header")

    ua_lower = ua.lower()

    for pattern in BOT_UA_PATTERNS:
        if re.search(pattern, ua_lower):
            return DetectionSignal(
                "user_agent", 0.95, 0.25, f"Known bot pattern: {pattern}"
            )

    if len(ua) < 30:
        return DetectionSignal("user_agent", 0.50, 0.25, "Unusually short User-Agent")

    # Look for real-browser markers
    browser_markers = [r"mozilla/5\.0", r"chrome/", r"firefox/", r"safari/", r"edg/"]
    matches = sum(1 for p in browser_markers if re.search(p, ua_lower))
    if matches >= 2:
        return DetectionSignal("user_agent", 0.08, 0.25, "Browser-like User-Agent")

    return DetectionSignal("user_agent", 0.40, 0.25, "Unrecognised User-Agent")


def _analyze_accept_headers(headers: dict) -> DetectionSignal:
    """Weight: 0.15 – browsers send rich Accept / Accept-Language / Accept-Encoding."""
    accept = headers.get("accept", "")
    accept_lang = headers.get("accept-language", "")
    accept_enc = headers.get("accept-encoding", "")

    score = 0.0
    reasons: list[str] = []

    if not accept:
        score += 0.30
        reasons.append("Missing Accept")
    elif accept in ("*/*", "text/html"):
        score += 0.15
        reasons.append("Generic Accept header")
    else:
        if "image" in accept or "webp" in accept:
            score -= 0.05

    if not accept_lang:
        score += 0.35
        reasons.append("Missing Accept-Language")

    if not accept_enc:
        score += 0.20
        reasons.append("Missing Accept-Encoding")

    score = max(0.0, min(1.0, score))
    return DetectionSignal(
        "accept_headers", score, 0.15, "; ".join(reasons) or "Normal Accept headers"
    )


def _analyze_sec_fetch(headers: dict) -> DetectionSignal:
    """Weight: 0.15 – Sec-Fetch-* headers are browser-only."""
    mode = headers.get("sec-fetch-mode", "")
    site = headers.get("sec-fetch-site", "")
    dest = headers.get("sec-fetch-dest", "")

    present = sum(1 for h in (mode, site, dest) if h)

    if present == 3:
        return DetectionSignal(
            "sec_fetch", 0.05, 0.15, "All Sec-Fetch headers present"
        )
    if present == 0:
        return DetectionSignal("sec_fetch", 0.80, 0.15, "No Sec-Fetch headers")

    return DetectionSignal(
        "sec_fetch", 0.40, 0.15, f"Partial Sec-Fetch headers ({present}/3)"
    )


def _analyze_frequency(ip: str) -> DetectionSignal:
    """Weight: 0.20 – request rate is a strong behavioural signal."""
    rate = _get_rate(ip)

    if rate > 60:
        return DetectionSignal(
            "frequency", 1.0, 0.20, f"{rate} req/min – extreme"
        )
    if rate > 30:
        return DetectionSignal(
            "frequency", 0.85, 0.20, f"{rate} req/min – very high"
        )
    if rate > 15:
        return DetectionSignal(
            "frequency", 0.55, 0.20, f"{rate} req/min – elevated"
        )
    if rate > 5:
        return DetectionSignal(
            "frequency", 0.20, 0.20, f"{rate} req/min – normal"
        )
    return DetectionSignal(
        "frequency", 0.05, 0.20, f"{rate} req/min – low"
    )


def _analyze_ip(ip: str) -> DetectionSignal:
    """Weight: 0.10 – rough datacenter-vs-residential heuristic."""
    if not ip or ip in ("127.0.0.1", "::1", "testclient"):
        return DetectionSignal("ip", 0.30, 0.10, "Localhost / test IP")

    for prefix in DATACENTER_IP_PREFIXES:
        if ip.startswith(prefix):
            return DetectionSignal(
                "ip", 0.65, 0.10, f"Datacenter-range IP ({prefix}…)"
            )

    return DetectionSignal("ip", 0.10, 0.10, "Residential-looking IP")


def _analyze_connection(headers: dict) -> DetectionSignal:
    """Weight: 0.15 – miscellaneous connection-level hints."""
    score = 0.0
    reasons: list[str] = []

    if not headers.get("cookie"):
        score += 0.15
        reasons.append("No cookies")

    if not headers.get("referer"):
        score += 0.10
        reasons.append("No Referer")

    conn = headers.get("connection", "").lower()
    if conn == "close":
        score += 0.15
        reasons.append("Connection: close")

    # Upgrade-Insecure-Requests is sent by real browsers
    if not headers.get("upgrade-insecure-requests"):
        score += 0.10
        reasons.append("No Upgrade-Insecure-Requests")

    if headers.get("dnt"):
        score -= 0.05
        reasons.append("DNT present (human-like)")

    score = max(0.0, min(1.0, score))
    return DetectionSignal(
        "connection", score, 0.15, "; ".join(reasons) or "Normal connection signals"
    )


# ── Main entry point ──────────────────────────────────────────────────────


def detect(ip: str, headers: dict, path: str = "/") -> DetectionResult:
    """
    Run the full detection pipeline and return a scored classification.

    Parameters
    ----------
    ip : str
        Client IP address.
    headers : dict
        Raw HTTP headers (keys may be mixed-case; normalised internally).
    path : str
        Request path (for future resource-pattern analysis).

    Returns
    -------
    DetectionResult
    """
    _record_request(ip)

    h = {k.lower(): v for k, v in headers.items()}
    ua = h.get("user-agent")

    signals = [
        _analyze_user_agent(ua),
        _analyze_accept_headers(h),
        _analyze_sec_fetch(h),
        _analyze_frequency(ip),
        _analyze_ip(ip),
        _analyze_connection(h),
    ]

    total_weighted = sum(s.score * s.weight for s in signals)
    total_weight = sum(s.weight for s in signals)
    raw_score = total_weighted / total_weight if total_weight else 0.0
    final_score = round(max(0.0, min(1.0, raw_score)), 4)

    if final_score >= settings.DETECTION_THRESHOLD_CONFIRMED:
        classification = "confirmed_ai"
    elif final_score >= settings.DETECTION_THRESHOLD_SUSPECTED:
        classification = "suspected_ai"
    else:
        classification = "human"

    return DetectionResult(
        score=final_score,
        classification=classification,
        signals=signals,
    )
