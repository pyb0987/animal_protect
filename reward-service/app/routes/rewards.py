import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import DBAPIError, OperationalError
from sqlalchemy.orm import Session

from app.core.rewards import claim_all_rewards_for_user
from app.shared.current_user_id import current_user_id
from app.shared.get_db import get_db

log = logging.getLogger(__name__)
router = APIRouter()


@router.post("/claim")
def claim_rewards(
    user_id: str = Depends(current_user_id), db: Session = Depends(get_db)
):

    try:
        newly_claimed_rewards = claim_all_rewards_for_user(user_id, db)
        if not newly_claimed_rewards:
            return {"message": "No new rewards to claim."}

        return {
            "message": "Rewards claimed successfully!",
            "claimed_count": len(newly_claimed_rewards),
        }

    except HTTPException:
        raise  # HTTP 예외는 그대로 전달
    except DBAPIError as e:
        log.exception("Database error during reward claiming:", e)
        if e.orig and hasattr(e.orig, "pgcode") and e.orig.pgcode == "40P01":
            raise HTTPException(
                status_code=409,
                detail="Could not acquire lock for reward claiming. Please try again.",
            )
        else:
            raise HTTPException(
                status_code=500,
                detail="A database error occurred during reward processing.",
            )
    except OperationalError as e:
        log.exception("Operational error during reward claiming:", e)
        raise HTTPException(
            status_code=500,
            detail="An operational error occurred during reward processing.",
        )
