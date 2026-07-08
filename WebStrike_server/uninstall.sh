#!/usr/bin/env bash
# WebStrike 生产部署：一键彻底卸载（不卸载 Docker 引擎 / 不删其他项目）
#
# 将执行：
#   - docker compose down（停止并删除容器、删除 compose 声明的数据卷）
#   - 删除网络 webstrike_network、卷 webstrike_mongo_data（若仍有残留）
#   - 删除镜像 webstrike_server:latest、webstrike_nginx:latest、webstrike_db:latest
#
# 用法：
#   ./uninstall.sh           需输入 yes 确认
#   ./uninstall.sh -y        跳过确认（自动化/CI）
#   UNINSTALL_YES=1 ./uninstall.sh  同上
set -euo pipefail
cd "$(dirname "$0")"
P=webstrike
F=deploy/docker-compose.prod.yml

# 与 compose 中端口占位符一致；若安装时自定义过端口，请先 export 相同变量
export WEBSTRIKE_CONSOLE_PORT="${WEBSTRIKE_CONSOLE_PORT:-65535}"
export WEBSTRIKE_AGENT_PORT="${WEBSTRIKE_AGENT_PORT:-8080}"

need_confirm=1
if [[ "${1:-}" == "-y" ]] || [[ "${1:-}" == "--yes" ]] || [[ "${UNINSTALL_YES:-0}" == "1" ]]; then
  need_confirm=0
fi

if [[ "$need_confirm" == 1 ]]; then
  echo "============================================================"
  echo " WebStrike 彻底卸载"
  echo "------------------------------------------------------------"
  echo " 将删除："
  echo "   · 容器 webstrike_db / webstrike_server / webstrike_nginx"
  echo "   · 数据卷 webstrike_mongo_data、webstrike_console_tls（Mongo 与控制台自签证书）"
  echo "   · 网络 webstrike_network"
  echo "   · 镜像 webstrike_db / webstrike_server / webstrike_nginx :latest"
  echo " 不会：卸载 Docker 引擎、不影响其他容器/镜像。"
  echo "============================================================"
  echo -n "确认继续请输入 yes（其余取消）: "
  read -r line
  if [[ "$(echo "$line" | tr '[:upper:]' '[:lower:]')" != "yes" ]]; then
    echo "已取消。"
    exit 1
  fi
fi

if ! docker info >/dev/null 2>&1; then
  echo "错误：无法连接 Docker（请确认 Docker 已安装并运行）。"
  exit 1
fi

if [[ ! -f "$F" ]]; then
  echo "警告：未找到 $F，跳过 compose down，仅尝试清理卷/网络/镜像。"
else
  echo ">>> docker compose down（含数据卷）…"
  docker compose -p "$P" -f "$F" down --remove-orphans -v || true
fi

echo ">>> 清理可能残留的命名卷与网络…"
docker volume rm webstrike_mongo_data 2>/dev/null || true
docker network rm webstrike_network 2>/dev/null || true

echo ">>> 删除本项目镜像…"
docker rmi -f webstrike_server:latest webstrike_nginx:latest webstrike_db:latest 2>/dev/null || true

echo ">>> WebStrike 已卸载完成（Docker 本身未改动）。"
echo "    仓库目录仍在；若需连同代码目录删除请自行 rm -rf。"
