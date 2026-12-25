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


# ---------- PATCH 1: ensure methodIndex has [Version(Min = 31)] ----------
mc = find_file('MetadataClass.cs')
if mc:
    s = mc.read_text(encoding='utf-8')
    # Check if the exact field already has [Version(Min = 31)] immediately above it
    pat_existing = re.compile(
        r'\[Version\(Min\s*=\s*31\)\]\s*\n\s*public\s+int\s+methodIndex;'
    )
    if pat_existing.search(s):
        print('PATCH 1 OK: methodIndex already has [Version(Min = 31)]')
    else:
        s2, n = re.subn(
            r'(\s*)(public\s+int\s+methodIndex;)',
            r'\1[Version(Min = 31)]\n\1\2',
            s,
            count=1
        )
        if n:
            mc.write_text(s2, encoding='utf-8')
            print('PATCH 1 OK: inserted [Version(Min = 31)] before methodIndex')
        else:
            print('PATCH 1 WARN: public int methodIndex; not found')
else:
    print('PATCH 1 WARN: MetadataClass.cs missing')

# ---------- PATCH 2: SizeOf handles multiple VersionAttribute ----------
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
        pat = re.compile(
            r'(public\s+string\s+GetMethodSpecName\s*\(\s*Il2CppMethodSpec\s+(\w+)[^)]*\)\s*\{)'
        )
        m = pat.search(s)
        if not m:
            print(f'PATCH 3 WARN: GetMethodSpecName declaration not matched in {ie}')
        else:
            var = m.group(2)
            brace = s.find('{', m.start())
            close = find_matching_brace(s, brace)
            if close == -1:
                print(f'PATCH 3 WARN: matching brace not found')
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
                print(f'PATCH 3 OK: wrapped GetMethodSpecName in try/catch + bounds guard ({ie})')
else:
    print('PATCH 3 WARN: Il2CppExecutor.cs not found')

# ---------- PATCH 4: wrap StructGenerator.AddRGCTX / FillRGCTXInfo defensively ----------
sg = find_file('StructGenerator.cs')
if sg:
    s = sg.read_text(encoding='utf-8')
    if '// ALPHA_XK_RGCTX_GUARD' not in s:
        # Wrap FillRGCTXInfo call site inside AddRGCTX loop with try/catch
        pat = re.compile(r'(FillRGCTXInfo\s*\([^;]+\);)')
        def repl(m):
            call = m.group(1)
            return (
                '// ALPHA_XK_RGCTX_GUARD\n'
                '                try { ' + call + ' } catch (Exception) { }'
            )
        s2, n = pat.subn(repl, s)
        if n:
            sg.write_text(s2, encoding='utf-8')
            print(f'PATCH 4 OK: guarded {n} FillRGCTXInfo call(s) in StructGenerator.cs')
        else:
            print('PATCH 4 WARN: FillRGCTXInfo call site not found')
    else:
        print('PATCH 4 OK: StructGenerator already guarded')
else:
    print('PATCH 4 WARN: StructGenerator.cs not found')

# ---------- PATCH 5: neutralize Console.ReadKey ----------
neutralized = 0
for p in Path('.').rglob('*.cs'):
    t = p.read_text(encoding='utf-8', errors='ignore')
    if 'Console.ReadKey();' in t:
        p.write_text(t.replace('Console.ReadKey();', '// Console.ReadKey();'), encoding='utf-8')
        neutralized += 1
print(f'Console.ReadKey neutralized in {neutralized} file(s)')
