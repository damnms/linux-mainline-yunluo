#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""avc.py DATEI: avc-Meldungen aus dmesg und logcat des Tablets holen und ohne Doppelte in DATEI ergaenzen.
Eine Zeile je Domaene, Ziel und Klasse: alle Rechte, dahinter Beispiele (Prozess, Pfad, Dienst oder Eigenschaft).
Nach jedem Test aufrufen, die Puffer laufen sonst ueber."""
import os, re, subprocess, sys
ziel = sys.argv[1]; m = {}
def dazu(k, rechte, bsp): r, b = m.setdefault(k, (set(), set())); r.update(rechte); b.update(x for x in bsp if x)
if os.path.exists(ziel):
    for z in open(ziel):
        t = re.match(r'(\S+) (\S+):(\S+) \{ (.*?) \}(?:  # (.*))?$', z.rstrip('\n'))
        if t: dazu(t.group(1, 2, 3), t[4].split(), (t[5] or '').split(' | '))
vorher = len(m)
subprocess.run(['adb', 'root'], capture_output=True); subprocess.run(['adb', 'wait-for-device'])
roh = subprocess.run(['adb', 'shell', 'dmesg; logcat -d -b all'], capture_output=True).stdout.decode(errors='replace')
if len(roh) < 100000: sys.exit('Log zu kurz, laeuft adb als root?')
for z in roh.split('\n'):
    t = re.search(r'avc: +denied +\{ (.*?) \} for(.*?)scontext=u:r:(\w+):\S* tcontext=u:(?:object_)?r:(\w+):\S* tclass=(\w+)', z)
    if not t: continue
    f = dict(re.findall(r'(\w+)=("[^"]*"|\S+)', t[2])); w = (f.get('path') or f.get('name') or f.get('property') or '').strip('"')
    w = re.sub(r'\b\d{3,}\b', 'N', re.sub(r'/proc/\d+', '/proc/N', w)) if not w.startswith('/sys') else w
    dazu(t.group(3, 4, 5), t[1].split(), [' '.join(x for x in (f.get('comm', '').strip('"'), w, 'ioctl ' + f['ioctlcmd'] if 'ioctlcmd' in f else '') if x)])
with open(ziel, 'w') as d:
    d.write('# DOMAENE ZIEL:KLASSE { RECHTE }  # Beispiele (hoechstens 12). Erzeugt von android/tablet/avc.py\n')
    for k in sorted(m): d.write(f"{k[0]} {k[1]}:{k[2]} {{ {' '.join(sorted(m[k][0]))} }}  # {' | '.join(sorted(m[k][1])[:12])}\n")
print(f'{ziel}: {len(m)} Eintraege, {len(m) - vorher} neu')
