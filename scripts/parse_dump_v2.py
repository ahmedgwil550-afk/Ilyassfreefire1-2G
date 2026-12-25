#!/usr/bin/env python3
from pathlib import Path
import re

def find_file(name):
    matches = list(Path('.').rglob(name))
    return matches[0] if matches else None

# ---------- PATCH 1: methodIndex re-added in v31 ----------
mc = find_file('MetadataClass.cs')
if mc:
    s = mc.read_text(encoding='utf-8')
    if '[Version(Min = 31)]' not in s and 'methodIndex;' in s:
        s2, n = re.subn(
            r'(\s*)public\s+int\s+methodIndex;',
            r'\1[Version(Min = 31)]\n\1public int methodIndex;',
            s, count=1
        )
        if n:
            mc.write_text(s2, encoding='utf-8')
            print('PATCH 1 OK: MetadataClass.cs methodIndex [Version(Min=31)]')
        else:
            print('PATCH 1 WARN: methodIndex declaration not found')
    else:
        print('PATCH 1 OK: already patched or present')
else:
    print('PATCH 1 WARN: MetadataClass.cs missing')

# ---------- PATCH 2: SizeOf multi VersionAttribute ----------
md = find_file('Metadata.cs')
if md:
    s = md.read_text(encoding='utf-8')
    pat = re.compile(
        r'Attribute\.GetCustomAttribute\s*\(\s*(\w+)\s*,\s*typeof\s*\(\s*VersionAttribute\s*\)\s*\)'
    )
    s2, n = pat.subn(r'GetVersionAttribute(\1)', s)

    pat2 = re.compile(r'(\w+)\.GetCustomAttribute\s*<\s*VersionAttribute\s*>\s*\(\s*\)')
    s2, n2 = pat2.subn(r'GetVersionAttribute(\1)', s2)

    helper = '''        private VersionAttribute GetVersionAttribute(FieldInfo field)
        {
            var attrs = (VersionAttribute[])Attribute.GetCustomAttributes(field, typeof(VersionAttribute));
            if (attrs.Length == 0)
                return null;
            foreach (var a in attrs)
            {
                if (Version >= a.Min && Version <= a.Max)
                    return a;
            }
            return new VersionAttribute { Min = 999.0, Max = -999.0 };
        }

'''

    if 'private VersionAttribute GetVersionAttribute(' not in s2:
        idx = s2.find('public int SizeOf(')
        if idx != -1:
            s2 = s2[:idx] + helper + s2[idx:]
        else:
            idx = s2.rfind('}')
            if idx != -1:
                s2 = s2[:idx] + '\n' + helper + s2[idx:]

    md.write_text(s2, encoding='utf-8')
    print(f'PATCH 2 OK: Metadata.cs patched ({n + n2} call sites replaced)')
else:
    print('PATCH 2 WARN: Metadata.cs missing')

# ---------- PATCH 3: GetMethodSpecName bounds guard ----------
ie = find_file('Il2CppExecutor.cs')
if ie:
    s = ie.read_text(encoding='utf-8')
    m = re.search(r'(public\s+string\s+GetMethodSpecName\s*\(([^)]*)\)\s*\{)', s)
    if m:
        params = m.group(2)
        pm = re.search(r'Il2CppMethodSpec\s+(\w+)', params)
        var = pm.group(1) if pm else 'methodSpec'
        guard = (
            f'\n            if ({var}.methodDefinitionIndex < 0 || '
            f'{var}.methodDefinitionIndex >= metadata.methodDefs.Length) '
            f'return "<MethodSpecInvalid>";\n'
        )
        if '<MethodSpecInvalid>' not in s:
            s2 = s[:m.end()] + guard + s[m.end():]
            ie.write_text(s2, encoding='utf-8')
            print(f'PATCH 3 OK: bounds guard injected into {ie}')
        else:
            print('PATCH 3 OK: already patched')
    else:
        print(f'PATCH 3 WARN: GetMethodSpecName signature not found in {ie}')
else:
    print('PATCH 3 WARN: Il2CppExecutor.cs not found')

# ---------- PATCH 4: neutralize Console.ReadKey ----------
neutralized = 0
for p in Path('.').rglob('*.cs'):
    t = p.read_text(encoding='utf-8', errors='ignore')
    if 'Console.ReadKey();' in t:
        p.write_text(t.replace('Console.ReadKey();', '// Console.ReadKey();'), encoding='utf-8')
        neutralized += 1
print(f'Console.ReadKey neutralized in {neutralized} file(s)')
