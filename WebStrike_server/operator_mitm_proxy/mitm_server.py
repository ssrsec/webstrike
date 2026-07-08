"""本机 HTTP(S) 代理：CONNECT MITM + 经 SyncBridge 转发。"""
from __future__ import annotations

import base64
import logging
import socket
import ssl
import threading
from http import HTTPStatus
from typing import TYPE_CHECKING

from operator_mitm_proxy.adaptive_filter import adaptive_filter
from operator_mitm_proxy.noise_filter import is_noise_request
from operator_mitm_proxy.routing_policy import DirectRoutingPolicy

if TYPE_CHECKING:
    from operator_mitm_proxy.bridge import SyncBridge
    from operator_mitm_proxy.ca_certs import HostCertFactory

logger = logging.getLogger(__name__)

_DROP_RESP = {
    "strict-transport-security",
    "content-security-policy",
    "content-security-policy-report-only",
    "report-to",
    "content-encoding",
    "content-length",
    # 本代理始终按完整 body 重算 Content-Length，勿再透传 chunked（否则与 CL 并存 → ERR_INVALID_CHUNKED_ENCODING）
    "transfer-encoding",
    "trailer",
}

# CORS 请求时由 forward_one_http 统一注入 ACA*，勿再透传上游同名头
_CORS_SKIP_IF_INJECT = frozenset(
    {
        "access-control-allow-credentials",
        "access-control-expose-headers",
        "access-control-allow-methods",
        "access-control-allow-headers",
        "access-control-max-age",
    }
)


def _aco_is_extension_origin(aco: str) -> bool:
    """扩展代发 fetch 时，站点常回 ACAO: chrome-extension://…，透传到真实页面会 CORS 失败（Outlook/百度等）。"""
    v = aco.strip().lower()
    return v.startswith("chrome-extension://") or v.startswith("moz-extension://")


def _should_forward_upstream_acao(
    aco_value: str, req_origin: str, *, is_cors: bool
) -> bool:
    """CORS 模式下仅当 ACAO 与浏览器请求的 Origin 一致时才透传；* 与下方注入的 ACAC:true 不兼容。"""
    av = aco_value.strip()
    if _aco_is_extension_origin(av):
        return False
    if not is_cors:
        return True
    if not req_origin:
        return not _aco_is_extension_origin(av)
    if av == "*":
        return False
    return av == req_origin


def _safe_sendall(sock: socket.socket, data: bytes) -> bool:
    """客户端提前断开时避免 BrokenPipe 刷屏。"""
    try:
        sock.sendall(data)
        return True
    except (BrokenPipeError, ConnectionResetError, OSError, ssl.SSLError):
        return False


def _header_get(h: dict[str, str], name: str) -> str:
    ln = name.lower()
    for k, v in h.items():
        if k.lower() == ln:
            return v
    return ""


def pre_judge_cors(headers: dict[str, str]) -> str:
    m = _header_get(headers, "sec-fetch-mode")
    if m == "cors":
        return "cors"
    if m == "no-cors":
        return "no-cors"
    if _header_get(headers, "origin"):
        return "cors"
    return "no-cors"


def filter_forward_headers(headers: dict[str, str]) -> dict[str, str]:
    drop = {
        "user-agent",
        "upgrade-insecure-requests",
        "cache-control",
        "pragma",
        "priority",
        "origin",
        "connection",
        "proxy-connection",
        "keep-alive",
        "accept-encoding",
        "expect",
    }
    out: dict[str, str] = {}
    for k, v in headers.items():
        lk = k.lower()
        if lk in drop:
            continue
        if lk.startswith("sec-fetch"):
            continue
        out[k] = v
    return out


def parse_connect_target(target: str) -> tuple[str, int]:
    t = target.strip()
    if t.startswith("["):
        end = t.rfind("]:")
        if end >= 2:
            return t[1:end], int(t[end + 2 :])
    if ":" in t:
        host, ps = t.rsplit(":", 1)
        return host, int(ps)
    return t, 443


def read_until_double_crlf(sock: socket.socket, buf: bytearray) -> None:
    while b"\r\n\r\n" not in buf:
        if len(buf) > 65536:
            raise ValueError("headers too large")
        chunk = sock.recv(8192)
        if not chunk:
            raise EOFError()
        buf.extend(chunk)


