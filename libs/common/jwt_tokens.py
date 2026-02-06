from __future__ import annotations
from datetime import datetime, timedelta, timezone
import jwt


def create_capability_token(secret: str, issuer: str, audience: str, subject: str, scopes: list[str], ttl_seconds: int) -> str:
    now = datetime.now(tz=timezone.utc)
    payload = {
        "iss": issuer,
        "aud": audience,
        "sub": subject,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=ttl_seconds)).timestamp()),
        "scopes": scopes,
    }
    return jwt.encode(payload, secret, algorithm="HS256")
