"""SQLAlchemy ORM models for the WebGate platform."""
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.orm import relationship

from app.database import Base


def _utcnow():
    return datetime.now(timezone.utc)


def _new_id():
    return str(uuid.uuid4())


# ---------------------------------------------------------------------------
# API Tokens – represent prepaid AI access credentials
# ---------------------------------------------------------------------------
class APIToken(Base):
    __tablename__ = "api_tokens"

    id = Column(String, primary_key=True, default=_new_id)
    token_hash = Column(String, unique=True, nullable=False, index=True)
    name = Column(String, nullable=False)
    credit_balance = Column(Float, default=0.0)
    created_at = Column(DateTime, default=_utcnow)
    is_active = Column(Boolean, default=True)

    usage_logs = relationship("UsageLog", back_populates="token")
    funding_transactions = relationship("FundingTransaction", back_populates="token")


# ---------------------------------------------------------------------------
# Usage Logs – per-request debit records
# ---------------------------------------------------------------------------
class UsageLog(Base):
    __tablename__ = "usage_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    token_id = Column(String, ForeignKey("api_tokens.id"), nullable=False)
    domain = Column(String, nullable=False, index=True)
    url = Column(String, nullable=False)
    credits_charged = Column(Float, nullable=False)
    timestamp = Column(DateTime, default=_utcnow)

    token = relationship("APIToken", back_populates="usage_logs")


# ---------------------------------------------------------------------------
# Domain Earnings – accumulated revenue per domain
# ---------------------------------------------------------------------------
class DomainEarnings(Base):
    __tablename__ = "domain_earnings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    domain = Column(String, unique=True, nullable=False, index=True)
    total_earned_credits = Column(Float, default=0.0)
    paid_out_credits = Column(Float, default=0.0)


# ---------------------------------------------------------------------------
# Publishers – domain owners who have claimed their site
# ---------------------------------------------------------------------------
class Publisher(Base):
    __tablename__ = "publishers"

    id = Column(Integer, primary_key=True, autoincrement=True)
    domain = Column(String, unique=True, nullable=False, index=True)
    email = Column(String, nullable=False)
    verified = Column(Boolean, default=False)
    verification_token = Column(String, nullable=True)
    verification_method = Column(String, nullable=True)  # dns | file
    payout_method = Column(String, nullable=True)  # placeholder for Stripe etc.
    created_at = Column(DateTime, default=_utcnow)


# ---------------------------------------------------------------------------
# Detection Logs – every scored request
# ---------------------------------------------------------------------------
class DetectionLog(Base):
    __tablename__ = "detection_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ip = Column(String, nullable=False, index=True)
    user_agent = Column(String, nullable=True)
    score = Column(Float, nullable=False)
    classification = Column(String, nullable=False)
    url = Column(String, nullable=False)
    timestamp = Column(DateTime, default=_utcnow)


# ---------------------------------------------------------------------------
# Funding Transactions – credit purchase records
# ---------------------------------------------------------------------------
class FundingTransaction(Base):
    __tablename__ = "funding_transactions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    token_id = Column(String, ForeignKey("api_tokens.id"), nullable=False)
    credits_added = Column(Float, nullable=False)
    payment_ref = Column(String, nullable=True)
    amount_due_usd = Column(Float, nullable=True)
    status = Column(String, default="pending")  # pending | completed
    timestamp = Column(DateTime, default=_utcnow)

    token = relationship("APIToken", back_populates="funding_transactions")
