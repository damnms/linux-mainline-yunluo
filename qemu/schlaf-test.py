#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""schlaf-test.py: prueft in QEMU den Ablauf von `schlaf` (s2idle). Die QEMU-Maschine hat kein
MediaTek-Display: geprueft werden Einfrieren, Schlaf, Wecker, Notwecker, USB-Gadget (dummy_hcd),
Touch-Treiber im simulierten SPI, die Ein-Taste am simulierten PMIC (Wert des Zwangs-Neustarts)
und die Sperre bei nur lesend geladenem UFS-Treiber."""
import os, re, subprocess, sys, time
os.chdir(os.path.dirname(os.path.abspath(__file__)))
q = subprocess.Popen(['qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76', '-smp', '8', '-m', '4G',
    '-display', 'none', '-serial', 'pty', '-monitor', 'none', '-no-reboot', '-nic', 'none',
    '-kernel', '../bau/out-qemu/arch/arm64/boot/Image'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
log = ''; gut = True; teile = {}
def sende(name, sek, *b):
    global log, gut
    r = subprocess.run([sys.executable, '-I', '../werkzeuge/seriell.py', str(sek), *b], env=env, capture_output=True, text=True)
    teile[name] = r.stdout; log += r.stdout; gut &= r.returncode == 0
try:
    env = dict(os.environ, PORT=re.search(r'/dev/pts/\d+', q.stdout.readline()).group()); time.sleep(12)
    sende('vor', 60, 'export TESTLAUF=1', 'dmesg -n 1', 'insmod /lib/modules/pwrap-test.ko', 'touch-start')
    def schlaf(name, b, erst):
        sende(name + '-los', 5, b); time.sleep(erst)
        for _ in range(20):
            sende(name, 5, 'schlaf log')
            if re.search(r'^schlaf: ENDE', teile[name], re.M): return
            time.sleep(1)
    for name, b, erst in (('test', 'schlaf test', 8), ('n5', 'schlaf 5', 8), ('taste', 'schlaf taste', 23)): schlaf(name, b, erst)
    sende('falsch', 10, 'schlaf 21', 'schlaf 5 xyz')
    sende('ende', 20, 'cat /sys/power/suspend_stats/success', 'dmesg | grep -E "pmic-test: 0x014c|schlaf:|PM: suspend|Oops|BUG|WARNING|Call trace"',
          'insmod /lib/modules/libblake2b.ko; insmod /lib/modules/ufshcd-core.ko bringup_ro=1')
    schlaf('ufs', 'schlaf 5', 1)
finally:
    q.terminate(); q.wait()
open('../logs/qemu-schlaf.log', 'w').write(log)
kern = '\n'.join(z for z in log.splitlines() if re.match(r'\[ *\d+\.\d+\] ', z))
def sek(t):
    m = re.search(r'wach nach (\d+) s, geweckt durch: (\w+)', teile[t]); return (int(m[1]), m[2]) if m else (None, None)
pruef = {
    'Probe wacht von selbst auf': 'ENDE GUT' in teile['test'] and sek('test')[1] == 'Probe' and 4 <= (sek('test')[0] or 0) <= 9,
    'Wecker nach 5 s': 'ENDE GUT' in teile['n5'] and sek('n5')[1] == 'Wecker' and 4 <= (sek('n5')[0] or 0) <= 7,
    'Notwecker nach 20 s': 'ENDE GUT' in teile['taste'] and sek('taste')[1] == 'Wecker' and 19 <= (sek('taste')[0] or 0) <= 23,
    'Kernel zaehlt 2 echte Schlafphasen': re.search(r'^[23]$', teile['ende'], re.M) is not None,
    'Zwangs-Neustart per Ein-Taste bleibt an': re.search(r'pmic-test: 0x014c: 0x1225 -> 0x0225', kern) is not None,
    'mehr als 20 s abgelehnt': '1 bis 20 Sekunden' in teile['falsch'] and 'unbekannt: xyz' in teile['falsch'],
    'UFS nur lesend geladen: abgelehnt': 'ABBRUCH: UFS nur lesend geladen' in teile['ufs'],
    'kein Oops/BUG/WARNING': re.search(r'Oops|BUG:|WARNING:|Call trace', kern) is None,
}
for k, v in pruef.items(): print(('ok    ' if v else 'FEHLT ') + k)
gut &= all(pruef.values())
print('SCHLAFTEST', 'BESTANDEN' if gut else 'FEHLGESCHLAGEN'); sys.exit(not gut)
