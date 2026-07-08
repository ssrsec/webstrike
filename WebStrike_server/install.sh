#!/usr/bin/env bash
# 在 WebStrike 目录执行
#   ./install.sh              构建并后台启动
#   ./install.sh build        仅构建镜像
#   ./install.sh --help
#
# 端口（宿主机映射，可通过参数或环境变量覆盖）：
#   控制台（Nginx）     默认 65535，HTTPS 自签  → WEBSTRIKE_CONSOLE_PORT
#   Agent 通信（后端）   默认 8080，HTTP       → WEBSTRIKE_AGENT_PORT
# 示例：
#   ./install.sh --console-port 8443 --agent-port 9000
#   WEBSTRIKE_CONSOLE_PORT=8080 WEBSTRIKE_AGENT_PORT=8000 ./install.sh
#   WEBSTRIKE_TLS_SAN_IP=10.0.10.16 ./install.sh   # 证书 SAN 额外包含该 IP（探测不准时）
#
# 跳过构建前清理：SKIP_CLEAN=1 ./install.sh
set -euo pipefail
cd "$(dirname "$0")"
P=webstrike
F=deploy/docker-compose.prod.yml

WEBSTRIKE_CONSOLE_PORT="${WEBSTRIKE_CONSOLE_PORT:-65535}"
WEBSTRIKE_AGENT_PORT="${WEBSTRIKE_AGENT_PORT:-8080}"
DO_BUILD=0

_validate_port() {
  local name="$1" val="$2"
  if ! [[ "$val" =~ ^[0-9]+$ ]]; then
    echo "错误：${name} 须为数字，当前: ${val}"
    exit 1
  fi
  if (( val < 1 || val > 65535 )); then
    echo "错误：${name} 须在 1–65535 之间，当前: ${val}"
    exit 1
  fi
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    build)
      DO_BUILD=1
      shift
      ;;
    --console-port)
      [[ -n "${2:-}" ]] || { echo "错误：--console-port 需要端口号"; exit 1; }
      WEBSTRIKE_CONSOLE_PORT="$2"
      shift 2
      ;;
    --agent-port)
      [[ -n "${2:-}" ]] || { echo "错误：--agent-port 需要端口号"; exit 1; }
      WEBSTRIKE_AGENT_PORT="$2"
      shift 2
      ;;
    -h | --help)
      cat <<'EOF'
用法: ./install.sh [build] [--console-port N] [--agent-port N]

  build              仅构建镜像，不启动
  --console-port N   控制台（Nginx）宿主机端口，默认 65535；协议为 HTTPS 自签（环境变量 WEBSTRIKE_CONSOLE_PORT）
  --agent-port N     Agent 通信（后端）宿主机端口，默认 8080，仍为 HTTP（环境变量 WEBSTRIKE_AGENT_PORT）

示例:
  ./install.sh --console-port 8443 --agent-port 9000
  WEBSTRIKE_CONSOLE_PORT=8080 WEBSTRIKE_AGENT_PORT=8000 ./install.sh
  WEBSTRIKE_TLS_SAN_IP=10.0.10.16 ./install.sh   # 证书 SAN 含该 IP（多网卡或自动探测不准时）

另见: SKIP_CLEAN=1
EOF
      exit 0
      ;;
    *)
      echo "未知参数: $1"
      echo "用法: $0 [build] [--console-port N] [--agent-port N]  或  $0 --help"
      exit 1
      ;;
  esac
done

_validate_port "WEBSTRIKE_CONSOLE_PORT（控制台）" "$WEBSTRIKE_CONSOLE_PORT"
_validate_port "WEBSTRIKE_AGENT_PORT（Agent 通信）" "$WEBSTRIKE_AGENT_PORT"

export WEBSTRIKE_CONSOLE_PORT WEBSTRIKE_AGENT_PORT

# 控制台 TLS：证书 SAN 含 127.0.0.1 + localhost +（可选）本机 IPv4，便于 https://内网IP 访问时少一步主机名告警
WEBSTRIKE_TLS_SAN_IP="${WEBSTRIKE_TLS_SAN_IP:-}"
if [[ -z "${WEBSTRIKE_TLS_SAN_IP}" ]] && command -v ip >/dev/null 2>&1; then
  WEBSTRIKE_TLS_SAN_IP=$(ip -4 route get 8.8.8.8 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i=="src"){print $(i+1);exit}}' || true)
fi
export WEBSTRIKE_TLS_SAN_IP

if [[ "${SKIP_CLEAN:-0}" != "1" ]]; then
  chmod +x scripts/clean-artifacts.sh 2>/dev/null || true
  ./scripts/clean-artifacts.sh
fi

# CRX 一键签名：私钥随仓库提供；若缺失则自动生成（便于全新 clone）
CRX_KEY="backend/data/keys/extension.pem"
if [[ ! -f "$CRX_KEY" ]]; then
  mkdir -p backend/data/keys
  openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out "$CRX_KEY"
  echo "已生成 CRX 签名私钥: $CRX_KEY"
fi

# 暂存明文后端到 backend/dist（排除 venv/缓存/密钥/数据），供 Dockerfile COPY 进镜像
rm -rf backend/dist
rsync -a --exclude='venv' --exclude='__pycache__' --exclude='dist' --exclude='.env' --exclude='.git' \
  --exclude='.data' \
  backend/ backend/dist/

if [[ "$DO_BUILD" == "1" ]]; then
  docker compose -p "$P" -f "$F" build
else
  docker compose -p "$P" -f "$F" up -d --build
  sleep 3
  echo ""
  docker logs webstrike_server 2>&1 | grep -A5 "已创建初始管理员" || true
  echo ""
  echo "控制台: https://127.0.0.1:${WEBSTRIKE_CONSOLE_PORT}/"
  [[ -n "${WEBSTRIKE_TLS_SAN_IP}" ]] && echo "局域网: https://${WEBSTRIKE_TLS_SAN_IP}:${WEBSTRIKE_CONSOLE_PORT}/"
  echo "Agent:  http://127.0.0.1:${WEBSTRIKE_AGENT_PORT}/"
fi
