#!/bin/bash
#
# 内部使用：编译「无 CRX 尾缀」的 payload 模板，再编译内嵌模板的 packager。
# 产物是 packager 这一个可执行文件；使用者用 -c/-p 生成最终 sideload 二进制（见 packager -h）。
#
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
TMPL="$ROOT/cmd/packager/templates"
DIST="$ROOT/dist"
mkdir -p "$TMPL" "$DIST"

LDFLAGS='-s -w'
BUILD_FLAGS=(-trimpath -ldflags="$LDFLAGS")

echo "[1/2] Building payload templates (no CRX trailer)..."
GOOS=windows GOARCH=amd64 go build "${BUILD_FLAGS[@]}" -o "$TMPL/sideload_windows_amd64.exe" "$ROOT/cmd/payload"
GOOS=windows GOARCH=arm64 go build "${BUILD_FLAGS[@]}" -o "$TMPL/sideload_windows_arm64.exe" "$ROOT/cmd/payload"
GOOS=darwin GOARCH=amd64 go build "${BUILD_FLAGS[@]}" -o "$TMPL/sideload_darwin_amd64" "$ROOT/cmd/payload"
GOOS=darwin GOARCH=arm64 go build "${BUILD_FLAGS[@]}" -o "$TMPL/sideload_darwin_arm64" "$ROOT/cmd/payload"

echo "[2/2] Building packager (embeds templates)..."
HOST_OS="$(go env GOOS)"
HOST_ARCH="$(go env GOARCH)"
OUT="$DIST/packager"
if [[ "$HOST_OS" == "windows" ]]; then
  OUT="${OUT}.exe"
fi
go build "${BUILD_FLAGS[@]}" -o "$OUT" "$ROOT/cmd/packager"

echo "Done: $OUT"
ls -la "$OUT"

# 可选：在 Windows 上跑生成器的使用者需要 .exe 版 packager（内嵌模板相同）
WIN_PKG="$DIST/packager_windows_amd64.exe"
GOOS=windows GOARCH=amd64 go build "${BUILD_FLAGS[@]}" -o "$WIN_PKG" "$ROOT/cmd/packager"
echo "Also: $WIN_PKG"
ls -la "$WIN_PKG"
