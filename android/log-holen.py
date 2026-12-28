#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""log-holen.py ZIEL [ZURUECK]: Kernel-Log aus /data/vendor/kernellog/log holen, mit Sekunden vor jeder Meldung. Dazu laeuft Android mit
"Root-Debugging" aus den Entwickleroptionen und adb root. ZURUECK 1 ist der Start davor, bis 3, der laufende zaehlt mit.
Vor dem Committen: werkzeuge/schwaerzen.py."""
import re, subprocess, sys
ziel = sys.argv[1]; zurueck = int(sys.argv[2]) if len(sys.argv) > 2 else 0; M = 1 << 21
d = subprocess.run(['adb', 'exec-out', 'cat', '/data/vendor/kernellog/log'], capture_output=True, check=True).stdout
if len(d) <= 4 * M: sys.exit('Kein Log: ist "Root-Debugging" an und adb root gelaufen?')
n = (int(d[4 * M:4 * M + 16].split(b'\n')[0]) - zurueck) % 4; d = d[n * M:(n + 1) * M].split(b'\0', 1)[0].decode(errors='replace')
d = ''.join(f'{int(m[1]) / 1e6:9.3f} {m[2]}\n' for m in re.finditer(r'^\d+,\d+,(\d+),[^;\n]*;(.*)$', d, re.M))
open(ziel, 'w').write(d); print(f'{ziel}: {d.count(chr(10))} Zeilen')
