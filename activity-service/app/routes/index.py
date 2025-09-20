from datetime import datetime
from enum import Enum

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.messaging.publisher import publish_event
from app.models.activity import Activity
from app.shared.correlation_id import correlation_id_var
from app.shared.current_user_id import current_user_id
from app.shared.get_db import get_db

router = APIRouter()


class ActivityType(str, Enum):
    ANIMAL_SHELTER_VOLUNTEER = "animal_shelter_volunteer"
    ANIMAL_ADOPTION = "animal_adoption"


class UserActivityCreate(BaseModel):
    type: ActivityType
    description: str | None = None
    created_at: datetime | None = None


class UserActivityResponse(BaseModel):
    id: int
    user_id: int
    type: ActivityType
    description: str | None = None
    created_at: datetime | None = None


@router.post(
    "",
    response_model=UserActivityResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_user_activity(
    payload: UserActivityCreate,
    db: Session = Depends(get_db),
    uid: str = Depends(current_user_id),
):
    activity = Activity(
        user_id=int(uid),
        type=payload.type,
        description=payload.description,
        created_at=payload.created_at,
    )
    db.add(activity)
    db.commit()
    db.refresh(activity)

    # DB 저장 후 이벤트 발행
    event_payload = {
        "id": activity.id,
        "user_id": activity.user_id,
        "type": activity.type,
        "created_at": activity.created_at,
        "description": activity.description,
    }
    corr_id = correlation_id_var.get()
    publish_event(event_payload, event_type="activity.created", correlation_id=corr_id)

    return UserActivityResponse(
        id=activity.id,
        user_id=activity.user_id,
        type=activity.type,
        description=activity.description,
        created_at=activity.created_at,
    )
