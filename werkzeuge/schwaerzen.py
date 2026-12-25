#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""schwaerzen.py EIN AUS [GEHEIM]: Log ohne WLAN-/Bluetooth-Adressen und Netznamen, bevor es ins Repo kommt.
GEHEIM: Datei ausserhalb des Repos, je Zeile ein Wort (eigene Adressen, Netzname, Kennwort), das nirgends
stehen darf. Steht nach dem Schwaerzen noch eines davon im Text, wird nichts geschrieben."""
import re, sys
t = open(sys.argv[1], errors='replace').read()
HEX = r'[0-9a-fA-FxX*]{2}'
t = re.sub(rf'(?<![\w:]){HEX}([:-]){HEX}(\1{HEX}){{4}}(?![\w:])', 'ADRESSE', t)
t = re.sub(r'(?i)(\b[be]?ssid(?:_len)?\b["\']?\s*[:=\[(]+\s*)[^\r\n]*', r'\1NETZ', t)
def formen(w):
    yield w.lower()
    h = re.sub(r'[:-]', '', w.lower())
    if re.fullmatch(r'[0-9a-f]{12}', h):
        p = [h[i:i + 2] for i in range(0, 12, 2)]
        for q in (p, p[::-1]):
            for z in ('', ':', '-', ' ', ', 0x', ',0x', ' 0x'): yield z.join(q)
    else: yield w.encode().hex()
rest = sorted({i for i, w in enumerate(open(sys.argv[3]).read().split('\n'), 1) if len(w) > 3
    for f in formen(w) if f in t.lower()}) if sys.argv[3:] else []
if rest: sys.exit(f'nicht geschrieben: Zeile {rest} aus {sys.argv[3]} steht noch im Log')
open(sys.argv[2], 'w').write(t); print(sys.argv[2], len(t.splitlines()), 'Zeilen')
