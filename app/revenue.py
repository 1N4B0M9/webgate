"""Revenue sharing engine – splits paid AI credits between publisher and platform."""
from sqlalchemy.orm import Session

from app.config import settings
from app.models import DomainEarnings, UsageLog


def record_revenue(db: Session, domain: str, credits_charged: float) -> DomainEarnings:
    """
    Record the publisher's share of a paid AI request.

    The platform's share is implicit (total − publisher share).
    """
    publisher_share = credits_charged * settings.REVENUE_SHARE_PUBLISHER

    earnings = (
        db.query(DomainEarnings).filter(DomainEarnings.domain == domain).first()
    )
    if earnings is None:
        earnings = DomainEarnings(domain=domain, total_earned_credits=publisher_share)
        db.add(earnings)
    else:
        earnings.total_earned_credits += publisher_share

    db.commit()
    db.refresh(earnings)
    return earnings


def get_domain_earnings(db: Session, domain: str) -> dict:
    """Return a summary dict of a domain's earnings."""
    earnings = (
        db.query(DomainEarnings).filter(DomainEarnings.domain == domain).first()
    )
    request_count = db.query(UsageLog).filter(UsageLog.domain == domain).count()

    if earnings is None:
        return {
            "domain": domain,
            "total_earned_credits": 0.0,
            "total_earned_usd": 0.0,
            "paid_out_credits": 0.0,
            "pending_credits": 0.0,
            "pending_usd": 0.0,
            "request_count": request_count,
        }

    pending = earnings.total_earned_credits - earnings.paid_out_credits
    return {
        "domain": domain,
        "total_earned_credits": earnings.total_earned_credits,
        "total_earned_usd": round(
            earnings.total_earned_credits * settings.CREDIT_PRICE_USD, 4
        ),
        "paid_out_credits": earnings.paid_out_credits,
        "pending_credits": pending,
        "pending_usd": round(pending * settings.CREDIT_PRICE_USD, 4),
        "request_count": request_count,
    }