def parse_request_header_block(head: bytes) -> tuple[str, str, str, dict[str, str], bytes]:
    """返回 method, path, http_version, headers(保留原始键名), 已消耗 body 前缀（在 \\r\\n\\r\\n 之后）。"""
    if b"\r\n\r\n" not in head:
        raise ValueError("incomplete headers")
    raw_headers, rest = head.split(b"\r\n\r\n", 1)
    lines = raw_headers.decode("iso-8859-1", errors="replace").split("\r\n")
    if not lines or not lines[0].strip():
        raise ValueError("bad request line")
    parts = lines[0].split()
    if len(parts) < 2:
        raise ValueError("bad request line")
    method = parts[0]
    path = parts[1]
    ver = parts[2] if len(parts) > 2 else "HTTP/1.1"
    hdrs: dict[str, str] = {}
    for line in lines[1:]:
        if not line.strip():
            continue
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        hdrs[k.strip()] = v.strip()
    return method, path, ver, hdrs, rest


def read_full_body(sock: socket.socket, prefix: bytes, total_len: int) -> bytes:
    body = bytearray(prefix)
    while len(body) < total_len:
        need = total_len - len(body)
        chunk = sock.recv(min(65536, need))
        if not chunk:
            break
        body.extend(chunk)
    return bytes(body[:total_len])


def cors_preflight_reply(sock: socket.socket, headers: dict[str, str]) -> bool:
    origin_hdr = _header_get(headers, "origin")
    origin = origin_hdr if origin_hdr else "*"
    lines = [
        "HTTP/1.1 204 No Content",
        f"Access-Control-Allow-Origin: {origin}",
    ]
    if origin_hdr:
        lines.append("Access-Control-Allow-Credentials: true")
    methods = "GET,POST,PUT,DELETE,PATCH,OPTIONS"
    rm = _header_get(headers, "access-control-request-method")
    if rm:
        methods = rm
    for x in methods.split(","):
        lines.append(f"Access-Control-Allow-Methods: {x.strip()}")
    rh = _header_get(headers, "access-control-request-headers")
    allow_headers = rh if rh else "Content-Type"
    for x in allow_headers.split(","):
        lines.append(f"Access-Control-Allow-Headers: {x.strip()}")
    lines.extend(["", ""])
    data = "\r\n".join(lines).encode("iso-8859-1")
    return _safe_sendall(sock, data)


def prepare_request_url(path: str, host_header: str, default_host: str) -> str:
    if path.startswith("http://") or path.startswith("https://"):
        return path
    host = host_header or default_host
    return f"https://{host}{path}"


def _emit_upstream_response(
    sock: socket.socket,
    fr: dict,
    hdrs: dict[str, str],
) -> bool:
    """将 bridge.fetch / 本机直出 的统一结构写回 TLS/明文 socket。"""
    if not fr.get("ok", False):
        err = str(fr.get("error") or "upstream_error")
        msg = f"HTTP/1.1 502 Bad Gateway\r\nContent-Type: text/plain; charset=utf-8\r\nContent-Length: {len(err.encode())}\r\nConnection: close\r\n\r\n{err}"
        _safe_sendall(sock, msg.encode())
        return False

    status = int(fr.get("status") or 502)
    try:
        phrase = HTTPStatus(status).phrase
    except ValueError:
        phrase = "Error"
    header_pairs = fr.get("headers") or []
    out_lines = [f"HTTP/1.1 {status} {phrase}"]
    header_keys_expose: list[str] = []
    is_cors = pre_judge_cors(hdrs) == "cors"
    req_origin = _header_get(hdrs, "origin")
    saw_upstream_acao = False
    if isinstance(header_pairs, list):
        for pair in header_pairs:
            if not isinstance(pair, (list, tuple)) or len(pair) < 2:
                continue
            k, v = str(pair[0]), str(pair[1])
            lk = k.lower()
            if lk in _DROP_RESP:
                continue
            if is_cors and lk in _CORS_SKIP_IF_INJECT:
                continue
            if lk == "access-control-allow-origin":
                if not _should_forward_upstream_acao(
                    v, req_origin, is_cors=is_cors
                ):
                    continue
                saw_upstream_acao = True
            out_lines.append(f"{k}: {v}")
            header_keys_expose.append(k)

    b64 = fr.get("body_b64") or ""
    body_bytes: bytes
    if isinstance(b64, str) and b64:
        try:
            body_bytes = base64.standard_b64decode(b64)
        except Exception:
            body_bytes = b""
    else:
        b = fr.get("body")
        if isinstance(b, str):
            body_bytes = b.encode("utf-8")
        elif isinstance(b, (bytes, bytearray)):
            body_bytes = bytes(b)
        else:
            body_bytes = b""
    out_lines.append(f"Content-Length: {len(body_bytes)}")

    if is_cors:
        if not saw_upstream_acao:
            o = _header_get(hdrs, "origin")
            if o:
                out_lines.append(f"Access-Control-Allow-Origin: {o}")
        out_lines.append("Access-Control-Allow-Credentials: true")
        if header_keys_expose:
            out_lines.append(f"Access-Control-Expose-Headers: {','.join(header_keys_expose)}")

    out_lines.extend(["", ""])
    if not _safe_sendall(
        sock, "\r\n".join(out_lines).encode("iso-8859-1") + body_bytes
    ):
        return False
    return _header_get(hdrs, "connection").lower() != "close"


