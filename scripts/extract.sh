#!/usr/bin/env bash
set -euo pipefail

IPA="$1"
DEST="$2"

mkdir -p "$DEST"
echo "[extract] unzip: $IPA → $DEST"
unzip -q -o "$IPA" -d "$DEST" || { echo "unzip failed"; exit 1; }

echo "[extract] top-level:"
ls -la "$DEST" | head -30

echo "[extract] Payload:"
ls -la "$DEST/Payload" 2>/dev/null | head -10 || true

echo "[extract] nested zips > 50MB (freefireth.zip / fluorite.zip / ...):"
find "$DEST" -maxdepth 6 -type f -iname "*.zip" -size +50M -print0 | while IFS= read -r -d '' z; do
  sz=$(du -h "$z" | cut -f1)
  echo "  → $z ($sz)"
  sub="${z%.zip}_extracted"
  mkdir -p "$sub"
  if unzip -q -o "$z" -d "$sub" 2>/tmp/unz_err; then
    echo "    ✓ extracted"
  else
    echo "    ! failed: $(head -2 /tmp/unz_err)"
    rm -rf "$sub"
  fi
done

echo "[extract] deb packages:"
find "$DEST" -maxdepth 6 -type f -iname "*.deb" -print0 | while IFS= read -r -d '' d; do
  echo "  → $d"
  dpkg-deb -x "$d" "${d%.deb}_extracted" 2>/dev/null || echo "    ! skip"
done

echo "[extract] done. dirs (3 levels):"
find "$DEST" -maxdepth 3 -type d | head -60
