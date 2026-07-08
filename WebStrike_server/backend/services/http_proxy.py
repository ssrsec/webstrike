"""
HTTP 正向代理（TCP）：
- 普通 HTTP：绝对 URL 或 path+Host → 经 WebSocket 由 Agent fetch（与站点 Cookie 一致）。
- HTTPS：客户端通常发 CONNECT host:443。当前版本不再走 C2 本机直连，避免出口泄露；
  但受浏览器扩展能力限制，尚不支持经 Agent 建立原始 TCP 隧道，CONNECT 将返回 501。
"""
from __future__ import annotations

import asyncio
import base64
import logging
from typing import Any, Awaitable, Callable, Dict, Optional, Tuple

logger = logging.getLogger(__name__)

HOP_BY_HOP = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
    "proxy-connection",
}


def _parse_request_headers(header_bytes: bytes) -> Tuple[str, str, Dict[str, str]]:
    text = header_bytes.decode("utf-8", errors="replace")
    lines = text.split("\r\n")
    if not lines:
        raise ValueError("empty")
    parts = lines[0].split(" ")
    if len(parts) < 2:
        raise ValueError("bad request line")
    method = parts[0].upper()
    url_raw = parts[1]
    hdrs: Dict[str, str] = {}
    for line in lines[1:]:
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        hdrs[k.strip().lower()] = v.strip()
    return method, url_raw, hdrs


def _parse_connect_target(url_raw: str) -> Tuple[str, int]:
    """CONNECT 请求行目标，如 example.com:443 或 [::1]:443"""
    t = url_raw.strip()
    if not t:
        raise ValueError("empty connect target")
    if t.startswith("["):
        end = t.find("]")
        if end == -1:
            raise ValueError("bad ipv6 in connect")
        host = t[1:end].strip()
        rest = t[end + 1 :].strip()
        if rest.startswith(":"):
            return host, int(rest[1:])
        return host, 443
    if ":" in t:
        host, port_s = t.rsplit(":", 1)
        if port_s.isdigit():
            return host.strip(), int(port_s)
    return t, 443


def _build_url(method: str, url_raw: str, hdrs: Dict[str, str]) -> Optional[str]:
    if url_raw.upper() == method or not url_raw:
        return None
    if url_raw.startswith("http://") or url_raw.startswith("https://"):
        return url_raw
    host = hdrs.get("host")
    if not host:
        return None
    path = url_raw if url_raw.startswith("/") else "/" + url_raw
    return f"http://{host}{path}"


def _check_basic_auth(hdrs: Dict[str, str], user: Optional[str], password: Optional[str]) -> bool:
    if not user:
        return True
    import binascii

    auth = hdrs.get("proxy-authorization", "")
    if not auth.lower().startswith("basic "):
        return False
    try:
        raw = base64.b64decode(auth[6:].strip()).decode("utf-8", errors="replace")
        if ":" not in raw:
            return False
        u, p = raw.split(":", 1)
        return u == user and p == (password or "")
    except (binascii.Error, ValueError):
        return False


async def _read_body(
    reader: asyncio.StreamReader,
    prefix: bytes,
    content_length: int,
) -> bytes:
    body = prefix
    while len(body) < content_length:
        chunk = await reader.read(min(65536, content_length - len(body)))
        if not chunk:
            break
        body += chunk
    return body[:content_length]


async def _pipe_stream(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
) -> int:
    """单向拷贝，返回字节数；结束时关闭 writer。"""
    n = 0
    try:
        while True:
            data = await reader.read(65536)
            if not data:
                break
            n += len(data)
            writer.write(data)
            await writer.drain()
    except (ConnectionResetError, BrokenPipeError, asyncio.CancelledError):
        pass
    except Exception as e:
        logger.debug("pipe_stream end: %s", e)
    try:
        writer.close()
        await writer.wait_closed()
    except Exception:
        pass
    return n


