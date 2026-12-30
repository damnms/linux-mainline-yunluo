#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""usb-host-test.py: Rollenwechsel des USB-Anschlusses in QEMU. Echt sind die Treiber fuer USB-C-Chip, Lader, PHY und
USB-Controller; Lader und USB-C-Chip bildet bau/pruefung/i2c-sy6970-test.c nach, Controller und PHY sind Register im RAM.
Geraete am Anschluss lassen sich so nicht nachbilden, nur der Wechsel selbst."""
import os, re, subprocess, sys, tempfile, time
os.environ['TMPDIR'] = tempfile.tempdir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tmp'); os.makedirs(tempfile.tempdir, exist_ok=True)
os.chdir(os.path.dirname(os.path.abspath(__file__)))
KERN = '../bau/out-qemu/arch/arm64/boot/Image'
b = open(KERN, 'rb').read(); assert b.count(b'mediatek,aus789-musb') == 1
t = tempfile.NamedTemporaryFile(suffix='-Image'); t.write(b.replace(b'mediatek,aus789-musb', b'mediatek,mt6789-musb')); t.flush()
LT = '/sys/module/i2c_sy6970_test/parameters'
Z = ('zeig() { echo "rolle=$(cat /sys/class/usb_role/*/role) devctl=$(devmem 0x90010060 8) power=$(devmem 0x90010001 8) '
     'iddig=$(($(devmem 0x9000636c 32) >> 1 & 1)) erzwungen=$(($(devmem 0x9000636c 32) >> 9 & 1)) '
     'typ=$(cat /sys/class/typec/port0/data_role)"; }')
ST = '/sys/module/yunluo_sleep/parameters/stages'
SCHLAF = 'echo 3 >/sys/module/yunluo_wecker/parameters/sekunden; echo freeze >/sys/power/state; echo "rc=$?"'
schritte = [
    ('start', 0, 'export TESTLAUF=1', 'dmesg -n 1', Z, 'insmod /lib/modules/pwrap-test.ko; insmod /lib/modules/i2c-sy6970-test.ko',
        f'echo 1400 >/sys/module/pwrap_test/parameters/ntc_mv; echo 4000 >/sys/module/pwrap_test/parameters/akku_mv; echo 4000 >{LT}/akku_mv', 'laden 2 >/dev/null; laden an'),
    ('musb', 1, 'd=$(ls -d /sys/bus/platform/devices/musb-hdrc*); d=${d##*/}; echo "geraet $d"; ls /sys/class/udc /sys/class/usb_role /sys/bus/usb/devices'),
    ('gadget', 2, 'cd /sys/kernel/config/usb_gadget; mkdir g2; cd g2; echo 0x1d6b >idVendor; mkdir -p configs/c.1 functions/acm.7; ln -s functions/acm.7 configs/c.1/; echo $d >UDC; cat UDC; cd /', 'zeig'),
    ('typec', 2, 'insmod /lib/modules/yunluo-wecker.ko 2>/dev/null; insmod /lib/modules/typec.ko; insmod /lib/modules/wusb3801.ko; sleep 1; ls /sys/class/typec', 'zeig'),
    ('ladegeraet', 2, f'echo 2 >{LT}/partner; sleep 1; zeig'),
    ('fremdspannung', 3, f'echo 0 >{LT}/partner; sleep 1; echo 1 >{LT}/partner; sleep 1; zeig'),
    ('ab', 1, f'echo 0 >{LT}/partner; echo 1 >{LT}/befehl; sleep 1; zeig'),
    # Stecken und Ziehen waehrend des Schlafs (Stufe a: USB aus). auf: nach dem Aufwachen, vor dem Controller; ein: nach dem Controller, vor dem Schlaf
    ('schlafauf', 1, f'echo a >{ST}; echo 1 >{LT}/partner_auf; {SCHLAF}; sleep 1; echo "wecken=$(cat /sys/bus/i2c/devices/*-0060/power/wakeup)"; zeig'),
    ('schlafab', 1, f'echo 0 >{LT}/partner; sleep 1; zeig'),
    ('schlafein', 1, f'echo 1 >{LT}/partner_ein; {SCHLAF}; sleep 1; zeig'),
    ('schlafab2', 1, f'echo 0 >{LT}/partner; sleep 1; zeig'),
    ('netzteilauf', 2, f'echo 2 >{LT}/partner_auf; {SCHLAF}; sleep 1; zeig; cat /sys/class/typec/port0/power_role'),
    ('ohnestufe', 1, f'echo 0 >{LT}/partner; sleep 1; echo >{ST}; echo 1 >{LT}/partner_auf; {SCHLAF}; sleep 1; echo "wecken=$(cat /sys/bus/i2c/devices/*-0060/power/wakeup)"; zeig; echo 0 >{LT}/partner; sleep 1; echo a >{ST}'),
    ('stick', 1, f'echo 1 >{LT}/partner; sleep 1; zeig'),
    # Ein Tongeraet abziehen, waehrend es spielt (bau/pruefung/musb-test.c): der Treiber darf nicht auf den leeren Puffer warten
    ('abziehen', 1, 'insmod /lib/modules/musb-test.ko voll=1 2>/dev/null; sleep 1; zeig'),
    # Ton ueber die Warteschlange des Controllers, ein Faden spielt die Hardware (bau/pruefung/musb-qmu-test.c)
    ('schlange', 1, 'insmod /lib/modules/musb-qmu-test.ko 2>/dev/null; zeig'),
    # Stroeme starten und abbrechen, waehrend der Interrupt Auftraege zurueckgibt
    ('schlangedauer', 1, 'insmod /lib/modules/musb-qmu-test.ko dauer=10 2>/dev/null; zeig'),
    ('schlaf', 1, 'echo freeze >/sys/power/state; echo "rc=$?"; zeig'),
    # Wer zuerst dran ist, wechselt: so oft versuchen, bis der Controller schon schlief, als der Lader ablehnte
    ('schlafcontroller', 1, 'echo 1 >/sys/power/pm_print_times; n=0; while [ $n -lt 300 ] && ! dmesg | grep -q "musb-hdrc.*suspend.* returned 0"; do n=$((n+1)); echo freeze >/sys/power/state; done 2>/dev/null; echo "versuche=$n"; echo 0 >/sys/power/pm_print_times; zeig'),
    ('adbaus', 1, 'echo >/sys/kernel/config/usb_gadget/g2/UDC; zeig'),
    ('adban', 1, 'echo $d >/sys/kernel/config/usb_gadget/g2/UDC; echo "rc=$?"; zeig'),
    ('modus', 1, 'echo peripheral >/sys/bus/platform/devices/$d/mode; echo "rc=$?"; zeig'),
    ('stickweg', 1, f'echo 0 >{LT}/partner; sleep 1; zeig'),
    ('oft', 1, f'for i in 1 2 3 4 5 6 7 8 9 10; do echo 1 >{LT}/partner; sleep 1; echo 0 >{LT}/partner; sleep 1; done; zeig'),
    ('ueberlast', 3, f'echo 1 >{LT}/partner; sleep 1; echo 5 >{LT}/befehl; sleep 1; zeig'),
    ('nochmal', 1, f'echo 0 >{LT}/partner; sleep 1; echo 1 >{LT}/partner; sleep 1; zeig'),
    ('treiberweg', 1, 'rmmod wusb3801; echo "rc=$?"; zeig'),
    ('treiberda', 1, 'insmod /lib/modules/wusb3801.ko; sleep 1; zeig'),
    ('controllerweg', 2, 'echo $d >/sys/bus/platform/drivers/musb-hdrc/unbind; echo "rc=$?"; ls /sys/class/usb_role'),
    ('ladendanach', 14, f'echo 0 >{LT}/partner; echo 2 >{LT}/partner; echo 2 >{LT}/befehl'),
    ('zuletzt', 0, 'laden folge 1'),
]
# loader: Kennung des Controllers, "dynamische FIFOs"
q = subprocess.Popen(['qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76', '-smp', '2', '-m', '4G',
    '-display', 'none', '-serial', 'pty', '-monitor', 'none', '-no-reboot', '-nic', 'none', '-kernel', t.name,
    '-device', 'loader,addr=0x9001001f,data=4,data-len=1'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
e = {}
try:
    env = dict(os.environ, PORT=re.search(r'/dev/pts/\d+', q.stdout.readline()).group()); time.sleep(10)
    for n, warte, *bef in schritte:
        if SCHLAF in bef[0]:
            # Im Schlaf gehen Zeichen verloren: im Hintergrund, Ausgabe danach abholen
            subprocess.run([sys.executable, '-I', '../werkzeuge/seriell.py', '5', f'dmesg -c >>/run/alles; (sleep 3; {bef[0]}) >/run/aus 2>&1 &'], env=env, capture_output=True)
            time.sleep(12); bef = ['cat /run/aus']
        r = subprocess.run([sys.executable, '-I', '../werkzeuge/seriell.py', '60', *(bef if bef == ['cat /run/aus'] else ['dmesg -c >>/run/alles; ' + bef[0], *bef[1:]]), *([f'sleep {warte}'] if warte else []),
            'echo KERNEL; dmesg | grep -vE "lader-test: schreibt|laden:|pmic-test"'], env=env, capture_output=True, text=True)
        e[n] = r.stdout if r.returncode == 0 else 'ABGERISSEN ' + r.stdout + r.stderr
finally:
    q.terminate(); q.wait()
open('../logs/qemu-usb-host.log', 'w').write('\n'.join(f'######## {n}\n{x}' for n, x in e.items()))
def kern(n): return e[n].split('\nKERNEL\n')[-1]
def z(n):
    m = re.findall(r'^rolle=(\S*) devctl=(\S+) power=(\S+) iddig=(\d) erzwungen=(\d) typ=(.*)$', e[n], re.M)
    return (m[-1][0], int(m[-1][1], 16) & 1, int(m[-1][2], 16) >> 6 & 1, m[-1][3] + m[-1][4], m[-1][5]) if m else None
# Das Session-Bit setzt musb_start() auch als Geraet, weil die VBUS-Bits im RAM 0 sind
# Nach einem Schlaf als Geraet ist es 0
GERAET = ('device', 1, 1, '11'); HOST = ('host', 1, 0, '01')
def ist(n, w): return z(n) is not None and z(n)[:4] == w
def fehler(n): return re.search(r'^rc=[1-9]', e[n], re.M) is not None
alles = '\n'.join(e.values())
pruef = {
    'Controller da, Vorgabe Geraet, Rollenschalter erst danach': ist('gadget', GERAET),
    'USB-C-Chip da, ohne Gegenstelle Geraet, 5 V aus': 'port0' in e['typec'] and ist('typec', GERAET) and 'Boost an' not in kern('typec'),
    'Ladegeraet: Geraet, 5 V aus': ist('ladegeraet', GERAET) and 'Boost an' not in kern('ladegeraet'),
    'Geraet gemeldet, aber Spannung von aussen: bleibt Geraet, 5 V aus': ist('fremdspannung', GERAET) and 'Boost an' not in kern('fremdspannung') and 'Failed to enable VBUS' in kern('fremdspannung'),
    'Stick im Schlaf gesteckt: Host nach dem Aufwachen, 5 V an, Kabel weckt': not fehler('schlafauf') and ist('schlafauf', HOST) and 'Boost an' in kern('schlafauf') and 'wecken=enabled' in e['schlafauf'],
    'Stick beim Einschlafen gesteckt: Schlaf bricht ab, Host': fehler('schlafein') and ist('schlafab', GERAET) and ist('schlafein', HOST) and ist('schlafab2', GERAET),
    'Netzteil im Schlaf gesteckt: bleibt Geraet, 5 V aus': not fehler('netzteilauf') and ist('netzteilauf', ('device', 0, 1, '11')) and '[sink]' in e['netzteilauf'] and 'Boost an' not in kern('netzteilauf'),
    'ohne Stufe a: Kabel weckt nicht, Stick geht nach dem Aufwachen': not fehler('ohnestufe') and ist('ohnestufe', HOST) and 'wecken=disabled' in e['ohnestufe'],
    'Stick: Host, dann 5 V an': ist('stick', HOST) and 'Boost an' in kern('stick') and '[host]' in e['stick'],
    'Tongeraet beim Spielen abgezogen: kein Haenger': re.search(r'musb-test: 5 Auftraege, laengster \d{1,2} ms, .*Rest 0', kern('abziehen')) is not None and ist('abziehen', HOST),
    'Ton ueber die Warteschlange: Reihenfolge, lange Auftraege, Abbruch, Fehler': 'qmu-test: BESTANDEN' in kern('schlange') and ist('schlange', HOST),
    'Ton tausendfach starten und abbrechen: Endpunkt immer frei': 'qmu-test: BESTANDEN' in kern('schlangedauer') and 'SCHLECHT' not in kern('schlangedauer') and ist('schlangedauer', HOST),
    'Host: kein Standby, 5 V bleiben an': fehler('schlaf') and ist('schlaf', HOST) and 'Boost aus' not in kern('schlaf'),
    'Schlaf abgelehnt, Controller war schon aus: bleibt Host': ist('schlafcontroller', HOST) and re.search(r'musb-hdrc.*suspend.* returned 0', kern('schlafcontroller')) is not None,
    'adb aus und an stoert den Host nicht': ist('adbaus', HOST) and ist('adban', HOST) and re.search(r'^rc=0', e['adban'], re.M) is not None,
    'sysfs mode wird abgelehnt': fehler('modus') and ist('modus', HOST),
    'Stick weg: 5 V aus, adb wieder da': ist('stickweg', GERAET) and 'Boost aus' in kern('stickweg'),
    'zehnmal hin und her': ist('oft', GERAET) and kern('oft').count('Boost an') == kern('oft').count('Boost aus') == 10,
    '5 V ueberlastet: bleibt aus bis zum naechsten Stecken': 'VBUS output off' in kern('ueberlast') and kern('ueberlast').count('Boost an') == 1 and 'Boost an' in kern('nochmal') and ist('nochmal', HOST),
    'USB-C-Treiber weg: 5 V aus, Geraet': ist('treiberweg', GERAET) and 'Boost aus' in kern('treiberweg'),
    'USB-C-Treiber wieder da: Host': ist('treiberda', HOST) and 'Boost an' in kern('treiberda'),
    'Controller laesst sich entfernen': 'rc=0' in e['controllerweg'],
    'danach laedt der Akku': 'Charging, Halt: none' in e['zuletzt'],
    'kein ALARM': 'ALARM' not in alles,
    'kein Kernelfehler, keine Verbindung abgerissen': not re.search(r'WARNING:|BUG:|Oops|Call trace|ABGERISSEN', alles),
}
for k, v in pruef.items(): print(('ok    ' if v else 'FEHLT ') + k)
gut = all(pruef.values()); print('USBHOSTTEST', 'BESTANDEN' if gut else 'FEHLGESCHLAGEN'); sys.exit(not gut)
