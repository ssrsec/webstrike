"""
AGENT_TRANSPORT_ENC=true 且未配置 AGENT_TRANSPORT_KEY_B64 时，
在 MongoDB runtime_settings 中持久化随机 32 字节密钥，并注入 agent_transport_crypto。
"""
from __future__ import annotations

import base64
import secrets
import time
from typing import Optional

from core.config import settings
from core.database import Database


def _decode_b64_32(b64s: str) -> Optional[bytes]:
    raw = (b64s or "").strip()
    if not raw:
        return None
    try:
        k = base64.b64decode(raw, validate=True)
    except Exception:
        return None
    if len(k) != 32:
        return None
    return k


async def init_runtime_agent_transport_key() -> None:
    """
    在 db.connect() 之后调用：配置项 AGENT_TRANSPORT_KEY_B64 优先；否则读库或生成并 upsert。
    """
    from services.agent_transport_crypto import set_runtime_transport_key_bytes

    if not getattr(settings, "AGENT_TRANSPORT_ENC", False):
        set_runtime_transport_key_bytes(None)
        return

    env_raw = (settings.AGENT_TRANSPORT_KEY_B64 or "").strip()
    if env_raw:
        kb = _decode_b64_32(env_raw)
        if kb is None:
            print(
                "AGENT_TRANSPORT_ENC=true 但 AGENT_TRANSPORT_KEY_B64 无效（须为标准 Base64 的 32 字节）"
            )
            set_runtime_transport_key_bytes(None)
            return
        set_runtime_transport_key_bytes(None)  # 走 settings，运行时缓存不用
        print("Agent HTTP 传输加密：使用配置项 AGENT_TRANSPORT_KEY_B64")
        return

    if Database.database is None:
        set_runtime_transport_key_bytes(None)
        return

    col = Database.database["runtime_settings"]
    doc = await col.find_one({"_id": "agent_transport"})
    key_b64 = ""
    if doc and isinstance(doc.get("key_b64"), str):
        key_b64 = doc["key_b64"].strip()

    kb = _decode_b64_32(key_b64)
    if kb is None:
        kb = secrets.token_bytes(32)
        key_b64 = base64.b64encode(kb).decode("ascii")
        await col.update_one(
            {"_id": "agent_transport"},
            {
                "$set": {
                    "key_b64": key_b64,
                    "updated_at": time.time(),
                }
            },
            upsert=True,
        )
        print("Agent HTTP 传输加密：已在 MongoDB runtime_settings 自动生成并保存密钥")
    else:
        print("Agent HTTP 传输加密：使用 MongoDB runtime_settings 中已存密钥")

    set_runtime_transport_key_bytes(kb)
