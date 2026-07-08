"""
自适应请求抑制：根据 agent 运行时响应结果，自动学习并抑制持续失败的 origin。

核心逻辑：
  • 每次请求完成后调用 record_result(origin, ok, error) 记录结果
  • 连续失败超过阈值的 origin 自动被抑制（返回 502 而不发送到 agent）
  • 抑制时间指数退避：30s → 60s → 120s → 240s → …（最长 10 分钟）
  • 成功一次即重置该 origin 的失败计数
  • 线程安全（mitm_server 使用多线程）

不抑制的情况：
  • 第一次见到的 origin → 放行
  • 失败次数少于阈值 → 放行
  • 抑制期过了 → 放一个请求探测，成功则恢复
"""
from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

_FAIL_THRESHOLD = 3
_BASE_SUPPRESS_SEC = 30.0
_MAX_SUPPRESS_SEC = 600.0

_TRANSIENT_ERRORS = frozenset({
    "agent_ws_offline",
    "ws_closed",
    "proxy_timeout",
    "fetch timeout",
    "upstream_error",
})

_LEARNABLE_ERRORS = (
    "invalid value for state",
    "failed to fetch",
    "e16",
    "frame with id",
    "error page",
    "no tab",
)


@dataclass
class _OriginStats:
    consecutive_fails: int = 0
    total_ok: int = 0
    total_fail: int = 0
    last_fail_time: float = 0.0
    last_error: str = ""
    suppress_until: float = 0.0
    suppress_level: int = 0


class AdaptiveFilter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._origins: dict[str, _OriginStats] = {}

    def should_suppress(self, origin: str) -> tuple[bool, str]:
        """
        检查 origin 是否应被抑制。
        返回 (suppressed, reason)。
        如果抑制期刚过，放行一个探测请求。
        """
        now = time.monotonic()
        with self._lock:
            st = self._origins.get(origin)
            if st is None:
                return False, ""
            if st.suppress_until <= 0:
                return False, ""
            if now >= st.suppress_until:
                st.suppress_until = 0
                return False, ""
            remaining = st.suppress_until - now
            return True, (
                f"adaptive_suppress: {st.consecutive_fails} consecutive fails, "
                f"last_err={st.last_error[:40]}, resume in {remaining:.0f}s"
            )

    def record_result(self, origin: str, ok: bool, error: str = "") -> None:
        """请求完成后记录结果。"""
        now = time.monotonic()
        err_lower = (error or "").lower().strip()

        if ok:
            with self._lock:
                st = self._origins.get(origin)
                if st is not None:
                    if st.consecutive_fails > 0:
                        logger.info(
                            "[ADAPTIVE] %s recovered after %d fails",
                            origin[:60], st.consecutive_fails,
                        )
                    st.consecutive_fails = 0
                    st.total_ok += 1
                    st.suppress_until = 0
                    st.suppress_level = max(0, st.suppress_level - 1)
            return

        if err_lower in _TRANSIENT_ERRORS:
            return

        is_learnable = any(pat in err_lower for pat in _LEARNABLE_ERRORS)
        if not is_learnable:
            return

        with self._lock:
            st = self._origins.get(origin)
            if st is None:
                st = _OriginStats()
                self._origins[origin] = st
            st.consecutive_fails += 1
            st.total_fail += 1
            st.last_fail_time = now
            st.last_error = err_lower[:80]

            if st.consecutive_fails >= _FAIL_THRESHOLD:
                suppress_sec = min(
                    _BASE_SUPPRESS_SEC * (2 ** st.suppress_level),
                    _MAX_SUPPRESS_SEC,
                )
                st.suppress_until = now + suppress_sec
                st.suppress_level += 1
                logger.info(
                    "[ADAPTIVE] suppressing %s for %.0fs (fails=%d, err=%s)",
                    origin[:60], suppress_sec,
                    st.consecutive_fails, st.last_error[:40],
                )

    def get_stats(self) -> dict[str, dict]:
        """返回当前所有 origin 的统计快照（用于调试/管理接口）。"""
        now = time.monotonic()
        with self._lock:
            out = {}
            for origin, st in self._origins.items():
                remaining = max(0, st.suppress_until - now) if st.suppress_until > 0 else 0
                out[origin] = {
                    "consecutive_fails": st.consecutive_fails,
                    "total_ok": st.total_ok,
                    "total_fail": st.total_fail,
                    "suppressed": remaining > 0,
                    "suppress_remaining_sec": round(remaining, 1),
                    "last_error": st.last_error,
                }
            return out

    def reset_origin(self, origin: str) -> None:
        """手动重置某个 origin 的抑制状态。"""
        with self._lock:
            self._origins.pop(origin, None)

    def reset_all(self) -> None:
        with self._lock:
            self._origins.clear()


adaptive_filter = AdaptiveFilter()
