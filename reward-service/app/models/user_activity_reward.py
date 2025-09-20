from sqlalchemy import ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class UserActivityReward(Base):
    __tablename__ = "user_activity_rewards"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    activity_log_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("reward.activity_logs.id"), nullable=False, index=True
    )
    reward_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("reward.rewards.id"), nullable=False, index=True
    )

    activity_log = relationship(
        "ActivityLog", back_populates="user_activity_reward", uselist=False
    )
    reward = relationship(
        "Reward", back_populates="user_activity_reward", uselist=False
    )
