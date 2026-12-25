#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Vergleicht reservierte Bereiche und Adressen der eigenen DTB mit der DTB des laufenden Tablets."""
import re, subprocess, sys

def lade(p):
    t = subprocess.run(['dtc', '-q', '-I', 'dtb', '-O', 'dts', p], capture_output=True, text=True, check=True).stdout
    pfad, props = [], {}
    for z in t.splitlines():
        s = z.strip()
        m = re.match(r'(?:[\w]+:\s*)*([^\s{]+)\s*\{$', s)
        if m: pfad.append(m[1]); props.setdefault('/'.join(pfad), {}); continue
        if s == '};': pfad.pop(); continue
        m = re.match(r'([^=\s]+)\s*(?:=\s*(.*))?;$', s)
        if m and pfad: props['/'.join(pfad)][m[1]] = m[2] if m[2] is not None else True
    return props

def zellen(v): return [int(x, 0) for x in re.findall(r'0x[0-9a-f]+|\b\d+\b', v)]
def reg(v):
    c = zellen(v); return [((c[i] << 32) | c[i+1], (c[i+2] << 32) | c[i+3]) for i in range(0, len(c), 4)]

tab, neu = lade(sys.argv[1]), lade(sys.argv[2])
R = lambda d: {reg(p['reg'])[0]: (k.split('/')[-1], 'no-map' in p) for k, p in d.items()
               if k.startswith('//reserved-memory/') and 'reg' in p}
a, b = R(tab), R(neu)
fehler = 0
print(f'reservierte Bereiche: Tablet {len(a)}, eigene DTB {len(b)}')
for r in sorted(set(a) | set(b)):
    if r not in a or r not in b: print('  FEHLT/ZUVIEL', [hex(x) for x in r], a.get(r), b.get(r)); fehler += 1
    elif a[r][1] and not b[r][1]: print('  no-map fehlt', b[r]); fehler += 1
def finde(d, adr):
    return [(k, p) for k, p in d.items() if 'reg' in p and k.startswith(('//soc', '//interrupt')) and
            len(zellen(p['reg'])) % 4 == 0 and reg(p['reg'])[0][0] == adr]
for adr in (0xc000000, 0x10000000, 0x10001000, 0x1000c000, 0x10007000, 0x11200000):
    x, y = finde(tab, adr), finde(neu, adr)
    gleich = any(reg(p["reg"])[0] == reg(y[0][1]["reg"])[0] for _, p in x) if y else False
    print(f'  {adr:#x}: {"ok" if gleich else "PRUEFEN"}', '' if gleich else ([(k, p['reg']) for k, p in x], [(k, p['reg']) for k, p in y]))
    fehler += not gleich
u, v = finde(tab, 0x11200000)[0][1], finde(neu, 0x11200000)[0][1]
iu, iv = zellen(u['interrupts'])[:3], zellen(v['interrupts'])[:3]
print('  USB-Interrupt:', iu, iv, 'ok' if iu == iv else 'PRUEFEN'); fehler += iu != iv
print('Ergebnis:', 'alles gleich' if not fehler else f'{fehler} Abweichungen'); sys.exit(bool(fehler))
