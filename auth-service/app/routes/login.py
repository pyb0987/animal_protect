import logging

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.jwt import (
    create_access_token,
    generate_refresh_token,
    hash_refresh_token,
    refresh_expiry,
)
from app.core.password import verify_password
from app.core.settings import settings
from app.models.session import Session as SessionModel
from app.models.user import User
from app.shared.get_db import get_db

router = APIRouter()
log = logging.getLogger(__name__)

REFRESH_COOKIE_NAME = "refresh_token"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "Bearer"


@router.post("/login", response_model=LoginResponse)
def login(
    req: Request, res: Response, payload: LoginRequest, db: Session = Depends(get_db)
):
    email = payload.email.lower()
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    if not user or not verify_password(payload.password, user.hashed_password):
        log.info(
            "login.fail email=%s ip=%s", email, req.client.host if req.client else "-"
        )
        raise HTTPException(status_code=401, detail="Invalid credentials")

    # 새 리프레시 토큰 발급 + 세션 보관(해시 저장)
    refresh_plain = generate_refresh_token()
    refresh_hash = hash_refresh_token(refresh_plain)

    sess = SessionModel(
        user_id=str(user.id),
        refresh_token_hash=refresh_hash,
        expires_at=refresh_expiry(),
        user_agent=req.headers.get("user-agent"),
        ip_address=req.headers.get(
            "x-forwarded-for", (req.client.host if req.client else None)
        ),
    )
    db.add(sess)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=500, detail="Failed to create session")
    db.refresh(sess)

    access = create_access_token(sub=str(user.id), uid=str(user.id), roles=[])

    max_age = 60 * 60 * 24 * settings.JWT_REFRESH_TTL_DAYS
    res.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_plain,
        httponly=True,
        secure=True,  # HTTPS 필수 환경에서 True
        samesite="lax",  # 크로스 사이트 요구에 따라 "strict"/"none" 선택
        max_age=max_age,
        path="/auth",  # 리프레시 관련 경로만 쿠키 자동 송신
    )

    log.info("login.ok uid=%s sid=%s", user.id, sess.id)
    return LoginResponse(access_token=access)
