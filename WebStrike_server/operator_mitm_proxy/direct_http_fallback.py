"""
Agent SW fetch 持续失败时的直接回退：本机直连目标站点（无 Cookie），
至少让操作员看到页面框架而非空白 502。
SPA（Outlook 等）主页 HTML 不依赖 Cookie；后端 INTAB_RETRY + 存储注入
修复部署后此回退概率极低。
"""
from __future__ import annotations

import base64
import http.client
import logging
import socket
import ssl
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import (
    BaseHandler,
    HTTPRedirectHandler,
    HTTPSHandler,
    ProxyHandler,
    Request,
    build_opener,
)

logger = logging.getLogger(__name__)

_MAX_REDIRECTS = 6


class _IPv4Conn(http.client.HTTPSConnection):
    def connect(self):
        host, port = self.host, self.port or 443
        addrs = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)
        if not addrs:
            raise OSError(f"no IPv4 address for {host}")
        af, stype, proto, _cn, sa = addrs[0]
        sock = socket.socket(af, stype, proto)
        if self.timeout is not socket._GLOBAL_DEFAULT_TIMEOUT:
            sock.settimeout(self.timeout)
        sock.connect(sa)
        self.sock = sock
        if self._tunnel_host:
            self._tunnel()
        ctx = self._context if hasattr(self, "_context") else None
        if ctx is None:
            ctx = ssl.create_default_context()
        self.sock = ctx.wrap_socket(self.sock, server_hostname=self._tunnel_host or self.host)


class _IPv4Handler(HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_IPv4Conn, req, context=self._context)


class _NoRedir(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _hdr_list(resp) -> list[list[str]]:
    return [[k, v] for k, v in resp.headers.items()]


def direct_fallback_fetch(
    url: str,
    method: str,
    headers: dict[str, str],
    *,
    body: bytes = b"",
    max_response_bytes: int = 64 * 1024 * 1024,
    timeout_sec: float = 12.0,
    proxy_url: str = "",
    cookie_header: str = "",
) -> dict:
    if not url.lower().startswith("https://"):
        return {"ok": False, "error": "fallback_http_only"}
    ctx = ssl.create_default_context()
    handlers: list = [_NoRedir()]
    if proxy_url:
        handlers.append(ProxyHandler({"https": proxy_url, "http": proxy_url}))
        handlers.append(HTTPSHandler(context=ctx))
    else:
        handlers.append(_IPv4Handler(context=ctx))
    opener = build_opener(*handlers)
    try:
        _orig_host = urlparse(url).hostname or ""
    except Exception:
        _orig_host = ""
    current = url
    for _hop in range(_MAX_REDIRECTS):
        hdrs = {k: v for k, v in headers.items() if k.lower() not in ("host", "cookie", "authorization")}
        try:
            _cur_p = urlparse(current)
            _same_origin = (_cur_p.scheme == "https" and (_cur_p.hostname or "") == _orig_host)
        except Exception:
            _same_origin = False
        if cookie_header and _same_origin:
            hdrs["Cookie"] = cookie_header
        data = body if method not in ("GET", "HEAD") and body else None
        req = Request(current, data=data, method=method, headers=hdrs)
        try:
            resp = opener.open(req, timeout=timeout_sec)
        except HTTPError as e:
            code = int(e.code)
            if 300 <= code < 400:
                loc = e.headers.get("Location") or e.headers.get("location")
                if loc:
                    current = urljoin(current, loc.strip())
                    continue
            try:
                body = e.read(max_response_bytes)
            except Exception:
                body = b""
            return {
                "ok": True,
                "status": code,
                "headers": _hdr_list(e),
                "body_b64": base64.standard_b64encode(body).decode("ascii") if body else "",
                "body": "",
            }
        except URLError as e:
            return {"ok": False, "error": f"fallback_url:{e.reason!s}"}
        except Exception as e:
            return {"ok": False, "error": f"fallback:{e!s}"}

        code = resp.getcode()
        if 300 <= code < 400:
            loc = resp.headers.get("Location") or resp.headers.get("location")
            resp.close()
            if loc:
                current = urljoin(current, loc.strip())
                continue
            return {"ok": False, "error": "fallback_redirect_noloc"}

        try:
            body = resp.read(max_response_bytes) if method == "GET" else b""
            hdr_list = _hdr_list(resp)
            resp.close()
        except Exception as e:
            try:
                resp.close()
            except Exception:
                pass
            return {"ok": False, "error": f"fallback_read:{e!s}"}
        return {
            "ok": True,
            "status": int(code),
            "headers": hdr_list,
            "body_b64": base64.standard_b64encode(body).decode("ascii") if body else "",
            "body": "",
        }
    return {"ok": False, "error": "fallback_redirect_limit"}
