"""
Agent 通道请求签名校验（HTTP + WS）。

签名格式（客户端/服务端一致）:
  METHOD \n PATH \n AGENT_ID \n TS \n NONCE \n BODY_SHA256_HEX
其中 BODY_SHA256_HEX 对 WS 固定为 "-"
"""
from __future__ import annotations

import hashlib
import hmac
import time
from typing import Optional

from fastapi import HTTPException, Request, status

from core.config import settings
from services.agent_transport_crypto import get_raw_transport_key_bytes

_NONCE_TTL_SEC = 10 * 60
_seen_nonces: dict[str, float] = {}


def _cleanup_nonces() -> None:
    now = time.time()
    dead = [k for k, ts in _seen_nonces.items() if now - ts > _NONCE_TTL_SEC]
    for k in dead:
        _seen_nonces.pop(k, None)


def _sha256_hex(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _canonical_message(
    *,
    method: str,
    path: str,
    agent_id: str,
    ts: int,
    nonce: str,
    body_sha256_hex: str,
) -> bytes:
    s = (
        f"{method.upper()}\n"
        f"{path}\n"
        f"{agent_id}\n"
        f"{ts}\n"
        f"{nonce}\n"
        f"{body_sha256_hex}"
    )
    return s.encode("utf-8")


def _sign_hex(master_key: bytes, msg: bytes) -> str:
    return hmac.new(master_key, msg, hashlib.sha256).hexdigest()


def _parse_auth_headers(req: Request) -> tuple[int, str, str]:
    ts_raw = (req.headers.get("x-a-ts") or "").strip()
    nonce = (req.headers.get("x-a-n") or "").strip()
    sig = (req.headers.get("x-a-s") or "").strip().lower()
    if not ts_raw or not nonce or not sig:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="agent_auth_missing",
        )
    try:
        ts = int(ts_raw)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="agent_auth_bad_ts",
        )
    if len(nonce) < 12 or len(nonce) > 128:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="agent_auth_bad_nonce",
        )
    if len(sig) != 64:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="agent_auth_bad_sig_len",
        )
    return ts, nonce, sig


def verify_agent_http_auth(req: Request, raw_body: bytes, agent_id: str) -> None:
    """
    校验 Agent HTTP 请求签名；失败抛 HTTPException。
    """
    if not settings.AGENT_REQUIRE_AUTH_SIG:
        return
    key = get_raw_transport_key_bytes()
    if not key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="agent_auth_key_unavailable",
        )

    ts, nonce, got_sig = _parse_auth_headers(req)
    now = int(time.time())
    if abs(now - ts) > settings.AGENT_AUTH_MAX_SKEW_SEC:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="agent_auth_ts_skew",
        )
    nonce_key = f"http:{agent_id}:{ts}:{nonce}"
    _cleanup_nonces()
    if nonce_key in _seen_nonces:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="agent_auth_replay",
        )

    msg = _canonical_message(
        method=req.method,
        path=req.url.path,
        agent_id=agent_id,
        ts=ts,
        nonce=nonce,
        body_sha256_hex=_sha256_hex(raw_body),
    )
    exp = _sign_hex(key, msg)
    if not hmac.compare_digest(exp, got_sig):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="agent_auth_invalid_sig",
        )
    _seen_nonces[nonce_key] = time.time()


def verify_agent_ws_auth(
    *,
    path: str,
    agent_id: str,
    ts_raw: Optional[str],
    nonce: Optional[str],
    sig: Optional[str],
) -> bool:
    """
    校验 Agent WS query 签名。
    """
    if not settings.AGENT_REQUIRE_AUTH_SIG:
        return True
    key = get_raw_transport_key_bytes()
    if not key:
        return False
    if not ts_raw or not nonce or not sig:
        return False
    try:
        ts = int(str(ts_raw).strip())
    except ValueError:
        return False
    nonce = str(nonce).strip()
    got_sig = str(sig).strip().lower()
    if len(nonce) < 12 or len(nonce) > 128 or len(got_sig) != 64:
        return False
    now = int(time.time())
    if abs(now - ts) > settings.AGENT_AUTH_MAX_SKEW_SEC:
        return False
    nonce_key = f"ws:{agent_id}:{ts}:{nonce}"
    _cleanup_nonces()
    if nonce_key in _seen_nonces:
        return False
    msg = _canonical_message(
        method="GET",
        path=path,
        agent_id=agent_id,
        ts=ts,
        nonce=nonce,
        body_sha256_hex="-",
    )
    exp = _sign_hex(key, msg)
    if not hmac.compare_digest(exp, got_sig):
        return False
    _seen_nonces[nonce_key] = time.time()
    return True

