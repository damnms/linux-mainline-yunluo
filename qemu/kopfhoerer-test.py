#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""kopfhoerer-test.py: Kopfhoerer am USB-C-Anschluss in QEMU. Echt sind die Treiber fuer USB-C-Chip, Umschalter und Zubehoererkennung;
die Chips bilden i2c-sy6970-test.c, i2c-ktz8866-test.c und pwrap-test.c aus bau/pruefung nach. Kein Ton und keine Soundkarte."""
import os, re, subprocess, sys, tempfile, time
os.environ['TMPDIR'] = tempfile.tempdir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tmp'); os.makedirs(tempfile.tempdir, exist_ok=True)
os.chdir(os.path.dirname(os.path.abspath(__file__)))
b = open('../bau/out-qemu/arch/arm64/boot/Image', 'rb').read(); assert b.count(b'mediatek,aus789-musb') == 1
t = tempfile.NamedTemporaryFile(suffix='-Image'); t.write(b.replace(b'mediatek,aus789-musb', b'mediatek,mt6789-musb')); t.flush()
LT, K, P = (f'/sys/module/{m}/parameters' for m in ('i2c_sy6970_test', 'i2c_ktz8866_test', 'pwrap_test'))
def partner(n): return f'echo {n} >{LT}/partner'
def stecker(n, l): return f'echo {n} >{K}/stecker; echo {l} >{P}/leitung'
def taste(mv, n=0): return f'echo {mv} >{P}/taste_mv; echo {n} >{P}/leitung'
ROLLE = 'echo "rolle=$(cat /sys/class/usb_role/*/role)"'
SCHLAF = 'echo 3 >/sys/module/yunluo_wecker/parameters/sekunden; echo freeze >/sys/power/state; echo "rc=$?"'
schritte = [
    ('start', 1, 'export TESTLAUF=1', 'dmesg -n 1', 'lade() { for m; do insmod /lib/modules/$m.ko; done; }',
        'lade pwrap-test i2c-sy6970-test i2c-ktz8866-test; ' + f'echo 1400 >{P}/ntc_mv; echo 4000 >{P}/akku_mv; echo 4000 >{LT}/akku_mv; echo Y >{K}/afehlt', 'laden 2 >/dev/null; laden an'),
    ('gadget', 1, 'd=$(ls -d /sys/bus/platform/devices/musb-hdrc*); d=${d##*/}; cd /sys/kernel/config/usb_gadget; mkdir g2; cd g2; echo 0x1d6b >idVendor; mkdir -p configs/c.1 functions/acm.7; ln -s functions/acm.7 configs/c.1/; echo $d >UDC; cd /',
        f'echo 1 >{LT}/befehl'), # nichts gesteckt, keine Spannung von aussen
    # Erst ohne Umschalter: der Anschluss muss trotzdem gehen
    ('ohne', 1, 'lade yunluo-wecker soundcore snd snd-timer snd-pcm snd-compress snd-soc-core typec snd-soc-mt6358-accdet fsa4480 wusb3801 2>/dev/null; echo "module snd_soc_mt6358_accdet +p; module fsa4480 +p" >/proc/dynamic_debug/control; sleep 1; ls /sys/class/typec', partner(1), 'sleep 1', ROLLE),
    ('ohneaudio', 3, partner(3), 'sleep 1', ROLLE),
    ('mit', 1, partner(0), f'rmmod wusb3801 fsa4480; echo N >{K}/afehlt; lade fsa4480 wusb3801; sleep 1; ls /sys/class/typec'),
    ('stick', 1, partner(1), 'sleep 1', ROLLE),
    ('stickweg', 1, partner(0)),
    ('headset', 3, stecker(4, 1), partner(3), 'sleep 1', ROLLE, 'cat /sys/class/typec/port0-partner/accessory_mode'),
    ('knopf', 1, taste(40)), ('knopflos', 1, taste(40, 1)), ('lauter', 1, taste(150)), ('lauterlos', 1, taste(150, 1)),
    ('leiser', 1, taste(300)), ('leiserlos', 1, taste(300, 1)),
    ('schlaf', 3, SCHLAF),
    ('buchseleer', 1, stecker(1, 3)), ('buchsevoll', 4, stecker(4, 1)),
    ('ab', 1, partner(0)),
    ('dreipolig', 3, stecker(2, 0), partner(3)), ('dreipoligruhe', 6, 'true'), ('dreipoligab', 1, partner(0)),
    ('leer', 5, stecker(1, 3), partner(3)), ('spaeter', 4, stecker(4, 1)), ('spaeterab', 1, partner(0)),
    ('schnell', 3, stecker(4, 1), 'for i in 1 2 3 4 5 6 7 8 9 10; do ' + partner(3) + '; usleep 90000; ' + partner(0) + '; usleep 90000; done'),
    ('dio', 1, f'rmmod wusb3801 fsa4480; echo 241 >{K}/kennung; lade fsa4480 wusb3801'),
    ('dioheadset', 3, stecker(4, 1), partner(3)), ('dioab', 1, partner(0)),
    ('diounbekannt', 3, stecker(1, 1), partner(3)), ('diounbekanntab', 1, partner(0)),
    ('treiberweg', 1, partner(3), 'sleep 3; rmmod wusb3801; sleep 1; rmmod fsa4480 snd-soc-mt6358-accdet; echo "rc=$?"'),
    ('host', 1, partner(0), 'lade snd-soc-mt6358-accdet fsa4480 wusb3801', partner(1), 'sleep 1', ROLLE),
]
q = subprocess.Popen(['qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76', '-smp', '2', '-m', '4G',
    '-display', 'none', '-serial', 'pty', '-monitor', 'none', '-no-reboot', '-nic', 'none', '-kernel', t.name,
    '-device', 'loader,addr=0x9001001f,data=4,data-len=1'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
e = {}
try:
    env = dict(os.environ, PORT=re.search(r'/dev/pts/\d+', q.stdout.readline()).group()); time.sleep(10)
    for n, warte, *bef in schritte:
        if bef[0] == SCHLAF:
            subprocess.run([sys.executable, '-I', '../werkzeuge/seriell.py', '5', f'dmesg -c >>/run/alles; (sleep 2; {SCHLAF}) >/run/aus 2>&1 &'], env=env, capture_output=True)
            time.sleep(8); bef = ['cat /run/aus']
        else: bef[0] = 'dmesg -c >>/run/alles; ' + bef[0]
        r = subprocess.run([sys.executable, '-I', '../werkzeuge/seriell.py', '40', *bef, f'sleep {warte}', 'echo KERNEL; dmesg | grep -vE "lader-test: schreibt|laden:|ktz-test: schreibt|pmic-test: 0x11"'], env=env, capture_output=True, text=True)
        e[n] = r.stdout if r.returncode == 0 else 'ABGERISSEN ' + r.stdout + r.stderr
finally:
    q.terminate(); q.wait()
os.makedirs('../logs', exist_ok=True); open('../logs/qemu-kopfhoerer.log', 'w').write('\n'.join(f'######## {n}\n{x}' for n, x in e.items()))
def kern(n): return e[n].split('\nKERNEL\n')[-1]
def meldung(n): return [int(x, 16) for x in re.findall(r'mt6358-accdet\S*: report (0x[0-9a-f]+)', kern(n))]
def reg(n, r):
    m = re.findall(r'et-test: schreibt 0x%02x = 0x([0-9a-f]+)' % r, kern(n)); return int(m[-1], 16) if m else None
def pin(n):
    m = re.findall(r'Pin 111 = (\d)', kern(n)); return int(m[-1]) if m else None
def einheit(n):
    m = re.findall(r'pmic-test: 0x250a: \S+ -> 0x([0-9a-f]+)', kern(n)); return int(m[-1], 16) & 1 if m else None
def usb(n): return reg(n, 5) == 0x18 and reg(n, 4) == 0x98 and pin(n) == 0
alles = '\n'.join(e.values()); HEADSET, KOPF = 3, 1
pruef = {
    'ohne Umschalter: Anschluss da, Stick wird Host': 'port0' in e['ohne'] and 'rolle=host' in e['ohne'] and 'going on without' in alles,
    'ohne Umschalter: Kopfhoereradapter schadet nicht': 'rolle=device' in e['ohneaudio'] and not meldung('ohneaudio'),
    'mit Umschalter: Anschluss da, Vorgabe USB': 'port0' in e['mit'] and reg('mit', 5) == 0x18 and reg('mit', 4) == 0x98 and pin('mit') != 1,
    'Stick: Host, Schalter bleiben auf USB': 'rolle=host' in e['stick'] and reg('stick', 5) in (None, 0x18) and pin('stick') is None,
    'Headset: Schalter auf Ton, UART getrennt': reg('headset', 5) == 0 and reg('headset', 4) == 0x9f and pin('headset') == 1 and 'audio' in e['headset'],
    'Headset gemeldet': meldung('headset') == [HEADSET],
    'Tasten: Hoerer, lauter, leiser': [meldung(n) for n in ('knopf', 'knopflos', 'lauter', 'lauterlos', 'leiser', 'leiserlos')] == [[0x4003], [3], [0x2003], [3], [0x1003], [3]],
    'Headset uebersteht den Standby': 'rc=0' in e['schlaf'] and 0 not in meldung('schlaf') and einheit('schlaf') == 1,
    'Kopfhoerer aus dem Adapter und wieder hinein': meldung('buchseleer') == [0] and meldung('buchsevoll') == [HEADSET],
    'Adapter weg: abgemeldet, Einheit aus, zurueck auf USB': meldung('ab') == [0] and einheit('ab') == 0 and usb('ab'),
    'ohne Mikrofon: Schalter des Mikrofons zu, Kopfhoerer gemeldet': reg('dreipolig', 4) is not None and meldung('dreipolig') == [KOPF],
    'ohne Mikrofon: Einheit geht nach 6 s aus': einheit('dreipoligruhe') == 0 and not meldung('dreipoligruhe'),
    'ohne Mikrofon: weg': meldung('dreipoligab') == [0] and usb('dreipoligab'),
    'leerer Adapter: nichts gemeldet, spaeter erkannt': not meldung('leer') and meldung('spaeter') == [HEADSET] and usb('spaeterab'),
    'zehnmal schnell stecken: am Ende USB, nichts gemeldet': not meldung('schnell') and usb('schnell'),
    'DIO4480: Headset, zurueck auf USB': meldung('dioheadset') == [HEADSET] and usb('dioab') and reg('dioheadset', 0x12) == 0x49,
    'DIO4480: unbekannter Stecker wird von Hand verbunden': reg('diounbekannt', 5) == 0 and reg('diounbekannt', 4) == 0x9f and usb('diounbekanntab'),
    'Treiber bei gestecktem Headset entfernt: zurueck auf USB': usb('treiberweg') and einheit('treiberweg') == 0 and 'rc=0' in e['treiberweg'],
    'danach geht der Host': 'rolle=host' in e['host'],
    'Auswahl nur bei offenen Schaltern geaendert': 'Auswahl bei geschlossenen' not in alles,
    'kein ALARM, kein Kernelfehler, keine Verbindung abgerissen': not re.search(r'ALARM|WARNING:|BUG:|Oops|Call trace|ABGERISSEN|interrupt stays', alles),
}
for k, v in pruef.items(): print(('ok    ' if v else 'FEHLT ') + k)
gut = all(pruef.values()); print('KOPFHOERERTEST', 'BESTANDEN' if gut else 'FEHLGESCHLAGEN'); sys.exit(not gut)
