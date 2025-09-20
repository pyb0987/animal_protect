import logging
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import ActivityLog, Reward, UserActivityReward, UserRewardLock

log = logging.getLogger(__name__)
# 보상 규칙 정의
# 수가 많이 늘면 DB 테이블로 관리하는 방안도 고려
reward_rules = [
    {
        "name": "동물 보호소 봉사활동 3회",
        "activity_type": "animal_shelter_volunteer",
        "required_count": 3,
        "points": 50,
        "max_claims": 4,
    },
    {
        "name": "동물 입양 활동",
        "activity_type": "animal_adoption",
        "required_count": 1,
        "points": 500,
        "max_claims": 4,
    },
]


def _get_user_lock(db: Session, user_id: int) -> None:
    """사용자별 작업 직렬화를 위한 잠금을 획득합니다."""
    upsert_stmt = (
        insert(UserRewardLock).values(user_id=user_id).on_conflict_do_nothing()
    )
    db.execute(upsert_stmt)

    db.query(UserRewardLock).filter(
        UserRewardLock.user_id == user_id
    ).with_for_update().one()
    log.debug(f"Lock acquired for user_id={user_id}")


def _get_existing_reward_counts(db: Session, user_id: int) -> dict:
    """사용자의 기존 보상 수령 횟수를 타입별로 집계합니다."""
    stmt = (
        select(Reward.type, func.count(Reward.id).label("count"))
        .filter(Reward.user_id == user_id)
        .group_by(Reward.type)
    )
    return {r.type: r.count for r in db.execute(stmt).all()}


def _get_unclaimed_activities(
    db: Session, user_id: int, start_from: datetime
) -> list[ActivityLog]:
    """사용자의 미사용 활동 로그를 조회합니다."""
    stmt = (
        select(ActivityLog)
        .filter(
            ActivityLog.user_id == user_id,
            ActivityLog.created_at >= start_from,
            ~ActivityLog.user_activity_reward.any(),
        )
        .order_by(ActivityLog.created_at.asc())
        .with_for_update()  # 동시성 제어를 위해 잠금
    )
    return db.execute(stmt).scalars().all()


def _create_rewards_and_links(
    db: Session,
    user_id: int,
    new_rewards_to_create: list[Reward],
    activities_to_link: list[tuple[Reward, list[ActivityLog]]],
) -> list[Reward]:
    """새로운 보상과 활동-보상 링크를 생성합니다."""
    if not new_rewards_to_create:
        return []

    db.add_all(new_rewards_to_create)
    db.flush()  # 모든 Reward 객체의 ID를 받아오기 위해 단 한번 flush

    links_to_create = []
    for reward_obj, activity_list in activities_to_link:
        for activity in activity_list:
            links_to_create.append(
                UserActivityReward(reward=reward_obj, activity_log=activity)
            )
    db.add_all(links_to_create)
    return new_rewards_to_create


def claim_all_rewards_for_user(user_id: int, db: Session) -> list[Reward]:
    """한 사용자에 대한 모든 보상 청구 로직을 처리하는 메인 함수

    - 1주일 이내의 활동만 청구할 수 있습니다.
    - 활동 유형과 규칙에 따라 보상을 지급합니다.
    - 한 활동에 대해 최대 4회까지 보상을 청구할 수 있습니다.
    - 모든 타입별로 최대 4회까지 가능한 보상을 한 번에 청구합니다.

    - 모든 기간에 대해 최대 4회까지 보상을 청구할 수 있다고 해석
    """

    start_from = datetime.now(timezone.utc) - timedelta(days=7)
    with db.begin():
        _get_user_lock(db, user_id)
        existing_reward_counts = _get_existing_reward_counts(db, user_id)
        unclaimed_activities = _get_unclaimed_activities(db, user_id, start_from)

        activities_by_type = defaultdict(list)
        for act in unclaimed_activities:
            activities_by_type[act.type].append(act)

        new_rewards_to_create = []
        activities_to_link = []

        # 보상 규칙에 따라 청구 가능한 보상 계산
        for rule in reward_rules:
            activity_type = rule["activity_type"]
            already_claimed = existing_reward_counts.get(activity_type, 0)
            if already_claimed >= rule["max_claims"]:
                continue

            remaining_slots = rule["max_claims"] - already_claimed
            usable_activities = activities_by_type.get(activity_type, [])
            num_to_claim_now = min(
                remaining_slots, len(usable_activities) // rule["required_count"]
            )

            if num_to_claim_now > 0:
                activities_to_use = usable_activities[
                    : num_to_claim_now * rule["required_count"]
                ]
                for i in range(num_to_claim_now):
                    new_reward = Reward(
                        user_id=user_id,
                        points=rule["points"],
                        type=activity_type,
                        description=rule["name"],
                    )
                    new_rewards_to_create.append(new_reward)

                    start_idx = i * rule["required_count"]
                    end_idx = (i + 1) * rule["required_count"]
                    activities_for_this_reward = activities_to_use[start_idx:end_idx]
                    activities_to_link.append((new_reward, activities_for_this_reward))
        return _create_rewards_and_links(
            db, user_id, new_rewards_to_create, activities_to_link
        )
