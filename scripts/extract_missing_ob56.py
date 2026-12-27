#!/usr/bin/env python3
"""
extract_missing_ob56.py <dump.cs> [outdir]
"""
import re
import json
import sys
from pathlib import Path


def body_of(txt, start_idx):
    brace = txt.find("{", start_idx)
    if brace < 0:
        return ""
    depth, i = 1, brace + 1
    while i < len(txt) and depth:
        if txt[i] == "{":
            depth += 1
        elif txt[i] == "}":
            depth -= 1
        i += 1
    return txt[brace:i]


def parse_class(txt, name):
    pat = re.compile(
        r'^(?:\[[^\]]*\]\s*)*(?:public|internal|private)?\s*(?:sealed\s+|abstract\s+|static\s+|unsafe\s+|partial\s+)*'
        r'(?:class|struct)\s+' + re.escape(name) + r'\b',
        re.MULTILINE
    )
    m = pat.search(txt)
    if not m:
        return None
    body = body_of(txt, m.end())
    fields = re.findall(r'([\w\.<>\[\],]+)\s+(\w+);\s*//\s*0x([0-9A-Fa-f]+)', body)
    methods = re.findall(r'//\s*RVA:\s*0x([0-9A-Fa-f]+)[^\n]*\n[^\n]*\b(\w+)\s*\(([^)]*)\)', body)
    return {
        "fields": [{"type": t, "name": n, "offset": "0x" + o} for t, n, o in fields],
        "methods": [{"rva": "0x" + r, "name": mn, "args": a.strip()} for r, mn, a in methods],
    }


def main():
    src = Path(sys.argv[1])
    outdir = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(".")
    outdir.mkdir(parents=True, exist_ok=True)
    lines = src.read_text(encoding="utf-8", errors="ignore").splitlines()
    txt = "\n".join(lines)

    result = {}

    # 1) UpdateLocation around line 1027685
    if len(lines) >= 1027685:
        ctx = lines[1027660:1027700]
        result["UpdateLocation_context"] = ctx
        # extract nearest RVA above method
        for idx in range(1027684, max(1027600, 1027684 - 30), -1):
            m = re.search(r'RVA:\s*0x([0-9A-Fa-f]+)', lines[idx])
            if m:
                result["UpdateLocation_rva"] = "0x" + m.group(1)
                break

    # 2) GameVarDef
    result["GameVarDef"] = parse_class(txt, "GameVarDef")

    # 3) Player & Transform
    for cname in ("Player", "Transform", "FollowCamera", "CameraControllerBase", "FreeCamera"):
        result[cname] = parse_class(txt, cname)

    out_json = outdir / "ob56_missing_confirmed.json"
    out_json.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[+] wrote {out_json}")
    print(f"[+] UpdateLocation RVA: {result.get('UpdateLocation_rva')}")
    for cname in ("GameVarDef", "Player", "Transform", "FollowCamera", "CameraControllerBase", "FreeCamera"):
        c = result.get(cname)
        if c:
            print(f"[*] {cname}: {len(c['fields'])} fields, {len(c['methods'])} methods")
        else:
            print(f"[!] {cname}: not found")


if __name__ == "__main__":
    main()