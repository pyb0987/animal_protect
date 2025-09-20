import logging

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.password import hash_password
from app.models.user import User
from app.shared.get_db import get_db

log = logging.getLogger(__name__)
router = APIRouter()


class SignUpRequest(BaseModel):
    email: EmailStr
    password: str


class SignUpResponse(BaseModel):
    signed_up: bool
    user_id: str
    email: EmailStr


@router.post(
    "/sign-up", response_model=SignUpResponse, status_code=status.HTTP_201_CREATED
)
def sign_up(payload: SignUpRequest, db: Session = Depends(get_db)):
    email_norm = payload.email.lower()

    exists = db.scalar(select(User.id).where(func.lower(User.email) == email_norm))
    if exists:
        raise HTTPException(status_code=409, detail="Email already registered")

    user = User(
        email=email_norm,
        hashed_password=hash_password(payload.password),
    )

    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email already registered")
    db.refresh(user)
    log.info("sign_up success user_id=%s email=%s", user.id, user.email)

    return SignUpResponse(signed_up=True, user_id=str(user.id), email=user.email)
