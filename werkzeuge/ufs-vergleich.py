#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""ufs-vergleich.py LOG REFERENZ [BOOT_B-IMAGE]
Vergleicht, was `speicher` am Tablet liest, mit den unter Android gelesenen Werten.
REFERENZ: Zeilen 'sdc_sektoren512 N', 'teil NAME START GROESSE', 'gpt_vorn SHA',
'gpt_hinten SHA', 'sha NAME SHA'. BOOT_B-IMAGE: das gerade auf boot_b geflashte Image."""
import hashlib, re, sys

def lies(zeilen, praefix=''):
    w = {}
    for z in zeilen:
        m = re.search(praefix + r'(sdc_sektoren512|teil|gpt_vorn|gpt_hinten|sha|pruef) (.*)$', z.strip())
        if not m:
            continue
        art, rest = m.group(1), m.group(2).split()
        if art == 'teil':
            w['teil ' + rest[0]] = ' '.join(rest[1:])
        elif art in ('sha', 'pruef'):
            w['sha ' + rest[0]] = rest[1] if len(rest) > 1 else '-'
        else:
            w[art] = rest[0]
    return w

log = open(sys.argv[1], errors='replace').read().splitlines()
ist = lies([z for z in log if 'speicher: ' in z], r'speicher: ')
for k in ('gpt_vorn', 'gpt_hinten'):
    if 'sha ' + k in ist:
        ist[k] = ist.pop('sha ' + k)
soll = lies(open(sys.argv[2]).read().splitlines())
if len(sys.argv) > 3:
    soll['sha boot_b'] = hashlib.sha256(open(sys.argv[3], 'rb').read()).hexdigest()
schlecht = 0
for k in sorted(soll):
    a, b = soll[k], ist.get(k, 'fehlt')
    if a != b:
        schlecht += 1
        print(f'ABWEICHUNG {k}: Android {a[:16]}, Tablet {b[:16]}')
teile = sum(1 for k in soll if k.startswith('teil '))
fremd = [k for k in ist if k not in soll]
print(f'{len(soll) - schlecht} von {len(soll)} gleich ({teile} Partitionen)', '' if not fremd else f', nur am Tablet: {fremd}')
sys.exit(1 if schlecht or fremd else 0)
