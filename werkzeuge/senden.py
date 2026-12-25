#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""senden.py DATEI ZIEL: Datei ueber die Konsole ins RAM des Mini-Linux uebertragen, mit Pruefsumme.
Anderer Anschluss als /dev/ttyACM0: PORT=... davorsetzen."""
import hashlib, os, select, sys, termios, time, tty
port = os.environ.get('PORT', '/dev/ttyACM0')
d = open(sys.argv[1], 'rb').read()
f = os.open(port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
tty.setraw(f, termios.TCSANOW)
def warte(marke, zeit):
    puf = b''; ende = time.time() + zeit
    while time.time() < ende:
        if select.select([f], [], [], 0.2)[0]:
            try: puf += os.read(f, 65536)
            except BlockingIOError: continue
        if marke in puf: return puf
    sys.exit(f'keine Antwort "{marke.decode()}": {puf[-300:]!r}')
os.write(f, b'\n'); time.sleep(.5); termios.tcflush(f, termios.TCIFLUSH)
os.write(f, f'empfange {len(d)} {hashlib.sha256(d).hexdigest()} {sys.argv[2]}\n'.encode())
warte(b'BEREIT', 10); time.sleep(.3)
t = time.time(); i = 0; zuletzt = t
while i < len(d):
    if select.select([], [f], [], 1)[1]:
        try: i += os.write(f, d[i:i + 16384]); zuletzt = time.time()
        except BlockingIOError: pass
    if time.time() - zuletzt > 20: sys.exit(f'Uebertragung haengt bei {i} von {len(d)} Bytes')
a = warte(b'EMPFANG', 120 + len(d) // 1000000); time.sleep(.5)
a += os.read(f, 4096) if select.select([f], [], [], 1)[0] else b''
gut = b'EMPFANG gut' in a
print('uebertragen' if gut else f'FEHLER {a[-200:]!r}', f'{len(d)/1e6:.1f} MB in {time.time()-t:.0f} s'); sys.exit(not gut)
