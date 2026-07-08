#!/bin/sh
# 首启生成自签证书（含本机 IPv4 SAN，便于 https://内网IP 访问）；Agent 仍直连 webstrike_server 的 HTTP 端口，不受影响。
set -e
C="${WEBSTRIKE_CONSOLE_PORT:-65535}"
A="${WEBSTRIKE_AGENT_PORT:-8080}"
TLS_DIR=/etc/nginx/tls
mkdir -p "$TLS_DIR"
if [ ! -s "$TLS_DIR/cert.pem" ] || [ ! -s "$TLS_DIR/key.pem" ]; then
  echo "webstrike-nginx: generating self-signed TLS (volume empty or first boot)"
  EXTRA=""
  if [ -n "$WEBSTRIKE_TLS_SAN_IP" ]; then
    IP="$WEBSTRIKE_TLS_SAN_IP"
    case "$IP" in
      *:*)
        # 粗略识别 IPv6，避免误当主机名
        EXTRA=",IP:${IP}"
        ;;
      *[!0-9.]*)
        ;;
      *)
        EXTRA=",IP:${IP}"
        ;;
    esac
  fi
  openssl req -x509 -nodes -newkey rsa:2048 -days 825 \
    -keyout "$TLS_DIR/key.pem" -out "$TLS_DIR/cert.pem" \
    -subj "/CN=localhost" \
    -addext "subjectAltName=DNS:localhost,IP:127.0.0.1${EXTRA}"
fi
sed -e "s/__CONSOLE_PORT__/${C}/g" -e "s/__AGENT_PORT__/${A}/g" \
  /etc/nginx/conf.d/default.conf.in > /etc/nginx/conf.d/default.conf
exec /docker-entrypoint.sh "$@"
