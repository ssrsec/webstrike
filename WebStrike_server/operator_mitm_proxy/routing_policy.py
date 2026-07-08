"""
本机直出分流策略：加载 builtin_routes.json + direct_routing.json，判定是否可不经 Agent 直连公网。
"""
from __future__ import annotations

import ipaddress
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

_BUILTIN_PATH = Path(__file__).with_name("builtin_routes.json")


def _load_builtin() -> dict:
    try:
        return json.loads(_BUILTIN_PATH.read_text(encoding="utf-8"))
    except Exception as e:
        logger.warning("builtin_routes.json load failed: %s", e)
        return {}


_B = _load_builtin()
BUILTIN_AGENT_ONLY_SUFFIXES: tuple[str, ...] = tuple(_B.get("agent_only_suffixes", []))
BUILTIN_AGENT_ONLY_HOSTS_EXACT: frozenset[str] = frozenset(_B.get("agent_only_hosts", []))
BUILTIN_DIRECT_SUFFIXES: tuple[str, ...] = tuple(_B.get("direct_suffixes", []))
BUILTIN_DIRECT_HOSTS_EXACT: frozenset[str] = frozenset(_B.get("direct_hosts", []))


def _header_get_ci(h: dict[str, str], name: str) -> str:
    ln = name.lower()
    for k, v in h.items():
        if k.lower() == ln:
            return v if isinstance(v, str) else str(v)
    return ""


def _split_host_port(host_header: str) -> tuple[str, int | None]:
    h = host_header.strip().lower()
    if not h:
        return "", None
    if h.startswith("["):
        end = h.find("]")
        if end > 0:
            inside = h[1:end]
            rest = h[end + 1:].strip()
            if rest.startswith(":") and rest[1:].isdigit():
                return inside.lower(), int(rest[1:])
            return inside.lower(), None
    if ":" in h:
        left, right = h.rsplit(":", 1)
        if right.isdigit():
            return left, int(right)
    return h, None


def _host_is_literal_ip_private_or_special(host: str) -> bool:
    h = host.strip()
    if h.startswith("[") and h.endswith("]"):
        h = h[1:-1]
    try:
        ip = ipaddress.ip_address(h)
        return bool(
            ip.is_private or ip.is_loopback or ip.is_link_local
            or ip.is_reserved
            or (ip.version == 6 and ip in ipaddress.ip_network("fc00::/7"))
        )
    except ValueError:
        return False


def _host_matches_suffix(host: str, suffix: str) -> bool:
    s = suffix.strip().lower()
    if not s:
        return False
    if s.startswith("."):
        return host == s[1:] or host.endswith(s)
    return host == s or host.endswith("." + s)


