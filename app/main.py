"""
WebGate – AI Traffic Detection & Revenue Sharing Platform
=========================================================

Keeps the web free for humans.  Charges automated AI agents for content access.
Automatically shares revenue with website owners.
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.database import Base, engine
from app.middleware import AIDetectionMiddleware
from app.routers import dashboard, funding, gateway, publisher, tokens

# ── Create tables on startup ──────────────────────────────────────────────
Base.metadata.create_all(bind=engine)

# ── Application ───────────────────────────────────────────────────────────
app = FastAPI(
    title="WebGate",
    description=(
        "AI Traffic Detection & Revenue Sharing Platform.\n\n"
        "Humans browse for free. AI agents pay per request. "
        "Website owners earn royalties automatically."
    ),
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS (permissive for MVP)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# AI detection + enforcement middleware
app.add_middleware(AIDetectionMiddleware)

# ── Routers ───────────────────────────────────────────────────────────────
app.include_router(gateway.router)
app.include_router(tokens.router)
app.include_router(funding.router)
app.include_router(publisher.router)
app.include_router(dashboard.router)


# ── Demo protected endpoints ──────────────────────────────────────────────
# These simulate a real website sitting behind the WebGate middleware.
# Humans see content; confirmed AI bots get HTTP 402.
# Landing page HTML is served by dashboard router at GET /.


@app.get("/api", tags=["Demo Site"])
async def api_overview(request: Request):
    """
    API overview (JSON). The detection middleware has already scored this request.
    Human-facing landing page is at GET /.
    """
    detection = getattr(request.state, "detection", None)
    return {
        "site": "WebGate Demo",
        "message": (
            "This system keeps the web free for humans while enabling "
            "automated AI systems to compensate content creators through "
            "usage-based royalties."
        ),
        "your_detection": {
            "score": detection.score,
            "classification": detection.classification,
        }
        if detection
        else None,
        "api": {
            "docs": "/docs",
            "dashboard": "/dashboard",
            "create_token": "POST /tokens/create",
            "fund_credits": "POST /fund",
            "scrape": "POST /ai/scrape",
            "claim_domain": "POST /publisher/claim",
        },
    }


@app.get("/web/{path:path}", tags=["Demo Site"])
async def protected_page(path: str, request: Request):
    """Simulated protected content page."""
    detection = getattr(request.state, "detection", None)
    return {
        "page": f"/{path}",
        "content": (
            f"This is demo content at /web/{path}.  "
            "In production, this would be the actual website HTML."
        ),
        "detection": {
            "score": detection.score,
            "classification": detection.classification,
        }
        if detection
        else None,
    }
