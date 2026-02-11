"""Token creation and inspection endpoints."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.credits import create_token, hash_token
from app.database import get_db
from app.models import APIToken, UsageLog
from app.schemas import TokenCreateRequest, TokenCreateResponse, TokenInfoResponse

router = APIRouter(prefix="/tokens", tags=["Tokens"])


@router.post("/create", response_model=TokenCreateResponse)
async def create_api_token(
    request: TokenCreateRequest,
    db: Session = Depends(get_db),
):
    """
    Create a new API token for AI access.

    The raw token is returned **once** – store it securely.
    """
    raw_token, token_obj = create_token(db, request.name)
    return TokenCreateResponse(
        token=raw_token,
        name=token_obj.name,
        credit_balance=token_obj.credit_balance,
        message="Token created successfully. Save this token – it will not be shown again.",
    )


@router.get("/{raw_token}/info", response_model=TokenInfoResponse)
async def token_info(
    raw_token: str,
    db: Session = Depends(get_db),
):
    """Look up token metadata, balance, and usage count."""
    h = hash_token(raw_token)
    token_obj = db.query(APIToken).filter(APIToken.token_hash == h).first()

    if token_obj is None:
        raise HTTPException(status_code=404, detail="Token not found")

    total_requests = (
        db.query(UsageLog).filter(UsageLog.token_id == token_obj.id).count()
    )

    return TokenInfoResponse(
        id=token_obj.id,
        name=token_obj.name,
        credit_balance=token_obj.credit_balance,
        credit_balance_usd=round(
            token_obj.credit_balance * settings.CREDIT_PRICE_USD, 4
        ),
        is_active=token_obj.is_active,
        created_at=token_obj.created_at,
        total_requests=total_requests,
    )
