"""
Cookie 会话复用：按目标 URL 过滤、Vault 兜底
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse


def _registrable_domain_guess(host: str) -> str:
    """
    轻量猜测主域（不依赖额外库）：mail.google.com -> google.com
    对常见场景足够，用于放宽同主域子域 Cookie 复用。
    """
    h = (host or "").strip().lower().strip(".")
    if not h:
        return ""
    parts = [p for p in h.split(".") if p]
    if len(parts) < 2:
        return h
    # 近似处理少量双后缀
    if len(parts) >= 3 and parts[-2] in {"co", "com", "net", "org", "gov", "edu"} and len(parts[-1]) <= 3:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def filter_cookies_for_hostname(cookies: List[dict], hostname: str) -> List[dict]:
    hn = (hostname or "").lower().strip()
    if not hn:
        return list(cookies)
    out: List[dict] = []
    for c in cookies:
        if not isinstance(c, dict):
            continue
        dom = (c.get("domain") or "").lstrip(".").lower()
        if not dom:
            continue
        if hn == dom or hn.endswith("." + dom):
            out.append(c)
    return out


def select_cookies_for_target(
    cookies_raw: List[dict], target_url: str
) -> Tuple[List[dict], List[str]]:
    """返回要注入的 Cookie 列表与人类可读告警。"""
    warnings: List[str] = []
    parsed = urlparse(target_url.strip())
    host = (parsed.hostname or "").lower()
    if not host:
        warnings.append("无法解析目标域名，将注入全部 Cookie")
        return list(cookies_raw), warnings
    filtered = filter_cookies_for_hostname(cookies_raw, host)
    if filtered:
        # 同主域子域 Cookie 也一并放行（如 mail.google.com + accounts.google.com）
        base = _registrable_domain_guess(host)
        if not base:
            return filtered, warnings
        merged: List[dict] = []
        seen = set()
        for c in cookies_raw:
            if not isinstance(c, dict):
                continue
            dom = (c.get("domain") or "").lstrip(".").lower().strip()
            if not dom:
                continue
            include = False
            if host == dom or host.endswith("." + dom):
                include = True
            elif dom == base or dom.endswith("." + base):
                include = True
            if not include:
                continue
            name = str(c.get("name") or "").strip()
            path = str(c.get("path") or "/").strip() or "/"
            key = (name, dom, path)
            if key in seen:
                continue
            seen.add(key)
            merged.append(c)
        if len(merged) > len(filtered):
            warnings.append(
                f"已扩展注入同主域子域 Cookie（{base}），共 {len(merged)} 条"
            )
        return merged or filtered, warnings
    if cookies_raw:
        warnings.append(
            f"没有匹配「{host}」域的 Cookie，已回退为注入全部 {len(cookies_raw)} 条"
        )
        return list(cookies_raw), warnings
    return [], warnings


def _extract_cookies_from_vault_data(data: Any) -> Optional[List[dict]]:
    """兼容旧版 data.cookies 与 plan 回传 data.chain[].d.cookies。"""
    if not isinstance(data, dict):
        return None
    arr = data.get("cookies")
    if isinstance(arr, list) and len(arr) > 0:
        return arr
    chain = data.get("chain")
    if not isinstance(chain, list):
        return None
    for step in chain:
        if not isinstance(step, dict):
            continue
        inner = step.get("d")
        if isinstance(inner, dict):
            c = inner.get("cookies")
            if isinstance(c, list) and len(c) > 0:
                return c
    return None


async def latest_cookies_from_vault(
    vault_coll: Any, agent_id: str
) -> Optional[List[dict]]:
    """从 Vault 中取最近一次含 cookies 数组的回传（任务 get_cookies / plan opcode 1）。"""
    entries = await vault_coll.find({"agent_id": agent_id}).sort(
        "collected_at", -1
    ).limit(400).to_list(length=400)
    for entry in entries:
        data = entry.get("data")
        found = _extract_cookies_from_vault_data(data)
        if found:
            return found
    return None


def _sanitize_headers_map(h: Any) -> Optional[Dict[str, str]]:
    if not isinstance(h, dict):
        return None
    out: Dict[str, str] = {}
    for k, v in h.items():
        ks = str(k or "").strip()
        if not ks:
            continue
        out[ks] = str(v or "")
    return out or None


def _extract_headers_from_vault_data(data: Any) -> Optional[Dict[str, str]]:
    """兼容 data.request_headers / data.headers 与 plan 回传 data.chain[].d.*。"""
    if not isinstance(data, dict):
        return None
    for top_key in ("request_headers", "headers", "latest_headers"):
        got = _sanitize_headers_map(data.get(top_key))
        if got:
            return got
    chain = data.get("chain")
    if not isinstance(chain, list):
        return None
    for step in chain:
        if not isinstance(step, dict):
            continue
        inner = step.get("d")
        if not isinstance(inner, dict):
            continue
        for k in ("request_headers", "headers", "latest_headers"):
            got = _sanitize_headers_map(inner.get(k))
            if got:
                return got
        items = inner.get("items")
        if isinstance(items, list):
            for it in items:
                if not isinstance(it, dict):
                    continue
                got = _sanitize_headers_map(it.get("headers"))
                if got:
                    return got
    return None


async def latest_request_headers_from_vault(
    vault_coll: Any, agent_id: str
) -> Optional[Dict[str, str]]:
    """从 Vault 中取最近一次含 request headers 的回传。"""
    entries = await vault_coll.find({"agent_id": agent_id}).sort(
        "collected_at", -1
    ).limit(400).to_list(length=400)
    for entry in entries:
        data = entry.get("data")
        found = _extract_headers_from_vault_data(data)
        if found:
            return found
    return None


def _extract_storage_from_vault_data(data: Any) -> Optional[Dict[str, Any]]:
    """
    兼容 get_storage 结果：
    - data.localStorage / data.sessionStorage
    - plan 回传 data.chain[].d.localStorage / .sessionStorage
    """
    if not isinstance(data, dict):
        return None

    def pick(obj: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        ls = obj.get("localStorage")
        ss = obj.get("sessionStorage")
        out: Dict[str, Any] = {}
        if isinstance(ls, dict):
            out["localStorage"] = {str(k): str(v) for k, v in ls.items()}
        if isinstance(ss, dict):
            out["sessionStorage"] = {str(k): str(v) for k, v in ss.items()}
        if out:
            return out
        return None

    top = pick(data)
    if top:
        return top

    chain = data.get("chain")
    if not isinstance(chain, list):
        return None
    for step in chain:
        if not isinstance(step, dict):
            continue
        inner = step.get("d")
        if isinstance(inner, dict):
            got = pick(inner)
            if got:
                return got
    return None


async def latest_storage_from_vault(
    vault_coll: Any, agent_id: str
) -> Optional[Dict[str, Any]]:
    """从 Vault 中取最近一次含 local/session storage 的回传。"""
    entries = await vault_coll.find({"agent_id": agent_id}).sort(
        "collected_at", -1
    ).limit(400).to_list(length=400)
    for entry in entries:
        data = entry.get("data")
        found = _extract_storage_from_vault_data(data)
        if found:
            return found
    return None


def normalize_target_url(url: str) -> str:
    u = (url or "").strip()
    if not u:
        return u
    if "://" not in u:
        u = "https://" + u
    try:
        p = urlparse(u)
        host = (p.hostname or "").lower().strip()
        # Gmail 常见误填：workspace.google.com/intl/xx/gmail（营销页），会直接落到未登录界面。
        # 统一规范到真正邮箱入口，便于复用 mail.google.com 体系 cookie。
        if host == "workspace.google.com" and "/gmail" in (p.path or "").lower():
            return "https://mail.google.com/mail/u/0/"
        if host == "mail.google.com":
            path = (p.path or "/").rstrip("/") or "/"
            if path == "/":
                return "https://mail.google.com/mail/u/0/"
    except Exception:
        pass
    return u