_DROP_204 = b"HTTP/1.1 204 No Content\r\nContent-Length: 0\r\nConnection: keep-alive\r\n\r\n"


_VALID_HTTP_METHODS = frozenset({
    "GET", "HEAD", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "TRACE", "CONNECT",
})


def forward_one_http(
    sock: socket.socket,
    head: bytes,
    bridge: SyncBridge,
    *,
    default_host: str = "",
    routing: DirectRoutingPolicy | None = None,
) -> bool:
    method, path, _ver, hdrs, rest = parse_request_header_block(head)
    if method.upper() not in _VALID_HTTP_METHODS:
        logger.debug("[PROXY] drop non-HTTP data (method=%r) from %s", method[:20], default_host[:40])
        return False
    if method.upper() == "OPTIONS" and (
        _header_get(hdrs, "access-control-request-method")
        or _header_get(hdrs, "origin")
    ):
        if not cors_preflight_reply(sock, hdrs):
            return False
        return _header_get(hdrs, "connection").lower() != "close"

    import time as _time

    host_header = _header_get(hdrs, "host")
    if is_noise_request(host_header, path, routing):
        logger.info("[PROXY] NOISE_DROP %s %s%s", method.upper(), host_header, path[:60])
        return _safe_sendall(sock, _DROP_204)

    _origin_key = (host_header or default_host).lower().split(":")[0]
    _suppressed, _suppress_reason = adaptive_filter.should_suppress(_origin_key)

    expect_hdr = _header_get(hdrs, "expect")
    if expect_hdr and "100-continue" in expect_hdr.lower():
        _safe_sendall(sock, b"HTTP/1.1 100 Continue\r\n\r\n")

    try:
        clen = int(_header_get(hdrs, "content-length") or "0")
    except ValueError:
        clen = 0
    body = read_full_body(sock, rest, clen) if clen > 0 else rest
    body_b64 = base64.standard_b64encode(body).decode("ascii") if body else ""

    url = prepare_request_url(path, host_header, default_host)
    fwd = filter_forward_headers(hdrs)
    max_bytes = 64 << 20

    _t0 = _time.monotonic()
    _route = "agent"
    fr: dict | None = None
    if routing is not None:
        from operator_mitm_proxy.direct_http import direct_https_fetch

        try_direct, dr_reason = routing.should_try_direct(
            method.upper(),
            host_header,
            hdrs,
            body_len=len(body),
        )
        logger.info(
            "[PROXY] >>> %s %s direct=%s reason=%s",
            method.upper(), url[:120], try_direct, dr_reason,
        )
        if try_direct:
            _route = "direct"
            fr = direct_https_fetch(
                url,
                method.upper(),
                fwd,
                policy=routing,
                max_response_bytes=max_bytes,
            )
            _direct_status = int(fr.get("status") or 0)
            if fr.get("ok") and 200 <= _direct_status < 400:
                pass
            elif routing.fallback_to_agent_on_direct_failure:
                logger.info(
                    "[PROXY] direct_fail→agent err=%s %s",
                    fr.get("error"), url[:80],
                )
                fr = None
                _route = "agent(fallback)"
            else:
                err = str(fr.get("error") or "direct_failed")
                msg = f"HTTP/1.1 502 Bad Gateway\r\nContent-Type: text/plain; charset=utf-8\r\nContent-Length: {len(err.encode())}\r\nConnection: close\r\n\r\n{err}"
                _safe_sendall(sock, msg.encode())
                logger.info("[PROXY] <<< direct_502 %.1fs %s", _time.monotonic() - _t0, url[:80])
                return False
    else:
        logger.info("[PROXY] >>> %s %s (no routing)", method.upper(), url[:120])

    if fr is None or not fr.get("ok"):
        fr = bridge.fetch(
            method=method.upper(),
            url=url,
            headers=fwd,
            body_b64=body_b64,
            max_bytes=max_bytes,
            extra={"in_tab_context": True},
        )

    _elapsed = _time.monotonic() - _t0
    _ok = fr.get("ok", False)
    _st = fr.get("status", "?")
    _err = fr.get("error", "")
    _blen = len(fr.get("body_b64", "") or "") + len(fr.get("body", "") or "")

    _err_low = str(_err).lower()
    if not _ok and "invalid value for state" in _err_low:
        _time.sleep(6)
        try:
            _intab_fr = bridge.fetch(
                method=method.upper(),
                url=url,
                headers=fwd,
                body_b64=body_b64,
                max_bytes=max_bytes,
                extra={
                    "in_tab_context": True,
                    "operator_mitm_no_auto_tab": False,
                    "allow_tab_fallback": True,
                },
            )
            if _intab_fr.get("ok"):
                fr = _intab_fr
                _ok = True
                _st = fr.get("status", "?")
                _err = ""
                _blen = len(fr.get("body_b64", "") or "") + len(fr.get("body", "") or "")
                _route = "agent(intab_retry)"
                _elapsed = _time.monotonic() - _t0
                logger.info(
                    "[PROXY] <<< %s ok=%s status=%s route=%s body=%dB %.1fs (INTAB_RETRY) %s",
                    method.upper(), _ok, _st, _route, _blen, _elapsed, url[:80],
                )
            else:
                logger.info(
                    "[PROXY] INTAB_RETRY_FAILED %s err=%s %s",
                    method.upper(), str(_intab_fr.get("error", "?"))[:60], url[:80],
                )
        except Exception as _itr_err:
            logger.info("[PROXY] INTAB_RETRY_EXCEPTION: %s %s", _itr_err, url[:80])

    _should_fallback = (
        not _ok
        and ("invalid value for state" in _err_low or "agent_ws_offline" in _err_low)
    )
    if _should_fallback:
        try:
            from operator_mitm_proxy.direct_http_fallback import direct_fallback_fetch
            _fb_url = url
            if _fb_url.startswith("http://"):
                _fb_url = "https://" + _fb_url[7:]
            if _fb_url.startswith("https://"):
                _proxy = ""
                if routing is not None:
                    _proxy = getattr(routing, "direct_proxy", "") or ""
                _agent_cookies = str(fr.get("_cookies") or "") if isinstance(fr, dict) else ""
                _fb = direct_fallback_fetch(_fb_url, method.upper(), fwd, body=body, max_response_bytes=max_bytes, proxy_url=_proxy, cookie_header=_agent_cookies)
                if not _fb.get("ok") and _proxy:
                    _fb = direct_fallback_fetch(_fb_url, method.upper(), fwd, body=body, max_response_bytes=max_bytes, proxy_url="", cookie_header=_agent_cookies)
                if _fb.get("ok"):
                    fr = _fb
                    _ok = True
                    _st = fr.get("status", "?")
                    _err = ""
                    _blen = len(fr.get("body_b64", "") or "") + len(fr.get("body", "") or "")
                    _route = "direct(sw_fallback+cookie)" if _agent_cookies else "direct(sw_fallback)"
                    _elapsed = _time.monotonic() - _t0
                    logger.info(
                        "[PROXY] <<< %s ok=%s status=%s route=%s body=%dB %.1fs (SW_FALLBACK) %s",
                        method.upper(), _ok, _st, _route, _blen, _elapsed, url[:80],
                    )
                else:
                    logger.info("[PROXY] sw_fallback FAILED %s err=%s", _fb_url[:80], _fb.get("error", "?")[:60])
        except Exception as _fb_err:
            logger.info("[PROXY] sw_fallback EXCEPTION: %s", _fb_err)

    if not (_ok and _route in ("direct(sw_fallback)", "direct(sw_fallback+cookie)")):
        logger.info(
            "[PROXY] <<< %s ok=%s status=%s route=%s body=%dB %.1fs err=%s %s",
            method.upper(), _ok, _st, _route, _blen, _elapsed,
            _err[:60] if _err else "-", url[:80],
        )

    if _route not in ("direct", "direct(sw_fallback)", "direct(sw_fallback+cookie)"):
        adaptive_filter.record_result(_origin_key, _ok, _err)

    return _emit_upstream_response(sock, fr, hdrs)


