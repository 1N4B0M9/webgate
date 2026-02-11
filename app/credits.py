"""Token generation, lookup, and credit accounting."""
import hashlib
import secrets

from sqlalchemy.orm import Session

from app.config import settings
from app.models import APIToken, UsageLog


def generate_token() -> tuple[str, str]:
    """Create a new raw API token and its SHA-256 hash."""
    raw = f"wg_{secrets.token_urlsafe(32)}"
    hashed = hashlib.sha256(raw.encode()).hexdigest()
    return raw, hashed


def hash_token(raw_token: str) -> str:
    """Hash a raw token for database lookup."""
    return hashlib.sha256(raw_token.encode()).hexdigest()


def create_token(db: Session, name: str) -> tuple[str, APIToken]:
    """Create and persist a new API token. Returns (raw_token, orm_object)."""
    raw, hashed = generate_token()
    token = APIToken(name=name, token_hash=hashed)
    db.add(token)
    db.commit()
    db.refresh(token)
    return raw, token


def get_token_by_raw(db: Session, raw_token: str) -> APIToken | None:
    """Look up an active token by its raw (unhashed) value."""
    h = hash_token(raw_token)
    return (
        db.query(APIToken)
        .filter(APIToken.token_hash == h, APIToken.is_active.is_(True))
        .first()
    )


def deduct_credits(
    db: Session,
    token: APIToken,
    domain: str,
    url: str,
    credits: float | None = None,
) -> bool:
    """
    Deduct credits for a page fetch.

    Returns True on success, False if balance is insufficient.
    """
    cost = credits if credits is not None else settings.CREDIT_COST_PER_PAGE

    if token.credit_balance < cost:
        return False

    token.credit_balance -= cost

    db.add(
        UsageLog(
            token_id=token.id,
            domain=domain,
            url=url,
            credits_charged=cost,
        )
    )
    db.commit()
    return True


def add_credits(db: Session, token: APIToken, amount: float) -> None:
    """Top-up a token's credit balance."""
    token.credit_balance += amount
    db.commit()
