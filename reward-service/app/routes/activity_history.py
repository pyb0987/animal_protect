import logging
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.activity_log import ActivityLog
from app.models.user_activity_reward import UserActivityReward
from app.shared.current_user_id import current_user_id
from app.shared.get_db import get_db

log = logging.getLogger(__name__)
router = APIRouter()


class UserActivityHistoryResponse(BaseModel):
    id: int
    type: str
    created_at: datetime
    is_claimed: bool


@router.get(
    "/activity-history",
    response_model=list[UserActivityHistoryResponse],
    status_code=status.HTTP_200_OK,
)
def get_activity_history(
    db: Session = Depends(get_db),
    user_id: str = Depends(current_user_id),
    days: int = 7,
    limit: int = 50,
    offset: int = 0,
):
    """
    사용자의 최근 활동 내역 조회
    - days: 최근 며칠간의 활동 내역을 조회할지 지정 (기본값: 7)
    - limit: 한 번에 조회할 활동 내역의 최대 개수 (기본값: 50)
    - offset: 조회 시작 위치 (기본값: 0)
    """
    if days <= 0:
        raise HTTPException(status_code=400, detail="days must be a positive integer")
    if limit <= 0 or limit > 100:
        raise HTTPException(status_code=400, detail="limit must be between 1 and 100")
    if offset < 0:
        raise HTTPException(status_code=400, detail="offset must be non-negative")

    start_from: datetime = datetime.now(timezone.utc) - timedelta(days=days)

    log.info(
        "Fetching activity history for user_id=%s from %s",
        user_id,
        start_from.isoformat(),
    )

    stmt = (
        select(ActivityLog, UserActivityReward.id)
        .outerjoin(ActivityLog.user_activity_reward)
        .filter(
            ActivityLog.user_id == user_id,
            ActivityLog.created_at >= start_from,
        )
        .order_by(ActivityLog.created_at.desc())
        .limit(limit)
        .offset(offset)
    )

    result_iterator = db.execute(stmt)

    query_results = result_iterator.all()

    response_data = []
    for activity_log, reward_id in query_results:
        response_data.append(
            UserActivityHistoryResponse(
                id=activity_log.id,
                type=activity_log.type,
                created_at=activity_log.created_at,
                is_claimed=(reward_id is not None),
            )
        )

    return response_data