async def handle_proxy_client(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    *,
    agent_id: str,
    auth_user: Optional[str],
    auth_password: Optional[str],
    forward: Callable[..., Awaitable[Dict[str, Any]]],
    on_stats: Optional[Callable[[int, int], Awaitable[None]]] = None,
) -> None:
    peer = writer.get_extra_info("peername")

    async def bump_stats(bin_in: int, bin_out: int) -> None:
        if on_stats and (bin_in or bin_out):
            await on_stats(bin_in, bin_out)

    try:
        buf = b""
        while b"\r\n\r\n" not in buf and len(buf) < 262144:
            chunk = await reader.read(8192)
            if not chunk:
                return
            buf += chunk
        if b"\r\n\r\n" not in buf:
            msg = b"HTTP/1.1 400 Bad Request\r\n\r\n"
            writer.write(msg)
            await writer.drain()
            await bump_stats(len(buf), len(msg))
            return
        idx = buf.index(b"\r\n\r\n")
        header_bytes = buf[:idx]
        rest = buf[idx + 4 :]
        method, url_raw, hdrs = _parse_request_headers(header_bytes)

        if not _check_basic_auth(hdrs, auth_user, auth_password):
            msg = (
                b"HTTP/1.1 407 Proxy Authentication Required\r\n"
                b'Proxy-Authenticate: Basic realm="WebStrike"\r\n\r\n'
            )
            writer.write(msg)
            await writer.drain()
            await bump_stats(len(header_bytes) + 4 + len(rest), len(msg))
            return

        # ---------- CONNECT：浏览器访问 HTTPS 的默认方式（当前不允许 C2 本机直连）----------
        if method == "CONNECT":
            try:
                host, port = _parse_connect_target(url_raw)
            except ValueError as e:
                msg = f"HTTP/1.1 400 Bad Request\r\n\r\nInvalid CONNECT target: {e}".encode("utf-8")
                writer.write(msg)
                await writer.drain()
                await bump_stats(len(header_bytes) + 4 + len(rest), len(msg))
                return
            body = (
                "HTTP/1.1 501 Not Implemented\r\n"
                "Content-Type: text/plain; charset=utf-8\r\n"
                "Connection: close\r\n\r\n"
                f"CONNECT {host}:{port} is currently disabled: "
                "this proxy no longer uses C2 local egress, and Agent-side raw TCP tunnel "
                "is not available in browser-extension mode."
            ).encode("utf-8")
            writer.write(body)
            await writer.drain()
            await bump_stats(len(header_bytes) + 4 + len(rest), len(body))
            return

        # ---------- 普通 HTTP：经 Agent ----------
        url = _build_url(method, url_raw, hdrs)
        if not url:
            msg = b"HTTP/1.1 400 Bad Request\r\n\r\nMissing Host or bad URL"
            writer.write(msg)
            await writer.drain()
            await bump_stats(len(header_bytes) + 4 + len(rest), len(msg))
            return

        cl = int(hdrs.get("content-length") or "0")
        forward_headers = {k: v for k, v in hdrs.items() if k not in HOP_BY_HOP}
        body = b""
        if cl > 0:
            body = await _read_body(reader, rest, cl)
        elif rest:
            body = rest

        body_b64: Optional[str] = None
        if body:
            body_b64 = base64.b64encode(body).decode("ascii")

        bytes_in = len(header_bytes) + len(body) + 4

        result = await forward(
            {
                "method": method,
                "url": url,
                "headers": forward_headers,
                "body_b64": body_b64,
                "in_tab_context": True,
            }
        )

        if not result.get("success"):
            err = result.get("error", "proxy_error")
            msg = f"HTTP/1.1 502 Bad Gateway\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n{err}"
            out = msg.encode("utf-8")
            writer.write(out)
            await writer.drain()
            await bump_stats(bytes_in, len(out))
            return

        status = int(result.get("status", 502))
        rh = result.get("headers") or {}
        out_lines = [f"HTTP/1.1 {status} {result.get('statusText', 'OK')}"]
        for k, v in rh.items():
            lk = str(k).lower()
            if lk in HOP_BY_HOP or lk == "content-length":
                continue
            out_lines.append(f"{k}: {v}")
        bbody = result.get("body")
        if isinstance(bbody, str):
            resp_body = bbody.encode("utf-8", errors="replace")
        else:
            resp_body = b""
        if result.get("body_b64"):
            try:
                resp_body = base64.b64decode(result["body_b64"])
            except Exception:
                pass

        out_lines.append(f"Content-Length: {len(resp_body)}")
        out_lines.append("Connection: close")
        out_lines.append("")
        header_block = ("\r\n".join(out_lines) + "\r\n").encode("utf-8")
        writer.write(header_block + resp_body)
        await writer.drain()
        await bump_stats(bytes_in, len(header_block) + len(resp_body))
    except Exception as e:
        logger.exception("proxy client error peer=%s: %s", peer, e)
        try:
            writer.write(b"HTTP/1.1 500 Internal Server Error\r\n\r\n")
            await writer.drain()
        except Exception:
            pass
    finally:
        try:
            writer.close()
            await writer.wait_closed()
        except Exception:
            pass
