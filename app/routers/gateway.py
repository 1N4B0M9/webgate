"""AI scraping gateway – the paid content-access endpoint."""
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.credits import deduct_credits, get_token_by_raw
from app.database import get_db
from app.revenue import record_revenue
from app.schemas import ScrapeRequest, ScrapeResponse
from app.scraper import fetch_page

router = APIRouter(prefix="/ai", tags=["AI Gateway"])


@router.post("/scrape", response_model=ScrapeResponse)
async def scrape(
    request: ScrapeRequest,
    authorization: str = Header(..., description="Bearer <API_TOKEN>"),
    db: Session = Depends(get_db),
):
    """
    Fetch a web page on behalf of an AI agent.

    - Requires a valid API token with sufficient credits.
    - Deducts credits and records revenue for the domain owner.
    - Returns the full HTML plus metadata.
    """
    # ── Authenticate ───────────────────────────────────────────────────
    if not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Invalid authorization format. Expected: Bearer <token>",
        )

    raw_token = authorization[7:]
    token = get_token_by_raw(db, raw_token)

    if token is None:
        raise HTTPException(status_code=401, detail="Invalid or inactive API token")

    # ── Check balance ──────────────────────────────────────────────────
    cost = settings.CREDIT_COST_PER_PAGE
    if token.credit_balance < cost:
        raise HTTPException(
            status_code=402,
            detail={
                "error": "insufficient_credits",
                "balance": token.credit_balance,
                "cost": cost,
                "fund_endpoint": "POST /fund",
            },
        )

    # ── Fetch ──────────────────────────────────────────────────────────
    url_str = str(request.url)
    try:
        result = await fetch_page(url_str)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Upstream fetch failed: {exc}")

    # ── Deduct & record ────────────────────────────────────────────────
    domain = urlparse(url_str).netloc
    if not deduct_credits(db, token, domain, url_str):
        raise HTTPException(status_code=402, detail="Insufficient credits")

    record_revenue(db, domain, cost)

    return ScrapeResponse(
        url=result.url,
        domain=result.domain,
        status_code=result.status_code,
        html=result.html,
        title=result.title,
        content_type=result.content_type,
        content_length=result.content_length,
        credits_charged=cost,
        remaining_credits=token.credit_balance,
    )
