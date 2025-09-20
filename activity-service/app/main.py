from fastapi import FastAPI

from app.logging_config import setup_logging
from app.middlewares.logging_middleware import AccessLogMiddleware
from app.routes.index import router as activities_router

setup_logging()
app = FastAPI(title="activity-service")
app.add_middleware(AccessLogMiddleware)


@app.get("/health")
def health():
    return {"ok": True}


app.include_router(activities_router, prefix="/activities", tags=["activities"])