def client_thread_entry(
    sock: socket.socket,
    addr: tuple,
    bridge: SyncBridge,
    cert_factory: HostCertFactory,
    routing: DirectRoutingPolicy | None = None,
) -> None:
    try:
        sock.settimeout(70)
    except OSError:
        return

    buf = bytearray()
    try:
        read_until_double_crlf(sock, buf)
    except (EOFError, ValueError):
        try:
            sock.close()
        except OSError:
            pass
        return

    head = bytes(buf)
    try:
        method, path, _v, _h, _r = parse_request_header_block(head)
    except ValueError:
        try:
            sock.close()
        except OSError:
            pass
        return

    if method.upper() == "CONNECT":
        host, _port = parse_connect_target(path)
        if is_noise_request(host, "/", routing):
            logger.info("[PROXY] NOISE_DROP CONNECT %s:%s", host, _port)
            try:
                sock.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")
                sock.close()
            except OSError:
                pass
            return
        try:
            sock.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")
        except OSError:
            try:
                sock.close()
            except OSError:
                pass
            return
        ctx = cert_factory.ssl_context_for_host(host)
        try:
            ssl_sock = ctx.wrap_socket(sock, server_side=True, suppress_ragged_eofs=True)
        except Exception as e:
            logger.debug("tls handshake failed: %s", e)
            return
        try:
            while True:
                ib = bytearray()
                try:
                    read_until_double_crlf(ssl_sock, ib)
                except (EOFError, ssl.SSLError, OSError, ValueError, TimeoutError):
                    break
                keep = forward_one_http(
                    ssl_sock, bytes(ib), bridge, default_host=host, routing=routing
                )
                if not keep:
                    break
        finally:
            try:
                ssl_sock.close()
            except OSError:
                pass
        return

    try:
        cur = head
        while True:
            keep = forward_one_http(sock, cur, bridge, default_host="", routing=routing)
            if not keep:
                break
            nxt = bytearray()
            try:
                read_until_double_crlf(sock, nxt)
            except (EOFError, ValueError, TimeoutError, OSError):
                break
            cur = bytes(nxt)
    finally:
        try:
            sock.close()
        except OSError:
            pass


