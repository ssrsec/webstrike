"""
Agent HTTP 通道可选 AES-256-GCM：请求/响应 JSON 外包一层密文。
密钥来自配置项 AGENT_TRANSPORT_KEY_B64 或 MongoDB runtime_settings 自动生成；
须与生成 Agent 时嵌入的 tk（Base64）一致。IV 每包随机 12 字节。
"""
from __future__ import annotations

import base64
import json
import secrets
from typing import Any, Dict, Optional

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from core.config import settings

_NONCE_LEN = 12

# 未设置 AGENT_TRANSPORT_KEY_B64 时，由 lifespan 从 MongoDB 注入（见 agent_transport_key_store）
_runtime_key_bytes: Optional[bytes] = None


def set_runtime_transport_key_bytes(k: Optional[bytes]) -> None:
    """由启动流程注入；k 为 None 表示仅用配置项中的 Base64 密钥。"""
    global _runtime_key_bytes
    if k is not None and len(k) != 32:
        raise ValueError("transport key must be 32 bytes")
    _runtime_key_bytes = k


def _decode_key_b64(b64s: str) -> Optional[bytes]:
    raw = (b64s or "").strip()
    if not raw:
        return None
    try:
        k = base64.b64decode(raw, validate=True)
    except Exception:
        return None
    if len(k) != 32:
        return None
    return k


def _raw_key() -> Optional[bytes]:
    k = _decode_key_b64(getattr(settings, "AGENT_TRANSPORT_KEY_B64", "") or "")
    if k is not None:
        return k
    return _runtime_key_bytes


def get_raw_transport_key_bytes() -> Optional[bytes]:
    """供签名鉴权模块读取当前有效密钥。"""
    return _raw_key()


def get_transport_key_b64_for_embedding() -> Optional[str]:
    """供控制台生成扩展时写入 tk；仅当开启传输加密且密钥可用时返回 Base64。"""
    if not getattr(settings, "AGENT_TRANSPORT_ENC", False):
        return None
    k = _raw_key()
    if k is None:
        return None
    return base64.b64encode(k).decode("ascii")


def is_agent_transport_enc_enabled() -> bool:
    return bool(getattr(settings, "AGENT_TRANSPORT_ENC", False)) and _raw_key() is not None


def encrypt_agent_json_payload(data: Dict[str, Any]) -> Dict[str, Any]:
    """内层 JSON -> 外层 { e:1, iv, ct }（均为 Base64）"""
    key = _raw_key()
    if not key:
        raise RuntimeError(
            "Agent HTTP 传输密钥不可用：配置 AGENT_TRANSPORT_KEY_B64，"
            "或开启 AGENT_TRANSPORT_ENC 并由 MongoDB 自动生成（需重启后端）"
        )
    inner = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    iv = secrets.token_bytes(_NONCE_LEN)
    ct = AESGCM(key).encrypt(iv, inner, None)
    return {
        "e": 1,
        "iv": base64.b64encode(iv).decode("ascii"),
        "ct": base64.b64encode(ct).decode("ascii"),
    }


def decrypt_agent_envelope(envelope: Dict[str, Any]) -> Dict[str, Any]:
    """解密 { e:1, iv, ct } -> dict"""
    key = _raw_key()
    if not key:
        raise ValueError("no_key")
    if envelope.get("e") != 1:
        raise ValueError("bad_envelope")
    try:
        iv = base64.b64decode(str(envelope.get("iv") or ""), validate=True)
        ct = base64.b64decode(str(envelope.get("ct") or ""), validate=True)
    except Exception as e:
        raise ValueError("bad_b64") from e
    if len(iv) != _NONCE_LEN:
        raise ValueError("bad_iv_len")
    try:
        plain = AESGCM(key).decrypt(iv, ct, None)
    except Exception as e:
        raise ValueError("decrypt_fail") from e
    try:
        return json.loads(plain.decode("utf-8"))
    except Exception as e:
        raise ValueError("bad_inner_json") from e


def parse_agent_http_body(raw: bytes) -> Dict[str, Any]:
    """根据服务端开关解析 Agent POST 体（明文 JSON 或加密信封）"""
    if not raw:
        raise ValueError("empty_body")
    try:
        outer = json.loads(raw.decode("utf-8"))
    except Exception as e:
        raise ValueError("bad_json") from e
    if not isinstance(outer, dict):
        raise ValueError("not_object")

    if is_agent_transport_enc_enabled():
        if outer.get("e") != 1 or "iv" not in outer or "ct" not in outer:
            raise ValueError("enc_required")
        return decrypt_agent_envelope(outer)

    # 未启用加密：默认证明文；若客户端仍发加密包且配置了密钥则解密（便于混合升级）
    if outer.get("e") == 1 and "iv" in outer and "ct" in outer and _raw_key() is not None:
        try:
            return decrypt_agent_envelope(outer)
        except Exception:
            pass
    return outer


def maybe_encrypt_agent_response(data: Dict[str, Any]) -> Dict[str, Any]:
    """响应 dict -> 若开启加密则外包为信封"""
    if not is_agent_transport_enc_enabled():
        return data
    return encrypt_agent_json_payload(data)
