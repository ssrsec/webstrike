#!/usr/bin/env bash
# 在仓库根目录执行: python3 -m operator_mitm_proxy
# 用法与本脚本相同，例如: ./scripts/run-operator-mitm-proxy.sh --ws "wss://..."
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
exec python3 -m operator_mitm_proxy "$@"
