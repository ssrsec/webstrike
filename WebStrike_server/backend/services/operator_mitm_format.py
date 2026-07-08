"""operator_mitm 桥接 JSON 与 Agent proxy_response 的格式转换。"""
from __future__ import annotations

import base64
import json
import logging
import re
from typing import Any, Dict, List
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

_MAX_INJECT_BYTES = 1 * 1024 * 1024


def normalize_operator_mitm_agent_response(data: Dict[str, Any]) -> Dict[str, Any]:
    """将 Agent proxy_response 转为 MITM 桥接 JSON。"""
    if not data.get("success"):
        return {
            "ok": False,
            "status": 0,
            "headers": [],
            "body": "",
            "body_b64": "",
            "error": str(data.get("error") or "upstream_error"),
        }
    status = int(data.get("status") or 0)
    hdr_obj = data.get("headers") or {}
    headers: List[List[str]] = []
    if isinstance(hdr_obj, dict):
        for k, v in hdr_obj.items():
            headers.append([str(k), str(v)])
    body = data.get("body")
    b64 = data.get("body_b64")
    text = body if isinstance(body, str) else ""
    if isinstance(b64, str) and b64:
        return {
            "ok": True,
            "status": status,
            "headers": headers,
            "body": "",
            "body_b64": b64,
            "error": "",
        }
    return {
        "ok": True,
        "status": status,
        "headers": headers,
        "body": text,
        "body_b64": "",
        "error": "",
    }


# --------------- storage injection helpers ---------------

_HEAD_RE = re.compile(r"(<head[^>]*>)", re.IGNORECASE)
_HTML_RE = re.compile(r"(<html[^>]*>)", re.IGNORECASE)
_CSP_KEYS = frozenset({
    "content-security-policy",
    "content-security-policy-report-only",
    "x-content-security-policy",
})


def is_html_response(normalized: Dict[str, Any]) -> bool:
    if not normalized.get("ok") or normalized.get("status") != 200:
        return False
    for k, v in normalized.get("headers", []):
        if k.lower() == "content-type" and "text/html" in v.lower():
            return True
    return False


def extract_origin(url: str) -> str:
    p = urlparse(url)
    if not p.hostname:
        return ""
    port_part = f":{p.port}" if p.port and p.port not in (80, 443) else ""
    return f"{p.scheme}://{p.hostname}{port_part}"


def inject_storage_into_response(
    normalized: Dict[str, Any],
    storage_data: Dict[str, Any],
) -> Dict[str, Any]:
    """将 localStorage/sessionStorage 注入 HTML 响应，返回修改后的 normalized dict。"""
    ls = storage_data.get("localStorage") or {}
    ss = storage_data.get("sessionStorage") or {}
    if not ls and not ss:
        return normalized

    payload = json.dumps({"l": ls, "s": ss}, ensure_ascii=True, separators=(",", ":"))
    if len(payload) > _MAX_INJECT_BYTES:
        logger.debug("storage inject skip: payload %d bytes exceeds limit", len(payload))
        return normalized

    script = (
        "<script>"
        "(function(){var d=" + payload + ";"
        "try{for(var k in d.l)localStorage.setItem(k,d.l[k])}catch(e){}"
        "try{for(var k in d.s)sessionStorage.setItem(k,d.s[k])}catch(e){}"
        "})();"
        "</script>"
    )

    body_b64 = normalized.get("body_b64", "")
    body_text = normalized.get("body", "")
    try:
        if body_b64:
            html = base64.b64decode(body_b64).decode("utf-8", errors="replace")
        else:
            html = body_text
    except Exception:
        return normalized

    html = _inject_before_scripts(html, script)

    hdrs = [[k, v] for k, v in normalized.get("headers", [])
            if k.lower() not in _CSP_KEYS and k.lower() != "content-length"]

    encoded = base64.b64encode(html.encode("utf-8")).decode("ascii")
    out = dict(normalized)
    out["body_b64"] = encoded
    out["body"] = ""
    out["headers"] = hdrs
    return out


def _inject_before_scripts(html: str, script: str) -> str:
    m = _HEAD_RE.search(html)
    if m:
        pos = m.end()
        return html[:pos] + script + html[pos:]
    m = _HTML_RE.search(html)
    if m:
        pos = m.end()
        return html[:pos] + "<head>" + script + "</head>" + html[pos:]
    return script + html
