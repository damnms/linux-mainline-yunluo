#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""dsi-test.py: prueft in QEMU die C-PHY-Rechnung (KUnit, bau/pruefung/dsi-cphy-test.c), die Befehle
des Panel-Treibers gegen Xiaomis Tabellen (KUnit, bau/pruefung/panel-l83-test.c) und den
Ablauf von `bild` im Testlauf. Die QEMU-Maschine hat kein MediaTek-Display: die Module laden, binden
aber an nichts. Erfolg: alle KUnit-Faelle bestanden, `bild 3` laedt und entlaedt die Pruefmodule,
`bild 4` laedt sie wieder, kein Oops, kein BUG."""
import os, re, subprocess, sys, time
os.chdir(os.path.dirname(os.path.abspath(__file__)))
log_datei = '../logs/qemu-dsi.log'
q = subprocess.Popen(['qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76', '-smp', '8', '-m', '4G',
    '-display', 'none', '-serial', 'pty', '-monitor', 'none', '-no-reboot', '-nic', 'none',
    '-kernel', '../bau/out-qemu/arch/arm64/boot/Image'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
schritte = [
    ['60', 'export TESTLAUF=1', 'dmesg -n 1', 'insmod /lib/modules/kunit.ko', 'insmod /lib/modules/dsi-cphy-test.ko', 'insmod /lib/modules/panel-l83-test.ko',
     'dmesg | grep -E "^\\[[ 0-9.]+\\] +(KTAP|1\\.\\.|ok|not ok|    )"'],
    ['90', 'bild 3', 'echo "NACH_STUFE3 $(ls /sys/module | grep -c -e mediatek_drm -e panel_xiaomi -e phy_mtk_mipi)"'],
    ['90', 'bild 4', 'echo "NACH_STUFE4 $(ls /sys/module | grep -c -e mediatek_drm -e panel_xiaomi -e phy_mtk_mipi)"'],
    ['30', 'dmesg | grep -E "bild:|mediatek|panel|mipi|Oops|BUG|WARNING|Call trace"'],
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
# Nur Kernel-Zeilen mit Zeitstempel zaehlen: die Befehle selbst und die kmsg-Kopie von bild nicht.
kern = '\n'.join(z for z in log.splitlines() if re.match(r'\[ *\d+\.\d+\] ', z))
faelle = re.findall(r'(not ok|ok) \d+ (abzug_90hz|hs_trail_formel|abzug_60hz|breite_raender|ungueltig|panel_44)\b', kern)
panel = ['kaltstart_wie_xiaomi', 'kennung_einmal', 'fremdes_panel',
         'uebernahme_ohne_befehl', 'aus_wie_xiaomi', 'vom_bootloader', 'ganz_aus_und_an', 'touch_braucht_strom', 'bias_fehlt', 'strom_bleibt_an', 'zwei_raten',
         'panel_44b', 'panel_44c', 'raten_44']
pfaelle = re.findall(r'(not ok|ok) \d+ (' + '|'.join(panel) + r')\b', kern)
pruef = {
    'KUnit: 6 Faelle bestanden': sorted({f for e, f in faelle if e == 'ok'}) == sorted(
        ['abzug_90hz', 'hs_trail_formel', 'abzug_60hz', 'breite_raender', 'ungueltig', 'panel_44']),
    'KUnit: kein Fehlschlag': 'not ok' not in kern,
    'KUnit: Suite bestanden': re.search(r'\] ok \d+ mtk-dsi-cphy', kern) is not None,
    'KUnit Panel: 14 Faelle bestanden': sorted({f for e, f in pfaelle if e == 'ok'}) == sorted(panel),
    'KUnit Panel: Suite bestanden': re.search(r'\] ok \d+ panel-l83', kern) is not None,
    'bild 3 entlaedt die Pruefmodule': 'bild: Pruefmodule entladen' in log and 'NACH_STUFE3 0' in log,
    'bild 4 laedt sie wieder': 'NACH_STUFE4 3' in log,
    'bild ohne Abbruch': 'bild: ABBRUCH' not in log and log.count('bild: fertig') >= 1,
    'kein Oops/BUG/WARNING': re.search(r'Oops|BUG:|WARNING:|Call trace', kern) is None,
}
for k, v in pruef.items(): print(('ok    ' if v else 'FEHLT ') + k)
gut &= all(pruef.values())
print('DSITEST', 'BESTANDEN' if gut else 'FEHLGESCHLAGEN'); sys.exit(not gut)
