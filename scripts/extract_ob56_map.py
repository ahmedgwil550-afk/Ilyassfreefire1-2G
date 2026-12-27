#!/usr/bin/env python3
"""extract_ob56_map.py <targets.json> [outdir]"""
import json
import re
import sys
from pathlib import Path

GROUPS = {
    "camera": ["CameraControllerManager", "FollowCamera", "FreeCamera", "DeathCamera", "Camera"],
    "aim_settings": ["GameModeSetting", "GameVarDef", "GameSettingData", "Player"],
    "spectate": ["RoomCreateReq", "RoomInfo", "RoomSpectateIngamePlayerReq", "UIModelSpectator"],
    "avatar_ui": ["AvatarEffect", "UIAnimedAvatar", "UIAvatarWindowController", "ShareCamera"],
}

def main():
    if len(sys.argv) < 2:
        sys.exit(2)
    src = Path(sys.argv[1])
    outdir = Path(sys.argv[2]) if len(sys.argv) > 2 else src.parent
    outdir.mkdir(parents=True, exist_ok=True)
    data = json.loads(src.read_text(encoding="utf-8", errors="ignore"))
    classes = data.get("classes", {})
    result = {g: {c: classes[c] for c in names if c in classes} for g, names in GROUPS.items()}
    (outdir / "ob56_cam_aim_spectate.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    hpp = ["#pragma once", "#include <cstdint>", "namespace OB56 { /* <conceptual_placeholder> */ }"]
    (outdir / "ob56_offsets.hpp").write_text("\n".join(hpp) + "\n", encoding="utf-8")

if __name__ == "__main__":
    main()