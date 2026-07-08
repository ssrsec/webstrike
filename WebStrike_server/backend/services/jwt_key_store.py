"""
控制台 JWT 签名密钥：环境变量 JWT_SECRET_KEY 优先；否则在 MongoDB runtime_settings
中持久化随机 32 字节密钥，保证多 worker 一致、重启后已签发令牌仍有效。
启动时由 main.lifespan 调用 init_runtime_jwt_key() 装载，运行时通过 get_jwt_secret_key() 读取。
"""
from __future__ import annotations

import secrets
import time
from typing import Optional

from core.config import settings
from core.database import Database

_runtime_key: Optional[str] = None


def get_jwt_secret_key() -> str:
    """返回当前生效的 JWT 密钥：环境变量优先，其次启动时装载的运行时密钥。"""
    env = (settings.JWT_SECRET_KEY or "").strip()
    if env:
        return env
    if _runtime_key:
        return _runtime_key
    # 未装载（不应发生，lifespan 已先于请求执行）：进程内临时随机，避免启动期报错
    return secrets.token_hex(32)


async def init_runtime_jwt_key() -> None:
    """在 db.connect() 之后调用：解析或生成并持久化 JWT 密钥。"""
    global _runtime_key
    env = (settings.JWT_SECRET_KEY or "").strip()
    if env:
        _runtime_key = None  # 走环境变量
        return
    if Database.database is None:
        _runtime_key = secrets.token_hex(32)
        return
    col = Database.database["runtime_settings"]
    doc = await col.find_one({"_id": "jwt"})
    key = ""
    if doc and isinstance(doc.get("key"), str):
        key = doc["key"].strip()
    if len(key) != 64:  # 32 字节十六进制
        key = secrets.token_hex(32)
        await col.update_one(
            {"_id": "jwt"},
            {"$set": {"key": key, "updated_at": time.time()}},
            upsert=True,
        )
    _runtime_key = key