@dataclass
class DirectRoutingPolicy:
    """不可变策略快照（线程安全只读）。"""

    enabled: bool = True
    require_no_cookie: bool = True
    reject_authorization: bool = True
    fallback_to_agent_on_direct_failure: bool = True
    log_direct_decisions: bool = False
    direct_proxy: str = ""
    agent_only_hosts: frozenset[str] = field(default_factory=frozenset)
    direct_hosts: frozenset[str] = field(default_factory=frozenset)
    merged_agent_only_suffixes: tuple[str, ...] = ()
    merged_direct_suffixes: tuple[str, ...] = ()
    noise_hosts: frozenset[str] = field(default_factory=frozenset)
    noise_host_suffixes: tuple[str, ...] = ()
    noise_path_markers: tuple[str, ...] = ()

    @classmethod
    def disabled(cls) -> DirectRoutingPolicy:
        return cls(enabled=False)

    @classmethod
    def load(cls, path: Path | None) -> DirectRoutingPolicy:
        if path is None or not path.is_file():
            logger.info(
                "direct_routing: 未找到配置文件 %s，本机直出关闭（仅走 Agent）。"
                "可复制 direct_routing.example.json 为 direct_routing.json 并设 enabled=true。",
                path,
            )
            return cls.disabled()

        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except Exception as e:
            logger.warning("direct_routing: 读取 %s 失败 %s，本机直出关闭。", path, e)
            return cls.disabled()

        if not isinstance(raw, dict):
            return cls.disabled()

        def _as_str_set(key: str) -> frozenset[str]:
            v = raw.get(key)
            if not isinstance(v, list):
                return frozenset()
            return frozenset(x.strip().lower() for x in v if isinstance(x, str) and x.strip())

        def _as_suffix_tuple(key: str) -> tuple[str, ...]:
            v = raw.get(key)
            if not isinstance(v, list):
                return ()
            out: list[str] = []
            for x in v:
                if isinstance(x, str) and x.strip():
                    s = x.strip().lower()
                    if not s.startswith("."):
                        s = "." + s
                    out.append(s)
            return tuple(dict.fromkeys(out))

        enabled = bool(raw.get("enabled", False))
        user_ao_hosts = _as_str_set("agent_only_hosts")
        user_ao_suffixes = _as_suffix_tuple("agent_only_suffixes")
        user_direct_hosts = _as_str_set("direct_hosts")
        user_direct_suffixes = _as_suffix_tuple("direct_suffixes")
        ao_suf = tuple(dict.fromkeys([*BUILTIN_AGENT_ONLY_SUFFIXES, *user_ao_suffixes]))
        d_suf = tuple(dict.fromkeys([*BUILTIN_DIRECT_SUFFIXES, *user_direct_suffixes]))
        merged_direct_hosts = frozenset(user_direct_hosts | BUILTIN_DIRECT_HOSTS_EXACT)
        merged_ao_hosts = frozenset(user_ao_hosts | BUILTIN_AGENT_ONLY_HOSTS_EXACT)
        user_noise_hosts = _as_str_set("noise_hosts")
        user_noise_suffixes = _as_suffix_tuple("noise_host_suffixes")
        user_noise_paths = raw.get("noise_path_markers")
        if not isinstance(user_noise_paths, list):
            user_noise_paths = []
        noise_paths = tuple(
            s.strip() for s in user_noise_paths if isinstance(s, str) and s.strip()
        )

        policy = cls(
            enabled=enabled,
            require_no_cookie=bool(raw.get("require_no_cookie", True)),
            reject_authorization=bool(raw.get("reject_authorization", True)),
            fallback_to_agent_on_direct_failure=bool(
                raw.get("fallback_to_agent_on_direct_failure", True)
            ),
            log_direct_decisions=bool(raw.get("log_direct_decisions", False)),
            agent_only_hosts=merged_ao_hosts,
            direct_hosts=merged_direct_hosts,
            merged_agent_only_suffixes=ao_suf,
            merged_direct_suffixes=d_suf,
            noise_hosts=user_noise_hosts,
            noise_host_suffixes=user_noise_suffixes,
            noise_path_markers=noise_paths,
        )
        if enabled:
            logger.info("direct_routing: 已从 %s 加载，本机直出已启用。", path.resolve())
        else:
            logger.info("direct_routing: %s 中 enabled=false，仅走 Agent。", path.resolve())
        return policy

    def _is_agent_only_host(self, host: str) -> str | None:
        h = host.strip().lower()
        if not h:
            return "empty_host"
        if h in self.agent_only_hosts:
            return "agent_only_host_exact"
        if _host_is_literal_ip_private_or_special(h):
            return "private_or_special_ip"
        for suf in self.merged_agent_only_suffixes:
            if _host_matches_suffix(h, suf):
                return f"agent_only_suffix:{suf}"
        return None

    def _is_direct_whitelisted_host(self, host: str) -> bool:
        h = host.strip().lower()
        if h in self.direct_hosts:
            return True
        for suf in self.merged_direct_suffixes:
            if _host_matches_suffix(h, suf):
                return True
        return False

    def should_try_direct(
        self,
        method: str,
        host_header: str,
        headers: dict[str, str],
        *,
        body_len: int,
    ) -> tuple[bool, str]:
        if not self.enabled:
            return False, "disabled"
        m = (method or "").strip().upper()
        if m not in ("GET", "HEAD"):
            return False, "method"
        if body_len > 0:
            return False, "get_with_body"
        host_only, _port = _split_host_port(host_header)
        if not host_only:
            return False, "empty_host"
        ao = self._is_agent_only_host(host_only)
        if ao:
            return False, ao
        if self.require_no_cookie:
            ck = _header_get_ci(headers, "cookie")
            if ck and ck.strip():
                return False, "cookie"
        if self.reject_authorization:
            if _header_get_ci(headers, "authorization").strip():
                return False, "authorization"
        if not self._is_direct_whitelisted_host(host_only):
            return False, "not_whitelisted"
        return True, "ok_direct"


def validate_direct_redirect_url(url: str, policy: DirectRoutingPolicy) -> bool:
    try:
        p = urlparse(url)
        host = p.hostname
        if not host:
            return False
        host_l = host.strip().lower()
        if policy._is_agent_only_host(host_l):
            return False
        return policy._is_direct_whitelisted_host(host_l)
    except Exception:
        return False
