"""
噪音请求过滤：规则从同目录 noise_rules.json 加载，逻辑分四层。
命中后由代理直接返回 204，不进入 Agent 管线。
"""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from operator_mitm_proxy.routing_policy import DirectRoutingPolicy

logger = logging.getLogger(__name__)

_RULES_PATH = Path(__file__).with_name("noise_rules.json")


def _load_rules() -> dict:
    try:
        return json.loads(_RULES_PATH.read_text(encoding="utf-8"))
    except Exception as e:
        logger.warning("noise_rules.json load failed: %s", e)
        return {}


_R = _load_rules()
_HOSTS_EXACT: frozenset[str] = frozenset(_R.get("hosts_exact", []))
_HOST_SUFFIXES: tuple[str, ...] = tuple(_R.get("host_suffixes", []))
_PATH_MARKERS: tuple[str, ...] = tuple(_R.get("path_markers", []))
_SUBDOMAIN_PFXS: tuple[str, ...] = tuple(_R.get("subdomain_prefixes", []))
_HOST_KW_RE: re.Pattern | None = None
_PATH_PAT_RE: re.Pattern | None = None

_kw = _R.get("host_keywords", [])
if _kw:
    _HOST_KW_RE = re.compile("|".join(re.escape(k) if "." in k else k for k in _kw), re.I)

_pp = _R.get("path_patterns_regex", [])
if _pp:
    _PATH_PAT_RE = re.compile("(?:" + "|".join(_pp) + ")", re.I)

_SPECIAL: list[dict] = _R.get("special_rules", [])


def is_noise_request(
    host: str,
    path: str,
    policy: "DirectRoutingPolicy | None" = None,
) -> bool:
    h = (host or "").lower().strip()
    if ":" in h:
        h = h.rsplit(":", 1)[0]

    if h in _HOSTS_EXACT:
        return True
    for sfx in _HOST_SUFFIXES:
        if h.endswith(sfx) or h == sfx.lstrip("."):
            return True
    for mk in _PATH_MARKERS:
        if mk in path:
            return True

    for pfx in _SUBDOMAIN_PFXS:
        if h.startswith(pfx):
            return True
    if _HOST_KW_RE and _HOST_KW_RE.search(h):
        return True
    if _PATH_PAT_RE and _PATH_PAT_RE.search(path):
        return True

    for rule in _SPECIAL:
        he = rule.get("host_exact")
        hs = rule.get("host_suffix")
        pc = rule.get("path_contains", [])
        match_host = False
        if he and h == he:
            match_host = True
        elif hs and h.endswith(hs):
            match_host = True
        if match_host and any(p in path for p in pc):
            return True

    if policy is not None:
        if h in policy.noise_hosts:
            return True
        for sfx in policy.noise_host_suffixes:
            if h.endswith(sfx) or h == sfx.lstrip("."):
                return True
        for mk in policy.noise_path_markers:
            if mk in path:
                return True

    return False
