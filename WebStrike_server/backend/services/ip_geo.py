"""
离线 IP → 国家/地区（MaxMind GeoLite2-City.mmdb，路径见 core.config.settings.GEOIP_COUNTRY_MMDB）。
启动时已校验文件存在。打开失败时查询返回空。
"""
from __future__ import annotations

import ipaddress
import logging
import os
from pathlib import Path
from typing import Optional, Tuple, Dict, Any

from core.config import settings

_log = logging.getLogger(__name__)
_reader = None  # type: ignore
_geo_unavailable = False

# services/ 的上一级即 backend/
_BACKEND_ROOT = Path(__file__).resolve().parent.parent


def _resolved_mmdb_path() -> str:
    raw = (settings.GEOIP_COUNTRY_MMDB or "").strip()
    if not raw:
        return ""
    p = Path(raw)
    if p.is_absolute():
        return str(p)
    return str((_BACKEND_ROOT / p).resolve())


def _get_reader():
    global _reader, _geo_unavailable
    if _geo_unavailable:
        return None
    if _reader is not None:
        return _reader
    path = _resolved_mmdb_path()
    if not path or not os.path.isfile(path):
        _geo_unavailable = True
        return None
    try:
        import geoip2.database

        _reader = geoip2.database.Reader(path)
        return _reader
    except Exception as e:
        _log.warning("GEOIP_COUNTRY_MMDB 无法打开: %s", e)
        _geo_unavailable = True
        return None


def is_public_routable_ip(ip: str) -> bool:
    """是否可作为 GeoIP 目标的公网单播地址（排除私网/环回/链路本地等）。"""
    if not ip or not isinstance(ip, str):
        return False
    s = ip.strip()
    if not s or s == "unknown":
        return False
    try:
        addr = ipaddress.ip_address(s)
    except ValueError:
        return False
    if addr.is_private or addr.is_loopback or addr.is_link_local:
        return False
    if addr.is_multicast or addr.is_reserved:
        return False
    return True


def is_public_routable_ipv4(ip: str) -> bool:
    """公网可路由且为 IPv4（控制台「出口 IP」与 Geo 优先仅用 v4）。"""
    if not is_public_routable_ip(ip):
        return False
    try:
        return ipaddress.ip_address(ip.strip()).version == 4
    except ValueError:
        return False


def lookup_ip_country(ip: str) -> Tuple[Optional[str], Optional[str]]:
    """返回 (ISO 3166-1 alpha-2, 展示名 zh-CN 优先)。"""
    if not ip or ip in ("unknown", "0.0.0.0", "::1", "127.0.0.1"):
        return None, None
    r = _get_reader()
    if r is None:
        return None, None
    try:
        rec = r.country(ip)
    except Exception:
        # 兼容 GeoLite2-City.mmdb：country() 不可用时回退 city()
        try:
            rec = r.city(ip)
        except Exception:
            return None, None
    try:
        code = rec.country.iso_code
        names = rec.country.names or {}
        name = names.get("zh-CN") or names.get("en")
        return code, name
    except Exception:
        return None, None


def lookup_ip_geo_fields(ip: str) -> Dict[str, Any]:
    """
    返回 Geo 字段：
    - geo_country / geo_country_name
    - geo_region / geo_city（若库中存在）
    """
    out: Dict[str, Any] = {
        "geo_country": None,
        "geo_country_name": None,
        "geo_region": None,
        "geo_city": None,
    }
    if not ip or ip in ("unknown", "0.0.0.0", "::1", "127.0.0.1"):
        return out
    r = _get_reader()
    if r is None:
        return out
    rec = None
    try:
        rec = r.city(ip)
    except Exception:
        try:
            rec = r.country(ip)
        except Exception:
            return out
    try:
        c = rec.country
        out["geo_country"] = c.iso_code
        names = c.names or {}
        out["geo_country_name"] = names.get("zh-CN") or names.get("en")
    except Exception:
        pass
    try:
        subs = getattr(rec, "subdivisions", None)
        if subs and getattr(subs, "most_specific", None):
            ms = subs.most_specific
            names = ms.names or {}
            out["geo_region"] = names.get("zh-CN") or names.get("en") or ms.name
    except Exception:
        pass
    try:
        city = getattr(rec, "city", None)
        if city:
            names = city.names or {}
            out["geo_city"] = names.get("zh-CN") or names.get("en") or city.name
    except Exception:
        pass
    return out
