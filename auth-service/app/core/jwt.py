import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from jose import jwt

from app.core.settings import settings


def _read_text(path: Optional[str]) -> Optional[str]:
    if not path:
        return None
    with open(path, encoding="utf-8") as f:
        return f.read()


def _load_keys():
    alg = settings.JWT_ALG.upper()
    if alg == "RS256":
        private_key = settings.JWT_PRIVATE_KEY or _read_text(
            settings.JWT_PRIVATE_KEY_FILE
        )
        public_key = settings.JWT_PUBLIC_KEY or _read_text(settings.JWT_PUBLIC_KEY_FILE)
        if not private_key or not public_key:
            raise RuntimeError(
                "RS256 requires JWT_PRIVATE_KEY(_FILE) and JWT_PUBLIC_KEY(_FILE)"
            )
        return {"alg": "RS256", "private": private_key, "public": public_key}
    else:
        raise RuntimeError(f"Unsupported JWT_ALG: {settings.JWT_ALG}")


_KEYS = _load_keys()


def create_access_token(
    sub: str,
    uid: Optional[str] = None,
    roles: Optional[list[str]] = None,
    extra: Optional[dict[str, Any]] = None,
) -> str:
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=settings.JWT_ACCESS_TTL_MIN)

    payload: dict[str, Any] = {
        "iss": settings.JWT_ISS,
        "aud": settings.JWT_AUD,
        "sub": sub,
        "uid": uid or sub,
        "roles": roles or [],
        "iat": int(now.timestamp()),
        "nbf": int((now - timedelta(seconds=5)).timestamp()),  # clock skew 여유
        "exp": int(exp.timestamp()),
        # "jti": 생성해서 넣어도 됨(세션 블랙리스트 용)
    }
    if extra:
        payload.update(extra)

    headers = {}
    if settings.JWT_PRIVATE_KEY_KID:
        headers["kid"] = settings.JWT_PRIVATE_KEY_KID

    return jwt.encode(payload, _KEYS["private"], algorithm="RS256", headers=headers)


def verify_token(token: str) -> dict[str, Any]:
    options = {"leeway": 60}
    return jwt.decode(
        token,
        _KEYS["public"],
        algorithms=["RS256"],
        audience=settings.JWT_AUD,
        issuer=settings.JWT_ISS,
        options=options,
    )


def generate_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_refresh_token(token: str) -> str:
    key = settings.JWT_REFRESH_PEPPER.encode("utf-8")
    return hmac.new(key, token.encode("utf-8"), hashlib.sha256).hexdigest()


def refresh_expiry() -> datetime:
    return datetime.now(timezone.utc) + timedelta(days=settings.JWT_REFRESH_TTL_DAYS)
