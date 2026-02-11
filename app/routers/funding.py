"""Credit funding endpoint – lets AI agents top-up their tokens."""
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.credits import add_credits, get_token_by_raw
from app.database import get_db
from app.models import FundingTransaction
from app.schemas import FundRequest, FundResponse

router = APIRouter(tags=["Funding"])


@router.post("/fund", response_model=FundResponse)
async def fund_token(
    request: FundRequest,
    db: Session = Depends(get_db),
):
    """
    Add credits to an API token.

    For the MVP the payment is auto-approved (no real payment gateway).
    In production this would return a crypto invoice or Stripe payment link.
    """
    if request.credits <= 0:
        raise HTTPException(status_code=400, detail="Credits must be positive")

    token = get_token_by_raw(db, request.token)
    if token is None:
        raise HTTPException(status_code=401, detail="Invalid API token")

    amount_due = round(request.credits * settings.CREDIT_PRICE_USD, 4)
    payment_ref = f"pay_{uuid.uuid4().hex[:16]}"

    # MVP: auto-approve
    add_credits(db, token, request.credits)

    txn = FundingTransaction(
        token_id=token.id,
        credits_added=request.credits,
        payment_ref=payment_ref,
        amount_due_usd=amount_due,
        status="completed",
    )
    db.add(txn)
    db.commit()

    return FundResponse(
        credits_added=request.credits,
        amount_due_usd=amount_due,
        payment_ref=payment_ref,
        new_balance=token.credit_balance,
        status="completed",
    )
