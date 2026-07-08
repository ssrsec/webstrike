#!/usr/bin/env bash
# 构建镜像并导出为离线部署目录（镜像包 + compose + 管理脚本）。
# 用法：./scripts/export_release.sh [--console-port N] [--agent-port N]
# 产物：release/ 目录，复制到目标环境即可加载启动。
set -euo pipefail
cd "$(dirname "$0")/.."

WEBSTRIKE_CONSOLE_PORT="${WEBSTRIKE_CONSOLE_PORT:-65535}"
WEBSTRIKE_AGENT_PORT="${WEBSTRIKE_AGENT_PORT:-8080}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --console-port) WEBSTRIKE_CONSOLE_PORT="$2"; shift 2 ;;
    --agent-port)   WEBSTRIKE_AGENT_PORT="$2";   shift 2 ;;
    *) echo "未知参数: $1"; exit 1 ;;
  esac
done
export WEBSTRIKE_CONSOLE_PORT WEBSTRIKE_AGENT_PORT

P=webstrike
F=deploy/docker-compose.prod.yml
OUT=release
IMGS=(webstrike_db webstrike_server webstrike_nginx)

echo "[1/4] 构建镜像..."

# 暂存明文后端到 backend/dist（排除 venv/缓存/密钥/数据），供 Dockerfile COPY 进镜像
rm -rf backend/dist
rsync -a --exclude='venv' --exclude='__pycache__' --exclude='dist' --exclude='.env' --exclude='.git' --exclude='.data' backend/ backend/dist/

# CRX key
CRX_KEY="backend/data/keys/extension.pem"
if [[ ! -f "$CRX_KEY" ]]; then
  mkdir -p backend/data/keys
  openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out "$CRX_KEY" 2>/dev/null
fi

docker compose -p "$P" -f "$F" build --quiet

echo "[2/4] 导出镜像..."
rm -rf "$OUT"
mkdir -p "$OUT/images"
for img in "${IMGS[@]}"; do
  docker save "${img}:latest" | gzip > "$OUT/images/${img}.tar.gz"
done

echo "[3/4] 生成 compose 与管理脚本..."

# docker-compose.yml（无 build 段）
cat > "$OUT/docker-compose.yml" <<YAML
networks:
  webstrike_network:
    name: webstrike_network
    driver: bridge

volumes:
  webstrike_mongo_data:
    name: webstrike_mongo_data
  webstrike_console_tls:
    name: webstrike_console_tls

services:
  webstrike_db:
    image: webstrike_db:latest
    container_name: webstrike_db
    restart: unless-stopped
    networks: [webstrike_network]
    volumes: [webstrike_mongo_data:/data/db]
    environment:
      MONGO_INITDB_DATABASE: webstrike

  webstrike_server:
    image: webstrike_server:latest
    container_name: webstrike_server
    restart: unless-stopped
    ports: ["\${WEBSTRIKE_AGENT_PORT:-8080}:\${WEBSTRIKE_AGENT_PORT:-8080}"]
    networks: [webstrike_network]
    environment:
      MONGODB_HOST: webstrike_db
      MONGODB_PORT: "27017"
      MONGODB_DB_NAME: webstrike
      WEBSTRIKE_AGENT_PORT: \${WEBSTRIKE_AGENT_PORT:-8080}
      WEB_CONCURRENCY: "1"
      EXTENSION_CRX_PRIVATE_KEY_PATH: data/keys/extension.pem
      WEBSTRIKE_LOG_LEVEL: \${WEBSTRIKE_LOG_LEVEL:-INFO}
    depends_on: [webstrike_db]

  webstrike_nginx:
    image: webstrike_nginx:latest
    container_name: webstrike_nginx
    restart: unless-stopped
    networks: [webstrike_network]
    environment:
      WEBSTRIKE_CONSOLE_PORT: \${WEBSTRIKE_CONSOLE_PORT:-65535}
      WEBSTRIKE_AGENT_PORT: \${WEBSTRIKE_AGENT_PORT:-8080}
      WEBSTRIKE_TLS_SAN_IP: \${WEBSTRIKE_TLS_SAN_IP:-}
    volumes: [webstrike_console_tls:/etc/nginx/tls]
    ports: ["\${WEBSTRIKE_CONSOLE_PORT:-65535}:\${WEBSTRIKE_CONSOLE_PORT:-65535}"]
    depends_on: [webstrike_server]
