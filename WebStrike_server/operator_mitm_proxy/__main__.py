"""
操作员本机 MITM HTTP(S) 代理：HTTPS 在操作员电脑终结，请求经 WebSocket 到 C2，由 Agent 扩展 fetch。

证书路径（与 --certdir 有关，导入系统信任的是「根证书」cert.pem）：
  • 未指定 --certdir：在当前工作目录下使用子目录 cert/，即
      <运行命令时的 cwd>/cert/cert.pem   （根证书，导入系统）
      <cwd>/cert/key.pem                 （私钥）
  • 指定 --certdir D:\\foo：证书直接在该目录下，即
      D:\\foo\\cert.pem 与 D:\\foo\\key.pem（不会再多一层 cert 文件夹）

动态签发的站点叶子证书缓存在 <CA目录>/cache/，无需导入系统。

使用示例（cwd = 含 operator_mitm_proxy 的上一级）：
  python3 -m pip install -r operator_mitm_proxy/requirements.txt
  python3 -m operator_mitm_proxy --ws "wss://..."
"""
from __future__ import annotations

import argparse
import logging
import signal
import ssl
import sys
import threading
from pathlib import Path
from urllib.parse import quote

from operator_mitm_proxy.bridge import SyncBridgePool, merge_ws_token
from operator_mitm_proxy.ca_certs import HostCertFactory, create_ca
from operator_mitm_proxy.mitm_server import run_tcp_server
from operator_mitm_proxy.routing_policy import DirectRoutingPolicy


def build_ws_url(base: str, session: str, token: str) -> str:
    b = base.rstrip("/")
    if b.startswith("https://"):
        ws_base = "wss://" + b[len("https://") :]
    elif b.startswith("http://"):
        ws_base = "ws://" + b[len("http://") :]
    else:
        raise SystemExit("base 须为 http:// 或 https://")
    return f"{ws_base}/api/v1/admin/operator-mitm/ws/{session}?token={quote(token, safe='')}"


def main() -> None:
    p = argparse.ArgumentParser(description="WebStrike 操作员本机 MITM 代理 (Python)")
    p.add_argument("--ws", default="", help="完整 WebSocket URL（含 session_id 与 token）")
    p.add_argument("--base", default="http://127.0.0.1:8000", help="C2 根 URL")
    p.add_argument("--session", default="", help="operator_mitm session_id")
    p.add_argument("--token", default="", help="控制台 JWT（可与 --ws 合并）")
    p.add_argument("--listen", default="127.0.0.1:9080", help="本机 HTTP 代理监听")
    p.add_argument(
        "--certdir",
        default="",
        metavar="DIR",
        help=(
            "存放本机 CA 的目录：该目录内为 cert.pem + key.pem；"
            "叶子证书缓存会在该目录下的 cache/。"
            "若不传本参数，则等价于使用「当前工作目录下的 cert 子目录」，"
            "即 cwd/cert/cert.pem（注意是多一层名为 cert 的文件夹）。"
        ),
    )
    p.add_argument(
        "-k",
        "--insecure",
        action="store_true",
        help="不校验控制台 wss 的服务端证书（一键部署多为自签 HTTPS；出现 CERTIFICATE_VERIFY_FAILED 时加上本参数）",
    )
    p.add_argument(
        "--direct-proxy",
        default="",
        metavar="URL",
        help=(
            "直出请求使用的上游 HTTP 代理（如 http://127.0.0.1:7890）。"
            "设置后，本机直出的 CDN 请求经此代理出去而非直连。"
            "不设则直出请求直连目标（需本机能访问该 CDN）。"
        ),
    )
    p.add_argument(
        "--ws-connections",
        type=int,
        default=8,
        metavar="N",
        help=(
            "到 C2 的 WebSocket 并行条数（默认 8，分散大回包帧阻塞 recv）。"
            "机器或 C2 较弱时可改为 4、2 或 1。"
        ),
    )
    args = p.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-5s  %(message)s",
        datefmt="%H:%M:%S",
    )

    ws_url = (args.ws or "").strip()
    if not ws_url:
        if not args.session or not args.token:
            sys.exit("请提供 --ws=... 或同时提供 --session 与 --token")
        ws_url = build_ws_url(args.base, args.session, args.token)
    else:
        ws_url = merge_ws_token(ws_url, (args.token or "").strip())

    # 未指定 --certdir → CA 在 cwd/cert/；指定 --certdir → CA 直接在 DIR/（无额外 cert 子目录）
    cert_root = Path(args.certdir).resolve() if args.certdir.strip() else Path.cwd() / "cert"
    cert_pem = cert_root / "cert.pem"
    key_pem = cert_root / "key.pem"
    if not cert_pem.is_file():
        create_ca(cert_pem, key_pem)
        logging.info("已生成 CA，请导入系统信任: %s", cert_pem.resolve())
    logging.info("代理监听: %s", args.listen)
    logging.info("根证书:   %s", cert_pem.resolve())

    factory = HostCertFactory(cert_pem, key_pem, cert_root)
    pkg_dir = Path(__file__).resolve().parent
    routing = DirectRoutingPolicy.load(pkg_dir / "builtin_routes.json")
    routing.direct_proxy = (args.direct_proxy or "").strip()
    logging.info("直出分流: %s | WS连接: %s | 出网代理: %s",
        "开" if routing.enabled else "关",
        int(args.ws_connections),
        routing.direct_proxy or "直连")

    try:
        bridge = SyncBridgePool(
            ws_url,
            n=int(args.ws_connections),
            insecure_tls=bool(args.insecure),
        )
    except ssl.SSLCertVerificationError:
        logging.error(
            "连控制台 WSS 失败：服务端证书校验不通过（常见原因：控制台为自签 HTTPS）。"
            "请在同一命令末尾加上 -k 再运行，例如: python3 -m operator_mitm_proxy --ws \"...\" -k"
        )
        sys.exit(1)
    stop = threading.Event()
    srv_holder: dict = {}

    def handle_sig(*_a: object) -> None:
        stop.set()
        bridge.close()
        s = srv_holder.get("srv")
        if s is not None:
            try:
                s.close()
            except OSError:
                pass

    signal.signal(signal.SIGINT, handle_sig)
    signal.signal(signal.SIGTERM, handle_sig)

    try:
        run_tcp_server(
            args.listen,
            bridge,
            factory,
            stop_event=stop,
            srv_holder=srv_holder,
            routing=routing,
        )
    finally:
        bridge.close()


if __name__ == "__main__":
    main()
