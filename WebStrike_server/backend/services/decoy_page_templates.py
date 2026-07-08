"""
根路径伪装页：自定义模板存 MongoDB `decoy_page_templates`；
站点字段 `decoy_template` 为 `nginx` 或模板文档 ObjectId 字符串。
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple

from bson import ObjectId

from core.database import db
from routers.decoy_templates import _ROOT_DECOY_HTML_NGINX

MAX_DECOY_HTML_BYTES = 512 * 1024
MAX_DECOY_NAME_LEN = 80


def coerce_legacy_decoy_template_key(raw: str) -> str:
    """历史 apache/iis 已废弃，统一按 nginx 处理。"""
    s = (raw or "nginx").strip().lower() or "nginx"
    if s in ("apache", "iis"):
        return "nginx"
    return s


def validate_decoy_template_selector_format(dt: str) -> bool:
    s = (dt or "").strip().lower()
    if s == "nginx":
        return True
    return ObjectId.is_valid(s)


def validate_decoy_html_document(html: str) -> Tuple[bool, str]:
    t = (html or "").strip()
    if not t:
        return False, "HTML 内容不能为空"
    if len(t.encode("utf-8")) > MAX_DECOY_HTML_BYTES:
        return False, f"HTML 过长（最大 {MAX_DECOY_HTML_BYTES // 1024}KB）"
    if "<" not in t or ">" not in t:
        return False, "内容需为单个 HTML 文档（须包含标签）"
    return True, ""


async def decoy_template_doc_exists(template_id: str) -> bool:
    if not ObjectId.is_valid(template_id):
        return False
    coll = db.get_collection("decoy_page_templates")
    return await coll.find_one({"_id": ObjectId(template_id)}, {"_id": 1}) is not None


async def normalize_decoy_template_for_api(raw: str) -> str:
    """
    对外返回的当前选用模板键：nginx，或仍存在的自定义模板 id；否则 nginx。
    """
    s = coerce_legacy_decoy_template_key(raw)
    if s == "nginx":
        return "nginx"
    if await decoy_template_doc_exists(s):
        return s
    return "nginx"


async def resolve_decoy_html(stored_template: str) -> str:
    """根据站点配置解析最终返回的 HTML。"""
    s = coerce_legacy_decoy_template_key(stored_template)
    if s == "nginx":
        return _ROOT_DECOY_HTML_NGINX
    if ObjectId.is_valid(s):
        coll = db.get_collection("decoy_page_templates")
        doc = await coll.find_one({"_id": ObjectId(s)})
        if doc and isinstance(doc.get("html"), str) and doc["html"].strip():
            return doc["html"].strip()
    return _ROOT_DECOY_HTML_NGINX


async def migrate_legacy_decoy_template_keys() -> None:
    """将已废弃的 apache/iis 写回 nginx。"""
    coll = db.get_collection("console_site_settings")
    doc = await coll.find_one({"_id": "default"})
    if not doc:
        return
    dt = str(doc.get("decoy_template") or "").strip().lower()
    if dt in ("apache", "iis"):
        now_ts = datetime.now(timezone.utc).timestamp()
        await coll.update_one(
            {"_id": "default"},
            {"$set": {"decoy_template": "nginx", "updated_at": now_ts}},
        )


def decoy_template_to_summary(doc: Dict[str, Any]) -> Dict[str, Any]:
    oid = doc.get("_id")
    tid = str(oid) if oid is not None else ""
    return {
        "id": tid,
        "name": str(doc.get("name") or "").strip() or tid,
        "updated_at": doc.get("updated_at"),
        "updated_by": doc.get("updated_by"),
    }
