#!/usr/bin/env python3
# parse_dump_v2.py — exact class names, robust method regex, header report
import re, sys, json

EXACT = {
    "Player", "PlayerManager", "GameManager", "RoomManager", "MatchManager",
    "LocalPlayer", "FPPlayer", "FFPlayer", "Character", "Bone",
    "Camera", "Transform", "GameObject", "MonoBehaviour",
    "Weapon", "PlayerEntity", "PlayerInfo", "PlayerBehaviour",
    "InGamePlayer", "IngamePlayer", "BattlePlayer",
}

def parse(path):
    txt = open(path, encoding="utf-8", errors="ignore").read()

    images = re.findall(r'//\s*Image\s+\d+:\s*([^\s]+)', txt)
    assemblies = list(dict.fromkeys(images))

    classes = {}
    decl_re = re.compile(
        r'(?:public|internal|private)?\s*(?:sealed\s+|abstract\s+|static\s+)*'
        r'(?:class|struct)\s+([A-Za-z0-9_<>]+)',
    )

    for m in decl_re.finditer(txt):
        name = m.group(1)
        if name not in EXACT:
            continue
        start = txt.find("{", m.end())
        if start < 0:
            continue
        depth, i = 1, start + 1
        while i < len(txt) and depth:
            if txt[i] == '{': depth += 1
            elif txt[i] == '}': depth -= 1
            i += 1
        body = txt[start:i]

        fields = re.findall(
            r'\b(?:public|private|protected|internal)?\s*'
            r'(?:readonly\s+|static\s+|const\s+)?'
            r'([\w\.\<\>\[\]\?,]+)\s+(\w+);\s*//\s*0x([0-9A-Fa-f]+)',
            body,
        )

        methods = []
        meth_re = re.compile(
            r'//\s*RVA:\s*0x([0-9A-Fa-f]+)[^\n]*\n'
            r'([^\n]*?)\b([\w\.\<\>]+)\s+([\w]+)\s*\(([^\)]*)\)\s*\{',
            re.MULTILINE,
        )
        for rva, mods, ret, mname, args in meth_re.findall(body):
            methods.append({
                "rva": "0x" + rva,
                "ret": ret,
                "name": mname,
                "args": args.strip(),
                "modifiers": mods.strip(),
            })

        if name in classes:
            name = name + "#2"
        classes[name] = {
            "fields": [{"type": t, "name": n, "offset": "0x" + o} for t, n, o in fields],
            "methods": methods,
        }

    return {"assemblies": assemblies, "classes": classes}

if __name__ == "__main__":
    p = sys.argv[1] if len(sys.argv) > 1 else "dump.cs"
    res = parse(p)
    print(json.dumps(res, indent=2, ensure_ascii=False))
