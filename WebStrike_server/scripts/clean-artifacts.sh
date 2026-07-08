#!/usr/bin/env bash
# 清理复制/开发产生的临时文件，减小 Docker 构建上下文、避免把垃圾带进镜像。
# 在仓库根 WebStrike 下执行；不会删除 node_modules、venv、.git、backend/dist 目录本身。
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

collect_skip_prune_find() {
  printf '%s\n' \
    -path './.git' -o \
    -path './node_modules' -o \
    -path './frontend/node_modules' -o \
    -path './backend/venv' -o \
    -path './agent/node_modules'
}

echo "=== 清理 Python/OS/测试缓存（保留 node_modules、venv、backend/dist）==="

# 目录：整棵删除
while IFS= read -r -d '' d; do
  rm -rf "$d"
done < <(
  find . \( $(collect_skip_prune_find) \) -prune -o \
    \( -type d \( \
      -name '__pycache__' -o \
      -name '.pytest_cache' -o \
      -name '.mypy_cache' -o \
      -name '.ruff_cache' -o \
      -name '.tox' -o \
      -name 'htmlcov' -o \
      -name '.hypothesis' -o \
      -name 'coverage' -o \
      -name '.nyc_output' -o \
      -name '.vite' \
    \) -print0 \) 2>/dev/null
)

# *.egg-info 目录
while IFS= read -r -d '' d; do
  rm -rf "$d"
done < <(
  find . \( $(collect_skip_prune_find) \) -prune -o \
    -type d -name '*.egg-info' -print0 2>/dev/null
)

# 单文件
while IFS= read -r -d '' f; do
  rm -f "$f"
done < <(
  find . \( $(collect_skip_prune_find) \) -prune -o \
    -type f \( \
      -name '*.py[cod]' -o \
      -name '.DS_Store' -o \
      -name '*.swp' -o \
      -name '*.swo' -o \
      -name '*~' -o \
      -name '*.tmp' -o \
      -name '*.bak' \
    \) -print0 2>/dev/null
)

[[ -f .coverage ]] && rm -f .coverage || true

echo "=== 清理完成 ==="
