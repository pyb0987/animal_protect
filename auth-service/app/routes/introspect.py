from typing import Optional

from fastapi import APIRouter, Header, HTTPException, Query, Response

from app.core.jwt import verify_token

router = APIRouter()


@router.get("/introspect")
def introspect(
    authorization: str = Header(default=""), scope: Optional[str] = Query(None)
):
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="missing bearer")
    token = authorization.split(" ", 1)[1]

    try:
        payload = verify_token(token)
    except Exception:
        raise HTTPException(status_code=401, detail="invalid token")

    if scope:
        roles = set(payload.get("roles") or [])
        scopes = set(payload.get("scp") or payload.get("scopes") or [])
        if scope not in roles and scope not in scopes:
            raise HTTPException(status_code=403, detail="insufficient scope")

    resp = Response(status_code=200)
    uid = str(payload.get("uid") or payload.get("sub") or "")
    resp.headers["X-User-Id"] = uid
    if payload.get("roles"):
        resp.headers["X-User-Roles"] = ",".join(payload["roles"])
    if payload.get("scp") or payload.get("scopes"):
        resp.headers["X-User-Scopes"] = ",".join(
            payload.get("scp") or payload.get("scopes")
        )
    return resp
