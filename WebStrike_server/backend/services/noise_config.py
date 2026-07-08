"""
Agent 噪声过滤规则管理 — 规则存储在 system_configs 集合，可通过管理 API 在线维护。
Agent 在心跳时获取最新规则并缓存在内存中。
"""
from __future__ import annotations

import hashlib
import json
import logging
from typing import Any

from core.database import db

logger = logging.getLogger(__name__)

_CFG_KEY = "agent_noise_rules"

_DEFAULT_NOISE_RULES: dict[str, Any] = {
    "hosts": [
        "content-autofill.googleapis.com", "clients1.google.com", "apis.google.com",
        "appsgrowthpromo-pa.clients6.google.com", "taskassist-pa.clients6.google.com",
        "mail-ads.google.com", "c.live.com", "arc.msn.com", "msft-ssp.adnxs.com",
        "loki.delve.office.com", "titles.prod.mos.microsoft.com",
        "sp1.baidu.com", "mbd.baidu.com", "hectorstatic.baidu.com", "fclick.baidu.com",
        "fc1tn.baidu.com", "nsclick.baidu.com", "xlab.baidu.com", "wappass.baidu.com",
        "gimg3.baidu.com", "img0.baidu.com", "img1.baidu.com", "img2.baidu.com",
        "t9.baidu.com", "m.baidu.com", "gips2.baidu.com", "hpd.baidu.com",
    ],
    "host_prefixes": ["lp-push-server", "localhost."],
    "path_markers": [
        "/jserror", "/gen_204", "/collect?", "/beacon", "/__utm",
        "/telemetry", "/checkbuild?", "/OneCollector/", "/v.gif", "/w.gif", "/mwb2.gif",
    ],
    "special": [
        {"host": "play.google.com", "path_prefix": "/log"}
    ],
}

_cached_hash: str = ""
_cached_rules: dict[str, Any] = {}


def _rules_hash(rules: dict) -> str:
    raw = json.dumps(rules, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


async def ensure_noise_config() -> None:
    coll = db.get_collection("system_configs")
    await coll.update_one(
        {"_id": _CFG_KEY},
        {"$setOnInsert": {"rules": _DEFAULT_NOISE_RULES}},
        upsert=True,
    )


async def get_noise_rules() -> dict[str, Any]:
    global _cached_hash, _cached_rules
    coll = db.get_collection("system_configs")
    doc = await coll.find_one({"_id": _CFG_KEY})
    rules = doc.get("rules", _DEFAULT_NOISE_RULES) if doc else _DEFAULT_NOISE_RULES
    _cached_rules = rules
    _cached_hash = _rules_hash(rules)
    return rules


async def get_noise_rules_with_hash() -> tuple[dict[str, Any], str]:
    rules = await get_noise_rules()
    return rules, _cached_hash


async def update_noise_rules(rules: dict[str, Any]) -> dict[str, Any]:
    global _cached_hash, _cached_rules
    coll = db.get_collection("system_configs")
    await coll.update_one(
        {"_id": _CFG_KEY},
        {"$set": {"rules": rules}},
        upsert=True,
    )
    _cached_rules = rules
    _cached_hash = _rules_hash(rules)
    return rules
