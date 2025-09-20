from fastapi import APIRouter

from . import activity_history, rewards

router = APIRouter()

router.include_router(rewards.router)
router.include_router(activity_history.router)
