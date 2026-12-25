#!/usr/bin/env python3
"""
parse_fluorite.py <extracted_root>

يبحث تلقائياً تحت المسار عن:
  - Fluorite (Mach-O framework)
  - fluoriteredirect.dylib
  - fluorite.zip / fluorite_extracted (ملفات config/lua/json/dat صغيرة)

المخرجات: JSON على stdout يشمل hex_hits، kw_hits، cheat_symbols، suspicious_strings،
وقائمة ملفات الإعدادات المستخرجة من fluorite.zip.
"""
import re
import sys
import json
import zipfile
from pathlib import Path

HEX_RX = re.compile(rb'0x[0-9a-fA-F]{5,10}')
KW_RX = re.compile(
    rb'(?i)(offset|hook|patch|entity|player|health|matrix|aim|esp|'
    rb'bone|camera|localplayer|viewmatrix|il2cpp|sub_|_ZN)'
)
SYM_KW = re.compile(
    r'(?i)(offset|hook|patch|entity|player|health|matrix|aim|esp|bone|camera|il2cpp)'
)
CONFIG_EXTS = ('.json', '.lua', '.dat', '.txt', '.cfg', '.ini', '.xml', '.enc', '.bin', '.plist')

def find_targets(root: Path):
    fluorite_bins = []
    fluorite_zip = None
    fluorite_extracted = None

    for p in root.rglob('*'):
        if not p.is_file():
            continue
        name = p.name
        if name == 'Fluorite' or name == 'fluoriteredirect.dylib' or (
            name.startswith('Fluorite') and not name.endswith(('.plist', '.dylib'))
        ):
            if p.stat().st_size > 1024:
                fluorite_bins.append(p)
        elif name.lower() == 'fluorite.zip':
            fluorite_zip = p

    for d in root.rglob('fluorite_extracted'):
        if d.is_dir():
            fluorite_extracted = d
            break

    return fluorite_bins, fluorite_zip, fluorite_extracted

def scan_binary(path: Path):
    data = path.read_bytes()
    hex_hits = list(dict.fromkeys(
        m.group(0).decode('latin1', 'ignore') for m in HEX_RX.finditer(data)
    ))[:300]
    kw_hits = list(dict.fromkeys(
        m.group(0).decode('latin1', 'ignore') for m in KW_RX.finditer(data)
    ))[:300]

    susp = []
    for s in re.findall(rb'[ -~]{8,128}', data):
        t = s.decode('latin1', 'ignore')
        if SYM_KW.search(t):
            susp.append(t)
        if len(susp) >= 300:
            break

    arch, segments, exported = None, {}, []
    try:
        import lief
        b = lief.parse(str(path))
        if b and hasattr(b, 'header'):
            arch = str(b.header.cpu_type)
            if hasattr(b, 'segments'):
                for seg in b.segments:
                    segments[seg.name] = {
                        "vmaddr": hex(seg.virtual_address),
                        "vmsize": hex(seg.virtual_size),
                    }
            if hasattr(b, 'exported_functions'):
                exported = [f.name for f in b.exported_functions]
    except Exception as e:
        arch = f"lief_error:{e.__class__.__name__}"

    cheat_symbols = [s for s in exported if SYM_KW.search(s)][:200]

    return {
        "path": str(path),
        "size": path.stat().st_size,
        "arch": arch,
        "segments": segments,
        "exported_count": len(exported),
        "cheat_symbols": cheat_symbols,
        "hex_hits": hex_hits,
        "kw_hits": kw_hits,
        "suspicious_strings": susp,
    }

def scan_small_file(path: Path):
    try:
        data = path.read_bytes()[:2 * 1024 * 1024]
    except Exception:
        return None
    hex_hits = list(dict.fromkeys(
        m.group(0).decode('latin1', 'ignore') for m in HEX_RX.finditer(data)
    ))[:100]
    kw_hits = list(dict.fromkeys(
        m.group(0).decode('latin1', 'ignore') for m in KW_RX.finditer(data)
    ))[:100]
    preview = data[:2048].decode('utf-8', errors='ignore')
    return {
        "name": str(path),
        "size": path.stat().st_size,
        "hex_hits": hex_hits,
        "kw_hits": kw_hits,
        "preview": preview,
    }

def scan_dir_configs(d: Path):
    out = []
    for p in sorted(d.rglob('*')):
        if not p.is_file():
            continue
        if p.stat().st_size > 2 * 1024 * 1024:
            continue
        if p.suffix.lower() in CONFIG_EXTS:
            rec = scan_small_file(p)
            if rec:
                out.append(rec)
        if len(out) >= 150:
            break
    return out

def scan_zip_configs(zpath: Path):
    entries = []
    try:
        with zipfile.ZipFile(zpath) as z:
            for info in z.infolist():
                if info.is_dir() or info.file_size > 2 * 1024 * 1024:
                    continue
                if Path(info.filename).suffix.lower() not in CONFIG_EXTS:
                    continue
                try:
                    data = z.read(info.filename)[:2 * 1024 * 1024]
                except Exception:
                    continue
                hex_hits = list(dict.fromkeys(
                    m.group(0).decode('latin1', 'ignore') for m in HEX_RX.finditer(data)
                ))[:100]
                kw_hits = list(dict.fromkeys(
                    m.group(0).decode('latin1', 'ignore') for m in KW_RX.finditer(data)
                ))[:100]
                entries.append({
                    "name": info.filename,
                    "size": info.file_size,
                    "hex_hits": hex_hits,
                    "kw_hits": kw_hits,
                    "preview": data[:2048].decode('utf-8', errors='ignore'),
                })
                if len(entries) >= 150:
                    break
    except Exception as e:
        entries.append({"error": str(e)})
    return entries

def main():
    if len(sys.argv) < 2:
        print("usage: parse_fluorite.py <extracted_root>", file=sys.stderr)
        sys.exit(2)

    root = Path(sys.argv[1]).resolve()
    if not root.exists():
        print(json.dumps({"error": f"root not found: {root}"}))
        return

    bins, zpath, zdir = find_targets(root)

    binaries_out = []
    for b in bins:
        try:
            binaries_out.append(scan_binary(b))
        except Exception as e:
            binaries_out.append({"path": str(b), "error": str(e)})

    configs_out = []
    if zdir is not None:
        configs_out = scan_dir_configs(zdir)
    elif zpath is not None:
        configs_out = scan_zip_configs(zpath)

    print(json.dumps({
        "root": str(root),
        "found_binaries": [str(b) for b in bins],
        "found_zip": str(zpath) if zpath else None,
        "found_extracted": str(zdir) if zdir else None,
        "binaries": binaries_out,
        "config_files": configs_out,
    }, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
