#!/usr/bin/env bash
# Download + extract the sqlite-vec loadable extension for the current
# platform into backend/extensions/. Idempotent — re-run is a no-op if
# vec0 already exists.
#
# Pinned to v0.1.9 because that's the first release with native Android
# aarch64 binaries (which Termux's Python loads directly, since the
# bionic-libc Termux Python doesn't satisfy manylinux wheel tags).
#
# Why not pip install: pip skips sqlite-vec's manylinux_aarch64 wheel on
# Termux because the platform tag mismatches (`android_24_arm64_v8a` vs
# `manylinux_2_17_aarch64`). We grab the GitHub release tarball directly.
#
# See docs/plans/termux-stability.md for the architectural reasoning.

set -euo pipefail

VERSION="${SQLITE_VEC_VERSION:-0.1.9}"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
EXT_DIR="$ROOT_DIR/backend/extensions"
mkdir -p "$EXT_DIR"

# Detect platform → release asset name.
UNAME_S="$(uname -s)"
UNAME_M="$(uname -m)"
case "$UNAME_S/$UNAME_M" in
  Linux/aarch64)
    # Termux reports Linux/aarch64; the android-aarch64 tarball is the
    # right one because it's compiled against Android Bionic, not glibc.
    if [[ -d /data/data/com.termux ]]; then
      ASSET="sqlite-vec-${VERSION}-loadable-android-aarch64.tar.gz"
    else
      ASSET="sqlite-vec-${VERSION}-loadable-linux-aarch64.tar.gz"
    fi
    ;;
  Linux/x86_64)
    ASSET="sqlite-vec-${VERSION}-loadable-linux-x86_64.tar.gz"
    ;;
  Darwin/arm64)
    ASSET="sqlite-vec-${VERSION}-loadable-macos-aarch64.tar.gz"
    ;;
  *)
    echo "Unsupported platform: $UNAME_S/$UNAME_M" >&2
    echo "Asset list: https://github.com/asg017/sqlite-vec/releases/tag/v${VERSION}" >&2
    exit 1
    ;;
esac

if [[ -f "$EXT_DIR/vec0.so" ]] || [[ -f "$EXT_DIR/vec0.dylib" ]] || [[ -f "$EXT_DIR/vec0.dll" ]]; then
  echo "sqlite-vec extension already present in $EXT_DIR — skipping."
  exit 0
fi

URL="https://github.com/asg017/sqlite-vec/releases/download/v${VERSION}/${ASSET}"
echo "Downloading $URL ..."
curl -sSL -o "$EXT_DIR/$ASSET" "$URL"

echo "Extracting ..."
tar -xzf "$EXT_DIR/$ASSET" -C "$EXT_DIR"

# Quick sanity check — vec0.* must be present.
if ! ls "$EXT_DIR"/vec0.* >/dev/null 2>&1; then
  echo "ERROR: extraction did not produce a vec0.* file." >&2
  exit 2
fi

echo "Installed sqlite-vec ${VERSION} to $EXT_DIR"
echo "Smoke test:"
python3 -c "
import sqlite3, os
db = sqlite3.connect(':memory:')
db.enable_load_extension(True)
db.load_extension(os.path.join('$EXT_DIR', 'vec0'))
print('  vec_version:', db.execute('SELECT vec_version()').fetchone()[0])
"
