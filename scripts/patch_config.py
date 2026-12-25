#!/usr/bin/env python3
import json
import sys

path = sys.argv[1]

with open(path, "r", encoding="utf-8") as f:
    cfg = json.load(f)

settings = {
    "RequireAnyKey": False,
    "GenerateScriptJson": True,
    "GenerateDummyDll": True
}

for key, value in settings.items():
    if key in cfg:
        cfg[key] = value
        print("SET:", key, "=", value)
    else:
        print("WARN: config key missing:", key)

with open(path, "w", encoding="utf-8") as f:
    json.dump(cfg, f, indent=2)

print("Config update completed")
