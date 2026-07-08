#!/usr/bin/env bash
#
# 一键交叉编译 export-extensions 到 dist/（darwin/windows/linux，amd64 + arm64）。
# 需在已安装 Go 的环境下执行；产物为零依赖单文件可执行程序。
#
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

DIST="$ROOT/dist"
mkdir -p "$DIST"

LDFLAGS='-s -w'
FLAGS=(-trimpath -ldflags="$LDFLAGS")

targets=(
  "darwin/amd64"
  "darwin/arm64"
  "windows/amd64"
  "windows/arm64"
  "linux/amd64"
  "linux/arm64"
)

echo "Building export-extensions -> $DIST"
for t in "${targets[@]}"; do
  GOOS="${t%%/*}"
  GOARCH="${t##*/}"
  ext=""
  if [[ "$GOOS" == "windows" ]]; then
    ext=".exe"
  fi
  out="$DIST/export-extensions_${GOOS}_${GOARCH}${ext}"
  echo "  GOOS=$GOOS GOARCH=$GOARCH -> $(basename "$out")"
  GOOS="$GOOS" GOARCH="$GOARCH" go build "${FLAGS[@]}" -o "$out" ./cmd/export-extensions
done

echo "Done:"
ls -la "$DIST"
