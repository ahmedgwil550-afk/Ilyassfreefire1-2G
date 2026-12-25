#!/usr/bin/env python3
from pathlib import Path
import re


def find_file(name):
    matches = list(Path('.').rglob(name))
    return matches[0] if matches else None


def find_matching_brace(s, open_idx):
    depth = 0
    i = open_idx
    in_str = False
    in_char = False
    in_line_comment = False
    in_block_comment = False
    while i < len(s):
        c = s[i]
        nxt = s[i + 1] if i + 1 < len(s) else ''
        if in_line_comment:
            if c == '\n':
                in_line_comment = False
            i += 1
            continue
        if in_block_comment:
            if c == '*' and nxt == '/':
                in_block_comment = False
                i += 2
                continue
            i += 1
            continue
        if in_str:
            if c == '\\':
                i += 2
                continue
            if c == '"':
                in_str = False
            i += 1
            continue
        if in_char:
            if c == '\\':
                i += 2
                continue
            if c == "'":
                in_char = False
            i += 1
            continue
        if c == '/' and nxt == '/':
            in_line_comment = True
            i += 2
            continue
        if c == '/' and nxt == '*':
            in_block_comment = True
            i += 2
            continue
        if c == '"':
            in_str = True
            i += 1
            continue
        if c == "'":
            in_char = True
            i += 1
            continue
        if c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


# ---------- PATCH 1: check only (do NOT corrupt v31 methodIndex) ----------
mc = find_file('MetadataClass.cs')
if mc:
    print('PATCH 1 SKIP: keeping Perfare MetadataClass.cs v31 layout untouched')
else:
    print('PATCH 1 WARN: MetadataClass.cs missing')

# ---------- PATCH 2: SizeOf multi VersionAttribute ----------
md = find_file('Metadata.cs')
if md:
    s = md.read_text(encoding='utf-8')
    if 'private VersionAttribute GetVersionAttribute(' not in s:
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
        print('PATCH 2 OK: already patched')
else:
    print('PATCH 2 WARN: Metadata.cs missing')

# ---------- PATCH 3: GetMethodSpecName try/catch + bounds guard ----------
ie = find_file('Il2CppExecutor.cs')
if ie:
    s = ie.read_text(encoding='utf-8')
    if '<MethodSpecInvalid>' in s:
        print('PATCH 3 OK: already patched')
    else:
        key = 'string GetMethodSpecName(Il2CppMethodSpec'
        idx = s.find(key)
        if idx == -1:
            print(f'PATCH 3 WARN: declaration not found in {ie}')
        else:
            paren = s.find('(', idx)
            depth_p = 0
            i = paren
            while i < len(s):
                if s[i] == '(':
                    depth_p += 1
                elif s[i] == ')':
                    depth_p -= 1
                    if depth_p == 0:
                        break
                i += 1
            params = s[paren + 1:i]
            pm = re.search(r'Il2CppMethodSpec\s+(\w+)', params)
            var = pm.group(1) if pm else 'methodSpec'

            brace = s.find('{', i)
            if brace == -1:
                print(f'PATCH 3 WARN: opening brace not found in {ie}')
            else:
                close = find_matching_brace(s, brace)
                if close == -1:
                    print(f'PATCH 3 WARN: matching brace not found in {ie}')
                else:
                    body = s[brace + 1:close]
                    guard = (
                        f'\n            if ({var}.methodDefinitionIndex < 0 || '
                        f'{var}.methodDefinitionIndex >= metadata.methodDefs.Length) '
                        f'return "<MethodSpecInvalid>";\n'
                    )
                    wrapped = (
                        '\n            try\n            {'
                        + guard + body +
                        '\n            }\n            catch (Exception)\n            {\n'
                        '                return "<MethodSpecInvalid>";\n'
                        '            }\n        '
                    )
                    s2 = s[:brace + 1] + wrapped + s[close:]
                    ie.write_text(s2, encoding='utf-8')
                    print(f'PATCH 3 OK: wrapped GetMethodSpecName at {ie}')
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
