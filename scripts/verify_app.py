#!/usr/bin/env python3
import sys
from pathlib import Path

uf = Path(sys.argv[1]).resolve()
md = Path(sys.argv[2]).resolve()

def app_root(path):
    for parent in path.parents:
        if parent.suffix == ".app":
            return parent
    return None

uf_app = app_root(uf)
md_app = app_root(md)

print("UnityFramework:", uf)
print("Metadata:", md)
print("UnityFramework app:", uf_app)
print("Metadata app:", md_app)

if uf_app is None or md_app is None:
    print("::error::Could not identify .app root")
    raise SystemExit(1)

if uf_app != md_app:
    print(f"::error::Files belong to different app bundles: {uf_app} vs {md_app}")
    raise SystemExit(1)

print("Verified: both files belong to the same app bundle")
