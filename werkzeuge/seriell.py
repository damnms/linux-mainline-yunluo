#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""seriell.py SEKUNDEN BEFEHL...: Befehle ueber die USB-Konsole senden, Ausgabe laufend nach stdout.
Anderer Anschluss als /dev/ttyACM0: PORT=... davorsetzen."""
import os, select, sys, termios, time, tty
f = os.open(os.environ.get('PORT', '/dev/ttyACM0'), os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
tty.setraw(f, termios.TCSANOW); termios.tcflush(f, termios.TCIOFLUSH)
puf = b''; laut = False
def lies(s, bis=None):
    global puf
    ende = time.time() + s
    while time.time() < ende:
        if select.select([f], [], [], 0.2)[0]:
            try: d = os.read(f, 65536)
            except BlockingIOError: continue
            except OSError: sys.exit('Verbindung weg')
            puf += d
            if laut: sys.stdout.buffer.write(d.replace(b'\r', b'')); sys.stdout.flush()
        if bis and puf.count(bis) >= 1: return
os.write(f, b'\n'); lies(1); puf = b''; laut = True
for b in sys.argv[2:]:
    os.write(f, b.encode() + b'\n'); lies(1)
os.write(f, b'echo ==ENDE"-"LOG==\n'); lies(float(sys.argv[1]), b'==ENDE-LOG==')
if b'==ENDE-LOG==' not in puf: sys.exit('ACHTUNG: keine Endmarke, das Geraet antwortet nicht mehr')
