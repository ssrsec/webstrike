"""
控制台 API 依赖：Bearer JWT。
"""
from typing import Annotated, Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from core.database import db
from core.security import decode_access_token

security = HTTPBearer(auto_error=False)


async def require_console_user(
    cred: Annotated[Optional[HTTPAuthorizationCredentials], Depends(security)],
) -> str:
    if not cred or cred.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="未登录或令牌缺失",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_access_token(cred.credentials)
    if not payload or not payload.get("sub"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="令牌无效或已过期",
            headers={"WWW-Authenticate": "Bearer"},
        )
    username = str(payload["sub"])
    coll = db.get_collection("console_users")
    doc = await coll.find_one({"username": username})
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return username
