#!/usr/bin/env bash
set -uo pipefail

ROOT="$1"

UF=""
UF=$(find "$ROOT" -type f -name "UnityFramework" ! -path "*/_CodeSignature/*" 2>/dev/null | head -1)

if [ -z "$UF" ]; then
  UF=$(find "$ROOT" -type f -name "*.dylib" -size +30M 2>/dev/null | head -1)
fi

if [ -z "$UF" ]; then
  UF=$(find "$ROOT/Payload" -maxdepth 4 -type f -perm -111 ! -path "*/Frameworks/*" 2>/dev/null | head -1)
fi

MD=""
MD=$(find "$ROOT" -type f -name "global-metadata.dat" 2>/dev/null | head -1)

echo "UNITY_FRAMEWORK=$UF"
echo "METADATA=$MD"

[ -n "$UF" ] || { echo "# ERROR: UnityFramework/large dylib not found" >&2; exit 1; }
echo "# UF_SIZE=$(du -h "$UF" | cut -f1)"
if [ -n "$MD" ]; then
  echo "# MD_SIZE=$(du -h "$MD" | cut -f1)"
else
  echo "# MD_SIZE=none"
fi
