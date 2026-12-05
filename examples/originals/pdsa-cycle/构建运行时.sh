#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd)"
profile="${1:-4k}"
case "$profile" in
    4k) patch_name=4k-4x3 ;;
    1440) patch_name=4x3 ;;
    *) printf '用法：bash 构建运行时.sh [4k|1440]\n' >&2; exit 2 ;;
esac
case "$(uname -s):$(uname -m)" in
    Darwin:arm64) ;;
    *) printf '此构建入口面向 Apple Silicon macOS。\n' >&2; exit 2 ;;
esac
command -v cargo >/dev/null
command -v patch >/dev/null
if [[ -z "${FFMPEG_DIR:-}" ]] && command -v brew >/dev/null; then
    FFMPEG_DIR="$(brew --prefix ffmpeg)"
    export FFMPEG_DIR
fi
stage="$(mktemp -d "${TMPDIR:-/tmp}/erduo-member-runtime.XXXXXX")"
trap 'rm -rf "$stage"' EXIT
cp -R "$root/引擎/." "$stage/"
patch -d "$stage/motion" -p1 < "$root/引擎/$patch_name.patch"
cargo build --locked --release --manifest-path "$stage/motion/Cargo.toml"
mkdir -p "$root/运行时"
install -m 755 "$stage/motion/target/release/evelyn-motion" "$root/运行时/evelyn-motion-$profile"
printf '%s\n' "$root/运行时/evelyn-motion-$profile"
