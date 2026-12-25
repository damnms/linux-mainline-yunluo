#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""log-holen.py ZIEL [kernellog|logcat|daten] [ZURUECK]: Log von der microSD holen, auf dem Tablet laeuft das Mini-Linux, Karte an.
kernellog kommt mit Sekunden vor jeder Meldung, ZURUECK 1 ist der Start davor (bis 6).
daten: Kernel-Log von /data (/data/vendor/kernellog/log), dort liegt es, wenn beim Start keine Karte steckte. Dazu laeuft die
Entwicklungsversion mit adb root, sie liest dasselbe /data wie die Alltagsversion. ZURUECK bis 3, der laufende Start zaehlt mit. Vor dem Committen: werkzeuge/schwaerzen.py."""
import base64, gzip, os, re, subprocess, sys
ziel = sys.argv[1]; was = sys.argv[2] if len(sys.argv) > 2 else 'kernellog'
w = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../werkzeuge/stroemen.py')
zurueck = int(sys.argv[3]) if len(sys.argv) > 3 else 0
if was == 'daten':
    d = subprocess.run(['adb', 'exec-out', 'cat', '/data/vendor/kernellog/log'], capture_output=True, check=True).stdout; M = 1 << 21
    if len(d) <= 4 * M: sys.exit('Kein Log: laeuft die Entwicklungsversion mit adb root? Mit Karte liegt es dort (kernellog)')
    n = (int(d[4 * M:4 * M + 16].split(b'\n')[0]) - zurueck) % 4; d = d[n * M:(n + 1) * M]
stueck = f'dd if=$P bs=1M count=8 skip=$(( (($(dd if=$P bs=1M skip=56 count=1 2>/dev/null | head -n1) - {zurueck}) % 7) * 8 )) 2>/dev/null' if was == 'kernellog' else 'head -c 33554432 $P'
b = f'U=$(grep -lx PARTNAME={was} /sys/block/mmcblk*/mmcblk*p*/uevent); U=${{U%/uevent}}; P=/dev/${{U##*/}}; {stueck} | gzip -1 | base64'
if was != 'daten':
    a = subprocess.run([sys.executable, w, '-', b], capture_output=True, text=True, check=True).stdout
    d = gzip.decompress(base64.b64decode(''.join(z for z in a.split('\n') if re.fullmatch(r'[A-Za-z0-9+/=]+', z))))
d = d.split(b'\0', 1)[0].decode(errors='replace')
if was != 'logcat':
    d = ''.join(f'{int(m[1]) / 1e6:9.3f} {m[2]}\n' for m in re.finditer(r'^\d+,\d+,(\d+),[^;\n]*;(.*)$', d, re.M))
open(ziel, 'w').write(d); print(f'{ziel}: {d.count(chr(10))} Zeilen')
