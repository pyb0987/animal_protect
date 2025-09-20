import logging
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.jwt import (
    create_access_token,
    generate_refresh_token,
    hash_refresh_token,
    refresh_expiry,
)
from app.core.settings import settings
from app.models.session import Session as SessionModel
from app.shared.current_user_id import current_user_id
from app.shared.get_db import get_db

router = APIRouter()
log = logging.getLogger(__name__)

REFRESH_COOKIE_NAME = "refresh_token"


def _now_utc():
    return datetime.now(timezone.utc)


def _get_refresh_from_request(req: Request, body_token: Optional[str]) -> Optional[str]:
    if body_token:
        return body_token
    cookie = req.cookies.get(REFRESH_COOKIE_NAME)
    return cookie


@router.post("/refresh")
def refresh_token(
    req: Request,
    res: Response,
    db: Session = Depends(get_db),
    refresh_token: Optional[str] = Body(default=None, embed=True),
):
    token_plain = _get_refresh_from_request(req, refresh_token)
    if not token_plain:
        raise HTTPException(status_code=401, detail="missing refresh token")

    token_hash = hash_refresh_token(token_plain)
    sess = db.scalar(
        select(SessionModel).where(SessionModel.refresh_token_hash == token_hash)
    )
    if not sess or sess.revoked_at is not None or sess.expires_at <= _now_utc():
        log.info(
            "refresh.fail ip=%s reason=invalid_or_expired",
            req.client.host if req.client else "-",
        )
        res.delete_cookie(REFRESH_COOKIE_NAME, path="/auth")
        raise HTTPException(status_code=401, detail="invalid or expired")

    # 회전(rotation): 새 리프레시 토큰 발급/저장, 액세스 토큰 재발급
    new_plain = generate_refresh_token()
    new_hash = hash_refresh_token(new_plain)
    sess.refresh_token_hash = new_hash
    sess.expires_at = refresh_expiry()
    db.add(sess)
    db.commit()
    db.refresh(sess)

    access = create_access_token(sub=sess.user_id, uid=sess.user_id, roles=[])

    max_age = 60 * 60 * 24 * settings.JWT_REFRESH_TTL_DAYS
    res.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=new_plain,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=max_age,
        path="/auth",
    )
    log.info("refresh.ok uid=%s sid=%s", sess.user_id, sess.id)
    return {"access_token": access, "token_type": "Bearer"}


@router.post("/logout")
def logout(
    req: Request,
    res: Response,
    db: Session = Depends(get_db),
    refresh_token: Optional[str] = Body(default=None, embed=True),
):
    token_plain = _get_refresh_from_request(req, refresh_token)
    if token_plain:
        token_hash = hash_refresh_token(token_plain)
        sess = db.scalar(
            select(SessionModel).where(SessionModel.refresh_token_hash == token_hash)
        )
        if sess and not sess.revoked_at:
            sess.revoked_at = _now_utc()
            db.add(sess)
            db.commit()
            log.info("logout.ok uid=%s sid=%s", sess.user_id, sess.id)

    res.delete_cookie(REFRESH_COOKIE_NAME, path="/auth")
    return {"ok": True}


@router.post("/logout-all")
def logout_all(
    req: Request,
    res: Response,
    db: Session = Depends(get_db),
    user_id: str = Depends(current_user_id),
):
    n = (
        db.query(SessionModel)
        .filter(SessionModel.user_id == user_id, SessionModel.revoked_at.is_(None))
        .update({"revoked_at": _now_utc()})
    )
    db.commit()
    res.delete_cookie(REFRESH_COOKIE_NAME, path="/auth")
    log.info("logout-all.ok user_id=%s revoked=%s", user_id, n)
    return {"ok": True, "revoked": n}