def run_tcp_server(
    listen: str,
    bridge: SyncBridge,
    cert_factory: HostCertFactory,
    stop_event: threading.Event | None = None,
    srv_holder: dict | None = None,
    routing: DirectRoutingPolicy | None = None,
) -> None:
    if listen.startswith("["):
        end = listen.rfind("]:")
        if end < 2:
            raise ValueError(f"无效监听地址: {listen}")
        host = listen[1:end]
        port = int(listen[end + 2 :])
        family = socket.AF_INET6
    elif listen.count(":") == 1:
        host, port_s = listen.split(":", 1)
        port = int(port_s)
        family = socket.AF_INET
    else:
        host, port = "127.0.0.1", int(listen)
        family = socket.AF_INET

    srv = socket.socket(family, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        if family == socket.AF_INET6:
            srv.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
    except OSError:
        pass
    srv.bind((host, port))
    srv.listen(256)
    if srv_holder is not None:
        srv_holder["srv"] = srv
    logger.info("WebStrike operator_mitm_proxy 监听 %s:%s", host, port)
    while stop_event is None or not stop_event.is_set():
        if stop_event and stop_event.is_set():
            break
        srv.settimeout(1.0)
        try:
            conn, addr = srv.accept()
        except socket.timeout:
            continue
        except OSError:
            break
        t = threading.Thread(
            target=client_thread_entry,
            args=(conn, addr, bridge, cert_factory, routing),
            daemon=True,
        )
        t.start()
    try:
        srv.close()
    except OSError:
        pass
