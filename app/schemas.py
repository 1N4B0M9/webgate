"""Pydantic request / response schemas for the WebGate API."""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, HttpUrl


# ---------------------------------------------------------------------------
# Detection
# ---------------------------------------------------------------------------
class DetectionSignalSchema(BaseModel):
    name: str
    score: float
    weight: float
    reason: str


class DetectionResultSchema(BaseModel):
    score: float
    classification: str
    signals: list[DetectionSignalSchema] = []


# ---------------------------------------------------------------------------
# Tokens
# ---------------------------------------------------------------------------
class TokenCreateRequest(BaseModel):
    name: str


class TokenCreateResponse(BaseModel):
    token: str  # raw token – shown only once
    name: str
    credit_balance: float
    message: str


class TokenInfoResponse(BaseModel):
    id: str
    name: str
    credit_balance: float
    credit_balance_usd: float
    is_active: bool
    created_at: datetime
    total_requests: int


# ---------------------------------------------------------------------------
# AI Scraping Gateway
# ---------------------------------------------------------------------------
class ScrapeRequest(BaseModel):
    url: HttpUrl


class ScrapeResponse(BaseModel):
    url: str
    domain: str
    status_code: int
    html: str
    title: Optional[str] = None
    content_type: Optional[str] = None
    content_length: Optional[int] = None
    credits_charged: float
    remaining_credits: float


# ---------------------------------------------------------------------------
# Funding
# ---------------------------------------------------------------------------
class FundRequest(BaseModel):
    token: str
    credits: float


class FundResponse(BaseModel):
    credits_added: float
    amount_due_usd: float
    payment_ref: str
    new_balance: float
    status: str


# ---------------------------------------------------------------------------
# Publisher / Domain Ownership
# ---------------------------------------------------------------------------
class PublisherClaimRequest(BaseModel):
    domain: str
    email: str
    verification_method: str = "file"  # dns | file


class PublisherClaimResponse(BaseModel):
    domain: str
    verification_method: str
    verification_instructions: str
    verification_token: str


class PublisherVerifyRequest(BaseModel):
    domain: str
    verification_token: str


class PublisherVerifyResponse(BaseModel):
    domain: str
    verified: bool
    message: str


class DomainEarningsResponse(BaseModel):
    domain: str
    total_earned_credits: float
    total_earned_usd: float
    paid_out_credits: float
    pending_credits: float
    pending_usd: float
    request_count: int
