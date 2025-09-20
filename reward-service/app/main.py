from fastapi import FastAPI

from app.logging_config import setup_logging
from app.middlewares.logging_middleware import AccessLogMiddleware
from app.routes.index import router as rewards_router

setup_logging()
app = FastAPI(title="reward-service")
app.add_middleware(AccessLogMiddleware)


@app.get("/health")
def health():
    return {"ok": True}


app.include_router(rewards_router, prefix="/rewards", tags=["rewards"])
