"""
登录口令传输：服务端下发一次性 AES-256-GCM 密钥（login_sid 关联），浏览器加密后提交。
HTTP 下与 RSA 公钥模式同为「防明文抓包」；HTTPS 下双重保护。

注意：多 worker / 多进程时需在共享存储中保存 sid→key，或单 worker 部署。
"""
from __future__ import annotations

import base64
import secrets
import time
from typing import Dict, Tuple

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_NONCE_LEN = 12
_TTL_SEC = 120.0

# sid -> (aes_key_32bytes, monotonic_ts)
_sessions: Dict[str, Tuple[bytes, float]] = {}


def _cleanup_expired() -> None:
    now = time.monotonic()
    dead = [k for k, (_, t) in _sessions.items() if now - t > _TTL_SEC]
    for k in dead:
        _sessions.pop(k, None)


def create_login_crypto_session() -> dict:
    """GET /public/login-crypto 返回给前端。"""
    _cleanup_expired()
    sid = secrets.token_urlsafe(32)
    key = secrets.token_bytes(32)
    _sessions[sid] = (key, time.monotonic())
    return {
        "algorithm": "AES-256-GCM",
        "login_sid": sid,
        "key_b64": base64.b64encode(key).decode("ascii"),
    }


def decrypt_login_password_aes(login_sid: str, blob_b64: str) -> str:
    """
    解密前端密文：Base64( nonce_12 || ciphertext+tag )，与 Web Crypto AES-GCM 一致。
    一次性：成功或失败后都会消费掉该 sid。
    """
    _cleanup_expired()
    sid = (login_sid or "").strip()
    if not sid or sid not in _sessions:
        raise ValueError("login_sid 无效或已过期，请刷新登录页")
    key, _ = _sessions.pop(sid)
    try:
        raw = base64.b64decode(blob_b64.strip(), validate=True)
    except Exception as e:
        raise ValueError("密文 Base64 无效") from e
    if len(raw) < _NONCE_LEN + 16:
        raise ValueError("密文过短")
    nonce = raw[:_NONCE_LEN]
    ct = raw[_NONCE_LEN:]
    aes = AESGCM(key)
    try:
        plain = aes.decrypt(nonce, ct, None)
    except Exception as e:
        raise ValueError("AES-GCM 解密失败") from e
    try:
        return plain.decode("utf-8")
    except UnicodeDecodeError as e:
        raise ValueError("解密结果非 UTF-8") from e
