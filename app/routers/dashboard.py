"""Admin dashboard – HTML overview and JSON stats endpoint."""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import APIToken, DetectionLog, DomainEarnings, UsageLog

router = APIRouter(tags=["Dashboard"])

templates = Jinja2Templates(directory="app/templates")


@router.get("/", response_class=HTMLResponse)
async def landing(request: Request):
    """Landing / hero page. Detection from middleware is optional (e.g. for 'viewing as' badge)."""
    detection = getattr(request.state, "detection", None)
    return templates.TemplateResponse(
        "landing.html",
        {
            "request": request,
            "detection": {
                "score": detection.score,
                "classification": detection.classification,
            }
            if detection
            else None,
        },
    )


def _gather_stats(db: Session) -> dict:
    """Compute dashboard statistics."""
    total_requests = db.query(DetectionLog).count()
    ai_detected = (
        db.query(DetectionLog)
        .filter(DetectionLog.classification.in_(["suspected_ai", "confirmed_ai"]))
        .count()
    )
    confirmed_ai = (
        db.query(DetectionLog)
        .filter(DetectionLog.classification == "confirmed_ai")
        .count()
    )
    human_count = (
        db.query(DetectionLog)
        .filter(DetectionLog.classification == "human")
        .count()
    )
    total_revenue = (
        db.query(func.coalesce(func.sum(DomainEarnings.total_earned_credits), 0.0))
        .scalar()
    )
    active_tokens = db.query(APIToken).filter(APIToken.is_active.is_(True)).count()
    total_page_fetches = db.query(UsageLog).count()

    return {
        "total_requests": total_requests,
        "human_count": human_count,
        "ai_detected": ai_detected,
        "confirmed_ai": confirmed_ai,
        "total_revenue_credits": round(total_revenue, 2),
        "total_revenue_usd": round(total_revenue * settings.CREDIT_PRICE_USD, 4),
        "active_tokens": active_tokens,
        "total_page_fetches": total_page_fetches,
    }


@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard_html(request: Request, db: Session = Depends(get_db)):
    """Render the HTML dashboard."""
    stats = _gather_stats(db)

    recent_detections = (
        db.query(DetectionLog)
        .order_by(DetectionLog.timestamp.desc())
        .limit(20)
        .all()
    )

    top_domains_raw = (
        db.query(DomainEarnings)
        .order_by(DomainEarnings.total_earned_credits.desc())
        .limit(10)
        .all()
    )
    top_domains = [
        {
            "domain": d.domain,
            "total_earned_credits": round(d.total_earned_credits, 2),
            "total_earned_usd": round(
                d.total_earned_credits * settings.CREDIT_PRICE_USD, 4
            ),
        }
        for d in top_domains_raw
    ]

    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "stats": stats,
            "recent_detections": recent_detections,
            "top_domains": top_domains,
        },
    )


@router.get("/dashboard/stats")
async def dashboard_stats(db: Session = Depends(get_db)):
    """JSON stats for programmatic access."""
    return _gather_stats(db)
