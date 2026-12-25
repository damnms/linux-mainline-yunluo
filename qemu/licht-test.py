#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""licht-test.py: faehrt `licht` in QEMU mit simuliertem ktz8866 (bau/pruefung/i2c-ktz8866-test.c).
Der simulierte Chip startet mit den Android-Werten und Licht an (Helligkeit 1724) und protokolliert
jeden Schreibzugriff. Erfolg: Stufe 1 schreibt nichts, der Treiber schreibt nur 0x08, 0x04 und 0x05,
das Licht geht beim Laden nicht aus, 1901 wird abgelehnt, Bias und Vollstrom bleiben unberuehrt."""
import os, re, subprocess, sys, time
os.chdir(os.path.dirname(os.path.abspath(__file__)))
log_datei = '../logs/qemu-licht.log'
q = subprocess.Popen(['qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76', '-smp', '8', '-m', '4G',
    '-display', 'none', '-serial', 'pty', '-monitor', 'none', '-no-reboot', '-nic', 'none',
    '-kernel', '../bau/out-qemu/arch/arm64/boot/Image'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
BL = '/sys/class/backlight/ktz8866-backlight'
schritte = [
    ['60', 'export TESTLAUF=1', 'dmesg -n 1', 'licht 1', 'echo "SCHREIBZUGRIFFE_STUFE1 $(dmesg | grep -c ktz-test:)"'],
    ['60', 'licht'],
    ['30', 'licht setze 1900'],
    ['30', 'licht setze 1901', f'echo 1901 > {BL}/brightness; echo "DIREKT1901 rc=$? wert=$(cat {BL}/brightness)"'],
    ['30', 'licht aus', 'licht setze 1100', 'rmmod ktz8866', 'licht zeige'],
    ['30', 'dmesg | grep -E "ktz-test|ktz8866|licht:|i2c|regulator"'],
]
gut = True
try:
    env = dict(os.environ, PORT=re.search(r'/dev/pts/\d+', q.stdout.readline()).group()); time.sleep(12)
    log = ''
    for b in schritte:
        r = subprocess.run([sys.executable, '-I', '../werkzeuge/seriell.py', *b], env=env, capture_output=True, text=True)
        log += r.stdout; gut &= r.returncode == 0
finally:
    q.terminate(); q.wait()
open(log_datei, 'w').write(log)
schreib = re.findall(r'ktz-test: schreibt 0x([0-9a-f]{2}) = 0x([0-9a-f]{2})', log.split('dmesg | grep -E')[-1])
print('Schreibzugriffe:', ' '.join(f'{r}={w}' for r, w in schreib))
erste08 = next((w for r, w in schreib if r == '08'), None)
pruef = {
    'Stufe 1 schreibt nichts': 'SCHREIBZUGRIFFE_STUFE1 0' in log,
    'nur 0x08, 0x04, 0x05 geschrieben': bool(schreib) and {r for r, w in schreib} <= {'04', '05', '08'},
    'Licht bleibt beim Laden an (erstes 0x08 = 0x4f)': erste08 == '4f',
    'Startwert 1100 (0x04=0x04, 0x05=0x89)': ('04', '04') in schreib and ('05', '89') in schreib,
    '1900 gesetzt (0x05=0xed)': ('05', 'ed') in schreib,
    '1901 von licht abgelehnt': 'ABBRUCH: hoechstens 1900' in log,
    '1901 vom Treiber abgelehnt': re.search(r'DIREKT1901 rc=[1-9]\d* wert=1900', log) is not None,
    'aus loescht Bit 6 (0x08=0x0f)': ('08', '0f') in schreib,
    'Bias und Vollstrom unveraendert': re.search(r'0x0c=0x26 0x0d=0x20 0x0e=0x20.*0x15=0xac', log.split('licht zeige')[-1]) is not None,
    'Treiber geladen': 'licht: Treiber geladen: Helligkeit 1100 von 1900' in log,
}
for k, v in pruef.items(): print(('ok    ' if v else 'FEHLT ') + k)
gut &= all(pruef.values())
print('LICHTTEST', 'BESTANDEN' if gut else 'FEHLGESCHLAGEN'); sys.exit(not gut)
