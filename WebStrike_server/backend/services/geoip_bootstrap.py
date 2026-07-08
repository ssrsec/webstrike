"""
启动时校验 GeoIP 数据库文件存在（必选）。
"""
from __future__ import annotations

from pathlib import Path

from core.config import settings

_BACKEND_ROOT = Path(__file__).resolve().parent.parent


def require_geoip_mmdb() -> None:
    rel = (settings.GEOIP_COUNTRY_MMDB or "").strip()
    if not rel:
        rel = "data/geoip/GeoLite2-City.mmdb"
    p = Path(rel)
    if not p.is_absolute():
        p = (_BACKEND_ROOT / rel).resolve()
    else:
        p = p.resolve()
    if not p.is_file():
        raise RuntimeError(
            f"缺少 GeoIP 数据库（必选）：{p}\n"
            "请将 MaxMind GeoLite2-City.mmdb 放到 backend/data/geoip/ 后再启动或构建镜像。"
        )
