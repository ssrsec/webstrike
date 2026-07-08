"""
Admin 路由共享常量与工具
"""
import re
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

from bson import ObjectId
from core.config import settings
from models.schemas import AgentInfo
from services.cookie_replay import normalize_target_url

_SORT_FIELDS = frozenset({"last_seen", "created_at", "seq"})
_RE_SAFE_BASENAME = re.compile(r"[^\w.\-]+")

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
_BACKEND_ROOT = Path(__file__).resolve().parent.parent

_MAX_AGENT_PACK_ZIP_BYTES = 80 * 1024 * 1024


def operator_mitm_proxy_source_dir() -> Optional[Path]:
    """
    operator_mitm_proxy 包目录：
    - Docker：/app/operator_mitm_proxy（镜像内 COPY）
    - 本地开发：仓库根下 operator_mitm_proxy（与 backend 并列）
    """
    here = Path(__file__).resolve()
    backend_root = here.parent.parent
    candidates = [
        backend_root / "operator_mitm_proxy",
        here.parent.parent.parent / "operator_mitm_proxy",
    ]
    for c in candidates:
        if c.is_dir() and (c / "__main__.py").is_file():
            return c
    return None


def operator_extension_source_dir() -> Optional[Path]:
    """
    operator-extension 目录：Docker 中为 /app/operator-extension；
    本地开发为仓库根下的 operator-extension（与 backend 并列）。
    """
    here = Path(__file__).resolve()
    candidates = [
        _BACKEND_ROOT / "operator-extension",
        here.parent.parent.parent / "operator-extension",
    ]
    for c in candidates:
        if c.is_dir():
            return c
    return None


def _resolve_extension_crx_private_key_path() -> Optional[Path]:
    raw = (getattr(settings, "EXTENSION_CRX_PRIVATE_KEY_PATH", None) or "").strip()
    if not raw:
        return None
    p = Path(raw).expanduser()
    if not p.is_absolute():
        p = (_BACKEND_ROOT / p).resolve()
    else:
        p = p.resolve()
    return p if p.is_file() else None


def _safe_download_basename(s: str, max_len: int = 96) -> str:
    t = _RE_SAFE_BASENAME.sub("_", (s or "").strip())[:max_len].strip("._-")
    return t or "extension"


def _tabs_list_from_vault_doc(vault_doc: Optional[dict]) -> Optional[list]:
    """从 vault 文档解析标签页列表。plan 任务回传多为 { v, chain: [{ c, d, ok }] }，d 即为 get_tabs 的数组。"""
    if not vault_doc:
        return None
    raw = vault_doc.get("data")
    if isinstance(raw, list):
        return raw
    if not isinstance(raw, dict):
        return None
    data = raw
    tabs_data = data.get("tabs")
    if isinstance(tabs_data, list):
        return tabs_data
    inner = data.get("data")
    if isinstance(inner, dict) and isinstance(inner.get("tabs"), list):
        return inner["tabs"]
    chain = data.get("chain")
    if isinstance(chain, list):
        for step in chain:
            if not isinstance(step, dict):
                continue
            d = step.get("d")
            if isinstance(d, list) and len(d) > 0:
                first = d[0]
                if isinstance(first, dict) and first.get("id") is not None:
                    return d
            if isinstance(d, list) and len(d) == 0:
                return d
            if isinstance(d, dict):
                nested = d.get("tabs")
                if isinstance(nested, list):
                    return nested
    return None


def _opt_int(v) -> Optional[int]:
    """Mongo/BSON 可能为 Int32/Int64/float/str，统一为 int 供 AgentInfo。"""
    if v is None:
        return None
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _doc_to_agent_info(
    agent: dict, current_time: float, timeout_threshold: float
) -> AgentInfo:
    last_seen = float(agent.get("last_seen") or 0)
    is_online = (current_time - last_seen) < timeout_threshold
    agent_id_value = agent.get("_id")
    if isinstance(agent_id_value, ObjectId):
        agent_id_value = str(agent_id_value)
    return AgentInfo(
        id=agent_id_value,
        agent_id=str(agent.get("agent_id") or ""),
        ip=agent.get("ip"),
        user_agent=agent.get("user_agent"),
        os=agent.get("os"),
        last_seen=last_seen,
        created_at=agent.get("created_at", last_seen),
        is_online=is_online,
        browser=agent.get("browser"),
        language=agent.get("language"),
        timezone=agent.get("timezone"),
        timezone_offset_minutes=_opt_int(agent.get("timezone_offset_minutes")),
        hb_base_ms=_opt_int(agent.get("hb_base_ms")),
        hb_jitter_ms=_opt_int(agent.get("hb_jitter_ms")),
        geo_country=agent.get("geo_country"),
        geo_country_name=agent.get("geo_country_name"),
        geo_region=agent.get("geo_region"),
        geo_city=agent.get("geo_city"),
        public_ip=agent.get("public_ip"),
        local_ips=agent.get("local_ips"),
        screen_resolution=agent.get("screen_resolution"),
        platform=agent.get("platform"),
        seq=agent.get("seq"),
        remark=agent.get("remark"),
        extension_name=agent.get("extension_name"),
    )


def _target_key_from_url_for_profile(target_url: str) -> str:
    t = normalize_target_url(target_url or "")
    host = (urlparse(t).hostname or "").strip().lower()
    return host
