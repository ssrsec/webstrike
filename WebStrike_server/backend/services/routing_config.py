"""
MITM 直出路由规则管理 — 规则存储在 system_configs 集合，管理员可在线编辑。
下载 MITM 工具包时从 DB 取最新规则注入 builtin_routes.json。
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from core.database import db

logger = logging.getLogger(__name__)

_CFG_KEY = "mitm_routing_rules"

_SEED_PATH = Path(__file__).resolve().parent.parent.parent / "operator_mitm_proxy" / "builtin_routes.json"


def _load_seed() -> dict[str, Any]:
    try:
        return json.loads(_SEED_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


_DEFAULT_RULES: dict[str, Any] = _load_seed()


async def ensure_routing_config() -> None:
    coll = db.get_collection("system_configs")
    await coll.update_one(
        {"_id": _CFG_KEY},
        {"$setOnInsert": {"rules": _DEFAULT_RULES}},
        upsert=True,
    )


async def get_routing_rules() -> dict[str, Any]:
    coll = db.get_collection("system_configs")
    doc = await coll.find_one({"_id": _CFG_KEY})
    return doc.get("rules", _DEFAULT_RULES) if doc else _DEFAULT_RULES


async def update_routing_rules(rules: dict[str, Any]) -> dict[str, Any]:
    coll = db.get_collection("system_configs")
    await coll.update_one(
        {"_id": _CFG_KEY},
        {"$set": {"rules": rules}},
        upsert=True,
    )
    return rules
