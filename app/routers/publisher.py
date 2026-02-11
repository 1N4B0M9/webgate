"""Publisher (website owner) domain claim and earnings endpoints."""
import secrets

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Publisher
from app.revenue import get_domain_earnings
from app.schemas import (
    DomainEarningsResponse,
    PublisherClaimRequest,
    PublisherClaimResponse,
    PublisherVerifyRequest,
    PublisherVerifyResponse,
)

router = APIRouter(prefix="/publisher", tags=["Publisher"])


@router.post("/claim", response_model=PublisherClaimResponse)
async def claim_domain(
    request: PublisherClaimRequest,
    db: Session = Depends(get_db),
):
    """
    Initiate a domain ownership claim.

    Returns a verification token and instructions for proving ownership
    via DNS TXT record or a well-known file.
    """
    existing = db.query(Publisher).filter(Publisher.domain == request.domain).first()
    if existing and existing.verified:
        raise HTTPException(status_code=400, detail="Domain already verified by another publisher")

    verification_token = secrets.token_urlsafe(24)

    if existing:
        existing.email = request.email
        existing.verification_token = verification_token
        existing.verification_method = request.verification_method
    else:
        db.add(
            Publisher(
                domain=request.domain,
                email=request.email,
                verification_token=verification_token,
                verification_method=request.verification_method,
            )
        )
    db.commit()

    if request.verification_method == "dns":
        instructions = (
            f"Add a DNS TXT record to {request.domain}:\n"
            f"  webgate-verify={verification_token}"
        )
    else:
        instructions = (
            f"Create a file at:\n"
            f"  https://{request.domain}/.well-known/webgate-verify.txt\n"
            f"with the content:\n"
            f"  {verification_token}"
        )

    return PublisherClaimResponse(
        domain=request.domain,
        verification_method=request.verification_method,
        verification_instructions=instructions,
        verification_token=verification_token,
    )


@router.post("/verify", response_model=PublisherVerifyResponse)
async def verify_domain(
    request: PublisherVerifyRequest,
    db: Session = Depends(get_db),
):
    """
    Complete domain verification.

    For the MVP, matching the verification token is sufficient.
    In production, the platform would check DNS or fetch the well-known file.
    """
    publisher = (
        db.query(Publisher).filter(Publisher.domain == request.domain).first()
    )
    if publisher is None:
        raise HTTPException(status_code=404, detail="No pending claim for this domain")

    if publisher.verified:
        return PublisherVerifyResponse(
            domain=request.domain,
            verified=True,
            message="Domain is already verified",
        )

    if publisher.verification_token != request.verification_token:
        raise HTTPException(status_code=400, detail="Verification token does not match")

    publisher.verified = True
    db.commit()

    return PublisherVerifyResponse(
        domain=request.domain,
        verified=True,
        message="Domain verified successfully. You will now receive revenue from AI traffic.",
    )


@router.get("/{domain}/earnings", response_model=DomainEarningsResponse)
async def domain_earnings(
    domain: str,
    db: Session = Depends(get_db),
):
    """View accumulated earnings for a domain."""
    return get_domain_earnings(db, domain)
