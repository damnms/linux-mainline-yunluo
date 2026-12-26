#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""super-slot-b.py KOPF [NEU NAME=BYTES ...]: Aufteilung des internen super lesen, die Tabelle fuer Slot B neu schreiben.
KOPF sind die ersten 1 MiB von super. Ohne NEU nur anzeigen. NEU bekommt dieselben 1 MiB, geaendert ist darin nur die
Tabelle von Slot B samt Kopie: die Partitionen NAME_b liegen am Ende von super, hinter allem, was Slot A belegt.
Die Ausgabe "NAME SEKTOR ANZAHL" (je 512 Bytes) sagt, wohin die Images geschrieben werden."""
import hashlib, struct, sys
G = '<II32sIII'; H = '<IHHI32sI32s' + 'III' * 4 + 'I124s'; P = '<36sIIII'; E = '<QIQI'; GR = '<36sIQ'; B = '<QIIQ36sI'
sha = lambda b: hashlib.sha256(b).digest(); text = lambda b: b.rstrip(b'\0').decode()
roh = bytearray(open(sys.argv[1], 'rb').read())
magie, gross, summe, maxg, slots, block = struct.unpack_from(G, roh, 4096)
geo = bytearray(roh[4096:4096 + gross]); geo[8:40] = bytes(32)
if magie != 0x616c4467 or sha(geo) != summe: sys.exit('keine gueltige super-Geometrie')
lage = lambda s, kopie: 4096 * 3 + maxg * (s + slots * kopie)
def lies(o):
    h = struct.unpack_from(H, roh, o); kopf = bytearray(roh[o:o + h[3]])
    if h[0] != 0x414C5030 or h[3] != struct.calcsize(H): return None
    kopf[12:44] = bytes(32); tab = roh[o + h[3]:o + h[3] + h[5]]
    if sha(kopf) != h[4] or sha(tab) != h[6]: return None
    f = lambda i, fmt: [struct.unpack_from(fmt, tab, h[7 + 3 * i] + k * h[9 + 3 * i]) for k in range(h[8 + 3 * i])]
    return h, f(0, P), f(1, E), f(2, GR), f(3, B)
# "-cow" bleibt nach einem fertigen Update stehen und ist frei, solange /metadata/ota/snapshots leer ist (vorher pruefen!)
# Partitionen von Slot B werden ersetzt. Schrieb ein Update den Slot A, stehen sie auch in dessen Tabelle
def ende(m): return max([e[2] + e[0] for p in m[1] if not text(p[0]).endswith(('-cow', '_b')) for e in m[2][p[2]:p[2] + p[3]] if e[1] == 0] or [0])
for s in range(slots):
    m = lies(lage(s, 0)); k = lies(lage(s, 1))
    print(f'# Slot {s}:', 'ungueltig' if not m else f'belegt bis Sektor {ende(m)} (ohne Slot B)', '' if m == k else '(Kopie weicht ab)')
    for p in m[1] if m else []:
        print('#  ', text(p[0]), sum(e[0] for e in m[2][p[2]:p[2] + p[3]]), 'Sektoren')
if len(sys.argv) < 3: sys.exit()
a = lies(lage(0, 0)) or sys.exit('Tabelle von Slot A ist ungueltig')
dev = a[4][0]; ausr = 2048; oben = dev[3] // 512
neu = [(n, -(-int(g) // 4096) * 8) for n, g in (x.split('=') for x in sys.argv[3:])]
pos = (oben - sum(-(-g // ausr) * ausr for _, g in neu)) // ausr * ausr
if pos < ende(a): sys.exit(f'kein Platz: Slot A belegt bis {ende(a)}, gebraucht ab {pos}')
part = ext = b''
for i, (n, g) in enumerate(neu):
    part += struct.pack(P, f'{n}_b'.encode(), 1, i, 1, 1); ext += struct.pack(E, g, 0, pos, 0)
    print(f'{n} {pos} {g}'); pos += -(-g // ausr) * ausr
gruppe = struct.pack(GR, b'default', 0, 0) + struct.pack(GR, b'yunluo_mainline_b', 0, 0)
geraet = struct.pack(B, *dev); tab = part + ext + gruppe + geraet
o = [0, len(neu), 52, len(part), len(neu), 24, len(part + ext), 2, 48, len(part + ext + gruppe), 1, 64]
kopf = lambda s: struct.pack(H, 0x414C5030, 10, 2, struct.calcsize(H), s, len(tab), sha(tab), *o, 0, bytes(124))
m = kopf(sha(kopf(bytes(32)))) + tab
for k in (0, 1): roh[lage(1, k):lage(1, k) + maxg] = m.ljust(maxg, b'\0')
open(sys.argv[2], 'wb').write(roh)
