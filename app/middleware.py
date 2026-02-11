"""
Starlette middleware that runs AI detection on every incoming request
and enforces payment requirements for confirmed automated traffic.
"""

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.database import SessionLocal
from app.detection import detect
from app.models import DetectionLog

# Routes exempt from enforcement (our own API / admin endpoints)
EXEMPT_PREFIXES = (
    "/ai/",
    "/tokens/",
    "/fund",
    "/publisher/",
    "/dashboard",
    "/docs",
    "/openapi.json",
    "/redoc",
    "/favicon.ico",
)


def _log_detection(
    ip: str,
    user_agent: str | None,
    score: float,
    classification: str,
    url: str,
) -> None:
    """Persist a detection result to the database (own session)."""
    db = SessionLocal()
    try:
        db.add(
            DetectionLog(
                ip=ip,
                user_agent=user_agent or "",
                score=score,
                classification=classification,
                url=url,
            )
        )
        db.commit()
    finally:
        db.close()


class AIDetectionMiddleware(BaseHTTPMiddleware):
    """
    Intercepts every request, scores it, and enforces:

    - **human** → pass through unchanged
    - **suspected_ai** → pass through with warning headers
    - **confirmed_ai** → HTTP 402 with payment instructions
    """

    async def dispatch(self, request: Request, call_next):
        path = request.url.path

        # Skip enforcement on API / admin routes
        if any(path.startswith(prefix) for prefix in EXEMPT_PREFIXES):
            return await call_next(request)

        # Skip pre-flight CORS
        if request.method == "OPTIONS":
            return await call_next(request)

        # ── Run detection ──────────────────────────────────────────────
        ip = request.client.host if request.client else "unknown"
        headers = dict(request.headers)
        result = detect(ip, headers, path)

        # Persist asynchronously-ish (sync in threadpool is fine for MVP)
        _log_detection(
            ip=ip,
            user_agent=headers.get("user-agent"),
            score=result.score,
            classification=result.classification,
            url=str(request.url),
        )

        # Store on request state for downstream handlers
        request.state.detection = result

        # ── Enforcement ────────────────────────────────────────────────
        if result.classification == "confirmed_ai":
            return JSONResponse(
                status_code=402,
                content={
                    "error": "payment_required",
                    "message": (
                        "Automated AI access detected. "
                        "Payment is required to retrieve this content."
                    ),
                    "detection": {
                        "score": result.score,
                        "classification": result.classification,
                    },
                    "instructions": {
                        "step_1": "Create an API token: POST /tokens/create",
                        "step_2": "Fund it with credits: POST /fund",
                        "step_3": "Fetch content: POST /ai/scrape",
                        "docs": "/docs",
                    },
                },
                headers={
                    "X-AI-Detection": "confirmed",
                    "X-AI-Score": str(result.score),
                },
            )

        if result.classification == "suspected_ai":
            response = await call_next(request)
            response.headers["X-AI-Detection"] = "suspected"
            response.headers["X-AI-Score"] = str(result.score)
            return response

        # Human – pass through cleanly
        response = await call_next(request)
        response.headers["X-AI-Detection"] = "human"
        response.headers["X-AI-Score"] = str(result.score)
        return response
