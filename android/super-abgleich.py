#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""super-abgleich.py ALT NEU ZIEL: geaenderte 1-MiB-Bloecke von NEU gegenueber ALT nach ZIEL.gz packen und das
passende Schreib- und Pruefskript nach ZIEL.sh legen. karte-schreiben.sh ruft es auf."""
import gzip, hashlib, os, sys
alt, neu, ziel = sys.argv[1:4]; B = 1 << 20; n = os.path.getsize(neu)
assert n % B == 0 and os.path.getsize(alt) == n
laeufe = []; h = hashlib.sha256()
with open(alt, 'rb') as a, open(neu, 'rb') as b, gzip.open(ziel + '.gz', 'wb', compresslevel=1) as z:
    for i in range(n // B):
        x, y = a.read(B), b.read(B)
        if x == y: continue
        z.write(y); h.update(y)
        if laeufe and sum(laeufe[-1]) == i: laeufe[-1][1] += 1
        else: laeufe.append([i, 1])
with open(ziel + '.sh', 'w') as s:
    print('schreibe() {', *(f'dd of=$P bs=1M seek={i} count={c} iflag=fullblock conv=notrunc 2>/dev/null || return 1' for i, c in laeufe), 'sync; }', sep='\n', file=s)
    print('lies() {', *(f'dd if=$P bs=1M skip={i} count={c} 2>/dev/null' for i, c in laeufe), ':; }', sep='\n', file=s)
print(f'{sum(c for _, c in laeufe)} MiB in {len(laeufe)} Stuecken, sha256 {h.hexdigest()}')
