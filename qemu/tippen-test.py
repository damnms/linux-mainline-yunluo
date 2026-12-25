#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""tippen-test.py: Antippen zum Aufwecken in QEMU, mit simuliertem NT36523 und Panel (bau/pruefung/spi-nt36523-test.c).
Geprueft: ausgeschaltet Tiefschlaf und Panel ohne Strom wie bisher; eingeschaltet weckt der Doppeltipp bei
dunklem Bild und aus dem Standby, andere Gesten nicht; danach arbeitet der Touch wieder."""
import os, re, subprocess, sys, time
os.chdir(os.path.dirname(os.path.abspath(__file__)))
q = subprocess.Popen(['qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76', '-smp', '4', '-m', '4G',
    '-display', 'none', '-serial', 'pty', '-monitor', 'none', '-no-reboot', '-nic', 'none',
    '-kernel', '../bau/out-qemu/arch/arm64/boot/Image'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
P = '/sys/module/spi_nt36523_test/parameters'; W = '/sys/bus/spi/devices/spi0.0/power/wakeup'
def marke(n): return f'echo "MARKE {n}" >/dev/kmsg'
def par(n, v, s=1): return f'echo {v} >{P}/{n}; sleep {s}'
# Der Wecker beendet den Standby, falls das Tippen nicht weckt
def standby(tipp, sek=6): return (f'echo {tipp} >{P}/tipp_im_schlaf; echo {sek} >/sys/module/yunluo_wecker/parameters/sekunden; a=$(date +%s); '
    f'echo freeze >/sys/power/state; echo "SCHLAF {tipp} rc $? $(($(date +%s) - a)) s"; echo 0 >/sys/module/yunluo_wecker/parameters/sekunden; sleep 1')
# Laeuft losgeloest: der Standby beendet die Shell der Konsole
ablauf = [
    marke('aus'), par('bild', 0), par('tipp', 15), standby(15, 3), par('bild', 1, 3), marke('ein'), f'echo enabled >{W}; echo "rc $? $(cat {W})"', par('bild', 0),
    marke('andere'), par('tipp', 24), par('tipp', 0), marke('doppelt'), par('tipp', 15), marke('format2'), par('tipp', 115),
    marke('schlaf'), standby(15), marke('schlaffremd'), standby(24, 3), marke('wieder'), par('bild', 1, 14),
    marke('schnell'), 'for i in 1 2 3; do ' + par('bild', 0, 0) + '; ' + par('bild', 1, 0) + '; done; ' + par('bild', 0) + '; ' + par('tipp', 15),
    marke('abgeschaltet'), f'echo disabled >{W}', par('tipp', 15), par('bild', 1, 3), par('bild', 0), marke('ende'), 'echo FERTIG',
]
schritte = [
    ['40', 'export TESTLAUF=1', 'dmesg -n 1', 'touch-start >/dev/null; insmod /lib/modules/yunluo-wecker.ko', f'echo "VORGABE $(cat {W})"'],
    ['20', *[f"cat >>/run/t <<'X'\n" + '\n'.join(ablauf[i:i + 6]) + '\nX' for i in range(0, len(ablauf), 6)], 'setsid sh /run/t >/run/t.log 2>&1 &'],
    ['70', 'i=0; until grep -q FERTIG /run/t.log || [ $i = 60 ]; do sleep 1; i=$((i + 1)); done; cat /run/t.log'],
    ['20', 'dmesg | grep -E "MARKE|chip-test|nt36523|WARNING|BUG|Oops|Call trace"', 'cat /sys/kernel/debug/wakeup_sources | grep spi0'],
]
rc = True; log = ''
try:
    env = dict(os.environ, PORT=re.search(r'/dev/pts/\d+', q.stdout.readline()).group()); time.sleep(12)
    for b in schritte:
        if 'until' in b[1]: time.sleep(35)   # im Standby nichts tippen
        r = subprocess.run([sys.executable, '-I', '../werkzeuge/seriell.py', *b], env=env, capture_output=True, text=True)
        log += r.stdout; rc &= r.returncode == 0
finally:
    q.terminate(); q.wait()
open('../logs/qemu-tippen.log', 'w').write(log)
kern = log.split('dmesg | grep -E')[-1]
teil = {t.split('\n', 1)[0].strip(): t for t in kern.split('MARKE ')[1:]}
def tasten(n): return teil.get(n, '').count('KEY_WAKEUP 1')
def schlaf(tipp, n): return [(int(a), int(b)) for a, b in re.findall(rf'^SCHLAF {tipp} rc (\d+) (\d+) s', log, re.M)][n]
pruef = {
    'Vorgabe: aus': 'VORGABE disabled' in log,
    'aus: Tiefschlaf, Panel ohne Strom, Tippen tut nichts': 'Panel aus, Befehl 0x11, Strom 0' in teil['aus'] and tasten('aus') == 0,
    'aus: Tippen weckt nicht aus dem Standby': schlaf(15, 0)[0] == 0 and schlaf(15, 0)[1] >= 2,
    'ein: Gestenmodus, Panel behaelt Strom': 'rc 0 enabled' in log and 'Panel aus, Befehl 0x13, Strom 1' in teil['ein'],
    'andere Geste und leere Meldung: nichts': tasten('andere') == 0,
    'Doppeltipp: eine Taste, gedrueckt und losgelassen': tasten('doppelt') == 1 and teil['doppelt'].count('KEY_WAKEUP 0') == 1,
    'Doppeltipp im erweiterten Format': tasten('format2') == 1,
    'Doppeltipp weckt aus dem Standby': schlaf(15, 1)[0] == 0 and schlaf(15, 1)[1] <= 2 and tasten('schlaf') == 1,
    'andere Geste aus dem Standby: keine Taste': tasten('schlaffremd') == 0,
    'Bild an: Firmware neu geladen, Touch meldet wieder': 'Firmware vollstaendig' in teil['wieder'] and tasten('wieder') == 0,
    'schnell aus und an: Doppeltipp geht danach': tasten('schnell') == 1,
    'bei dunklem Bild abgeschaltet: Tippen tut sofort nichts': tasten('abgeschaltet') == 0,
    'danach wieder Tiefschlaf und Panel ohne Strom': teil['abgeschaltet'].rstrip().splitlines() and 'Panel aus, Befehl 0x11, Strom 0' in teil['abgeschaltet'],
    'kein SPI-Zugriff im Standby': 'ALARM' not in kern,
    'kein Oops/BUG/WARNING': re.search(r'^\[[ 0-9.]+\].*(WARNING:|BUG:|Oops|Call trace)', kern, re.M) is None,
}
for k, v in pruef.items(): print(('ok    ' if v else 'FEHLT ') + k)
gut = rc and all(pruef.values())
print('TIPPTEST', 'BESTANDEN' if gut else 'FEHLGESCHLAGEN'); sys.exit(not gut)
