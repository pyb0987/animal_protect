from sqlalchemy import Integer
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class UserRewardLock(Base):
    __tablename__ = "user_reward_locks"
    user_id: Mapped[int] = mapped_column(Integer, primary_key=True)