YAML

# .env
cat > "$OUT/.env" <<ENV
WEBSTRIKE_CONSOLE_PORT=${WEBSTRIKE_CONSOLE_PORT}
WEBSTRIKE_AGENT_PORT=${WEBSTRIKE_AGENT_PORT}
WEBSTRIKE_TLS_SAN_IP=
WEBSTRIKE_LOG_LEVEL=INFO
ENV

# start.sh
cat > "$OUT/start.sh" <<'STARTSH'
#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

# 首次：加载镜像
if ! docker image inspect webstrike_server:latest >/dev/null 2>&1; then
  echo "首次运行，正在加载镜像..."
  for f in images/*.tar.gz; do
    docker load < "$f"
  done
fi

# 探测 TLS SAN IP
if [[ -z "${WEBSTRIKE_TLS_SAN_IP:-}" ]] && command -v ip >/dev/null 2>&1; then
  export WEBSTRIKE_TLS_SAN_IP=$(ip -4 route get 8.8.8.8 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i=="src"){print $(i+1);exit}}' || true)
fi

FIRST_BOOT=0
if ! docker ps -q -f name=webstrike_server 2>/dev/null | grep -q .; then
  FIRST_BOOT=1
fi

docker compose -p webstrike up -d

if [[ "$FIRST_BOOT" == "1" ]]; then
  sleep 3
  echo ""
  docker logs webstrike_server 2>&1 | grep -A5 "已创建初始管理员" || true
  echo ""
  CP=$(grep WEBSTRIKE_CONSOLE_PORT .env 2>/dev/null | cut -d= -f2)
  CP=${CP:-65535}
  echo "控制台: https://127.0.0.1:${CP}/"
fi
STARTSH
chmod +x "$OUT/start.sh"

# stop.sh
cat > "$OUT/stop.sh" <<'STOPSH'
#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
docker compose -p webstrike stop
echo "已停止。"
STOPSH
chmod +x "$OUT/stop.sh"

# uninstall.sh
cat > "$OUT/uninstall.sh" <<'UNINSTSH'
#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
echo "将删除所有容器、数据卷和镜像。"
read -rp "确认请输入 yes: " ans
if [[ "$(echo "$ans" | tr '[:upper:]' '[:lower:]')" != "yes" ]]; then
  echo "已取消。"; exit 1
fi
docker compose -p webstrike down --remove-orphans -v 2>/dev/null || true
docker volume rm webstrike_mongo_data webstrike_console_tls 2>/dev/null || true
docker network rm webstrike_network 2>/dev/null || true
docker rmi -f webstrike_db:latest webstrike_server:latest webstrike_nginx:latest 2>/dev/null || true
echo "已卸载。"
UNINSTSH
chmod +x "$OUT/uninstall.sh"

# reset-admin.sh
cat > "$OUT/reset-admin.sh" <<'RESETSH'
#!/usr/bin/env bash
set -euo pipefail
docker exec -it webstrike_server python -m tools.server_cli reset-admin "$@"
RESETSH
chmod +x "$OUT/reset-admin.sh"

echo "[4/4] 完成"
echo ""
du -sh "$OUT/images"/*.tar.gz 2>/dev/null || true
echo ""
echo "部署目录: $(cd "$OUT" && pwd)"
echo "内容: docker-compose.yml + 镜像 + start/stop/uninstall/reset-admin"
