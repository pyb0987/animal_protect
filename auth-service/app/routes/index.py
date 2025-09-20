from fastapi import APIRouter

from . import introspect, login, refresh, signup

router = APIRouter()

router.include_router(introspect.router)
router.include_router(signup.router)
router.include_router(login.router)
router.include_router(refresh.router)
