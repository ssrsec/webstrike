"""
本机 HTTPS 直出（系统 CA），供分流路径使用；含重定向校验与体积上限。
"""
from __future__ import annotations

import base64
import http.client
import logging
import socket
import ssl
from http.client import HTTPResponse
from typing import TYPE_CHECKING
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import (
    HTTPRedirectHandler,
    HTTPSHandler,
    ProxyHandler,
    Request,
    build_opener,
)


class _IPv4HTTPSConnection(http.client.HTTPSConnection):
    """强制 IPv4，防止直出请求走 IPv6 泄露操作员真实地址。"""

    def connect(self):
        host = self.host
        port = self.port or 443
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
        server_hostname = self._tunnel_host or self.host
        self.sock = ctx.wrap_socket(self.sock, server_hostname=server_hostname)


class _IPv4HTTPSHandler(HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_IPv4HTTPSConnection, req, context=self._context)

from operator_mitm_proxy.routing_policy import validate_direct_redirect_url

if TYPE_CHECKING:
    from operator_mitm_proxy.routing_policy import DirectRoutingPolicy

logger = logging.getLogger(__name__)

_MAX_REDIRECTS = 8


class _NoRedirect(HTTPRedirectHandler):
    """不自动跟随重定向，由调用方读 Location 并校验白名单后再发起下一跳。"""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _headers_dict_to_list(resp: HTTPResponse | HTTPError) -> list[list[str]]:
    out: list[list[str]] = []
    for k, v in resp.headers.items():
        out.append([k, v])
    return out


def _response_from_httperror(
    e: HTTPError, max_response_bytes: int
) -> dict:
    try:
        body = e.read(max_response_bytes + 1)
    except Exception:
        body = b""
    if len(body) > max_response_bytes:
        body = body[:max_response_bytes]
    b64 = base64.standard_b64encode(body).decode("ascii") if body else ""
    return {
        "ok": True,
        "status": int(e.code),
        "headers": _headers_dict_to_list(e),
        "body_b64": b64,
        "body": "",
    }


def direct_https_fetch(
    url: str,
    method: str,
    headers: dict[str, str],
    *,
    policy: DirectRoutingPolicy,
    max_response_bytes: int,
    timeout_sec: float = 8.0,
) -> dict:
    """
    返回与 bridge.fetch 归一化前兼容的结构：
    ok, status, headers(list[[k,v]]), body_b64?, body?, error
    """
    m = (method or "GET").strip().upper()
    if m not in ("GET", "HEAD"):
        return {"ok": False, "error": "direct_bad_method"}

    ctx = ssl.create_default_context()
    handlers: list = [_NoRedirect()]
    proxy_url = getattr(policy, "direct_proxy", "") or ""
    if proxy_url:
        handlers.append(ProxyHandler({"https": proxy_url, "http": proxy_url}))
        handlers.append(HTTPSHandler(context=ctx))
    else:
        handlers.append(_IPv4HTTPSHandler(context=ctx))
    opener = build_opener(*handlers)

    current = url
    hop = 0

    while hop <= _MAX_REDIRECTS:
        hop += 1
        if not validate_direct_redirect_url(current, policy):
            return {"ok": False, "error": "direct_url_not_allowed"}

        hdrs = {k: v for k, v in headers.items() if k.lower() != "host"}
        req = Request(current, method=m, headers=hdrs)

        try:
            resp = opener.open(req, timeout=timeout_sec)
        except HTTPError as e:
            code = int(e.code)
            if 300 <= code < 400:
                loc = e.headers.get("Location") or e.headers.get("location")
                if loc and hop < _MAX_REDIRECTS:
                    next_u = urljoin(current, loc.strip())
                    if not validate_direct_redirect_url(next_u, policy):
                        return {"ok": False, "error": "direct_redirect_forbidden"}
                    current = next_u
                    continue
                return {"ok": False, "error": "direct_redirect_no_location"}
            return _response_from_httperror(e, max_response_bytes)
        except URLError as e:
            logger.debug("direct_https_fetch URLError: %s", e)
            return {"ok": False, "error": f"direct_urllib:{e.reason!s}"}
        except Exception as e:
            logger.debug("direct_https_fetch error: %s", e)
            return {"ok": False, "error": f"direct_error:{e!s}"}

        try:
            code = resp.getcode()
            if 300 <= code < 400:
                loc = resp.headers.get("Location") or resp.headers.get("location")
                resp.close()
                if not loc or hop >= _MAX_REDIRECTS:
                    return {"ok": False, "error": "direct_redirect_limit"}
                next_u = urljoin(current, loc.strip())
                if not validate_direct_redirect_url(next_u, policy):
                    return {"ok": False, "error": "direct_redirect_forbidden"}
                current = next_u
                continue

            body = b""
            if m == "GET":
                body = resp.read(max_response_bytes + 1)
                if len(body) > max_response_bytes:
                    body = body[:max_response_bytes]
            hdr_list = _headers_dict_to_list(resp)
            resp.close()
            b64 = base64.standard_b64encode(body).decode("ascii") if body else ""
            return {
                "ok": True,
                "status": int(code),
                "headers": hdr_list,
                "body_b64": b64,
                "body": "",
            }
        except Exception as e:
            try:
                resp.close()
            except Exception:
                pass
            return {"ok": False, "error": f"direct_read:{e!s}"}

    return {"ok": False, "error": "direct_redirect_exhausted"}
