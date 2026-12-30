#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""usb-rueckweg-test.py [IMAGE]: USB-Geraet an, ab, dann ein PC, in QEMU. Aufbau wie usb-host-test.py: Controller und PHY sind Register
im RAM, deshalb zeigt der Test nur, was der Treiber schreibt und in welcher Reihenfolge, nicht was der echte Controller daraus macht.
Der Test verstellt im Host-Betrieb die Register, die ein Reset loeschen kann. Meldungen des Controllers (Anstecken, Busreset des PCs)
kommen ueber Statusregister und einen von Hand ausgeloesten Interrupt."""
import os, re, subprocess, sys, tempfile, time
KERN = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else None
os.environ['TMPDIR'] = tempfile.tempdir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tmp'); os.makedirs(tempfile.tempdir, exist_ok=True)
os.chdir(os.path.dirname(os.path.abspath(__file__)))
b = open(KERN or '../bau/out-qemu/arch/arm64/boot/Image', 'rb').read(); assert b.count(b'mediatek,aus789-musb') == 1
t = tempfile.NamedTemporaryFile(suffix='-Image'); t.write(b.replace(b'mediatek,aus789-musb', b'mediatek,mt6789-musb')); t.flush()
LT = '/sys/module/i2c_sy6970_test/parameters'; T = '/sys/kernel/tracing'
# INTRUSB, USB_L1INTS, dann SPI 127 im GIC
IRQ = 'irq() { devmem 0x9001000a 8 $1; devmem 0x900100a0 32 4; devmem 0x08000210 32 0x80000000; }'
Z = ('zeig() { echo "rolle=$(cat /sys/class/usb_role/*/role) zustand=$(cat /sys/bus/platform/devices/$d/mode) tempo=$(cat /sys/class/udc/$d/current_speed) '
     'power=$(devmem 0x90010001 8) l1=$(devmem 0x900100a4 32) tx=$(devmem 0x90010086 16) rx=$(devmem 0x90010082 16)"; }')
PC = 'devmem 0x90010060 8 0x99; devmem 0x90010001 8 0xf0; irq 4; sleep 1; zeig'   # Busreset mit High Speed
schritte = [
    ('start', 'export TESTLAUF=1', 'dmesg -n 1', IRQ, Z, 'insmod /lib/modules/pwrap-test.ko; insmod /lib/modules/i2c-sy6970-test.ko',
        f'echo 1400 >/sys/module/pwrap_test/parameters/ntc_mv; echo 4000 >/sys/module/pwrap_test/parameters/akku_mv; echo 4000 >{LT}/akku_mv', 'laden 2 >/dev/null; laden an >/dev/null',
        'd=$(ls -d /sys/bus/platform/devices/musb-hdrc*); d=${d##*/}; cd /sys/kernel/config/usb_gadget; mkdir g2; cd g2; echo 0x1d6b >idVendor; mkdir -p configs/c.1 functions/acm.7; ln -s functions/acm.7 configs/c.1/; echo $d >UDC; cd /',
        'insmod /lib/modules/typec.ko; insmod /lib/modules/wusb3801.ko; sleep 1; zeig', f'mount -t tracefs t {T} 2>/dev/null; ls {T}/events/musb | grep -c write'),
    ('pcvorher', PC),
    ('leer', f'echo 0 >{LT}/partner; echo 1 >{LT}/befehl; sleep 1; zeig'),   # Kabel des PCs ab, sonst lehnt der Lader die 5 V ab
    # Ein Geraet weckt den Anschluss (Anstecken, Ruhe, Aufwachen) und wird sofort abgezogen
    ('wecken', f'echo 1 >{LT}/partner; sleep 1; devmem 0x90010060 8 0x1d; irq 0x10; irq 1; irq 2; echo 0 >{LT}/partner; sleep 1; zeig'),
    ('pcdanach', PC),
    ('host', f'echo 1 >{LT}/partner; sleep 1; zeig'),
    ('ab', 'devmem 0x900100a4 32 0; devmem 0x90010086 16 0; devmem 0x90010082 16 0; devmem 0x90010074 16 0; devmem 0x9001000a 8 0',
        f'for i in b w l; do echo 1 >{T}/events/musb/musb_write$i/enable; done; echo 1 >{T}/events/rwmmio/rwmmio_write/enable; echo >{T}/trace; echo 0 >{LT}/partner; sleep 1; echo 0 >{T}/tracing_on; zeig',
        f'grep -E "musb_write|phy_.*set_mode" {T}/trace | cut -c30-; echo 0 >{T}/events/enable'),
    ('pc', PC),
    ('ende', 'dmesg | grep -E "musb|wusb|phy|WARNING|BUG|[O]ops|Call [t]race"'),
]
q = subprocess.Popen(['qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76', '-smp', '2', '-m', '4G',
    '-display', 'none', '-serial', 'pty', '-monitor', 'none', '-no-reboot', '-nic', 'none', '-kernel', t.name,
    '-device', 'loader,addr=0x9001001f,data=4,data-len=1'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
e = {}
try:
    env = dict(os.environ, PORT=re.search(r'/dev/pts/\d+', q.stdout.readline()).group()); time.sleep(10)
    for n, *bef in schritte:
        r = subprocess.run([sys.executable, '-I', '../werkzeuge/seriell.py', '30', *bef], env=env, capture_output=True, text=True)
        e[n] = r.stdout if r.returncode == 0 else 'ABGERISSEN ' + r.stdout + r.stderr
finally:
    q.terminate(); q.wait(); t.close()
open('../logs/qemu-usb-rueckweg' + ('-anderer-kernel' if KERN else '') + '.log', 'w').write('\n'.join(f'######## {n}\n{x}' for n, x in e.items()))
def z(n):
    m = re.findall(r'^rolle=(\S*) zustand=(\S*) tempo=(\S*) power=(\S+) l1=(\S+) tx=(\S+) rx=(\S+)', e[n], re.M)
    return m[-1][:3] + tuple(int(x, 16) for x in m[-1][3:]) if m else ('',) * 3 + (0,) * 4
# (Zeit, Register oder 'phy', Wert)
spur = []
for zeile in e['ab'].splitlines():
    zeile = zeile.rstrip(); zeit = re.search(r'\s(\d+\.\d{6}): (musb_write|rwmmio_write)', zeile)
    if not zeit: continue
    m = re.search(r'musb_write.* \+ ([0-9a-f]+): ([0-9a-f]+)$', zeile); p = re.search(r'set_mode.* val=(0x[0-9a-f]+)', zeile)
    if m: spur.append((float(zeit[1]), int(m[1], 16), int(m[2], 16)))
    elif p: spur.append((float(zeit[1]), 'phy', int(p[1], 16) & 0x3f3f))
def wann(reg, wert, ab=0.0): return next((s[0] for s in spur if s[1] == reg and s[2] == wert and s[0] >= ab), None)
schluss, reset, geraet = wann('phy', 0x3f11), wann(0x74, 3), wann('phy', 0x3f2f)
folge = None not in (schluss, reset, geraet) and schluss < reset < geraet
fifo = [s for s in spur if s[1] in (0x62, 0x63) and folge and reset < s[0] < geraet]
an = next((s[0] for s in spur if s[1] == 1 and s[2] & 0x40 and folge and s[0] > geraet), None)
alles = '\n'.join(e.values())
pruef = {
    'PC sieht das Tablet beim ersten Mal': z('pcvorher')[:3] == ('device', 'b_peripheral', 'high-speed'),
    'USB-Geraet: Host': z('host')[0] == 'host' and not z('host')[3] & 0x40,
    'Schreibzugriffe mitgelesen': len(spur) > 5,
    'ab: PHY meldet Ende der Sitzung, dann Reset, dann Geraet': folge,
    'ab: 32 ms zwischen Reset und Geraet, 5 ms bis zum Pullup': folge and geraet - reset >= .032 and an is not None and an - geraet >= .005,
    'ab: FIFO-Tabelle nach dem Reset neu, 16 Eintraege': len(fifo) == 16,
    'ab: Interrupts und Toggle-Register wieder da': z('ab')[4:] == (0x2f, 0xffff, 0xffff),
    'ab: wieder Geraet, Pullup an': z('ab')[0:2] == ('device', 'b_idle') and z('ab')[3] & 0x40 != 0,
    'PC danach: Busreset kommt an': z('pc')[:3] == ('device', 'b_peripheral', 'high-speed'),
    'Geraet weckt und ist gleich weg: PC danach geht': z('wecken')[1] == 'b_idle' and z('pcdanach')[:3] == ('device', 'b_peripheral', 'high-speed'),
    'kein Kernelfehler, keine Verbindung abgerissen': not re.search(r'WARNING:|BUG:|Oops|Call trace|ABGERISSEN', alles),
}
for k, v in pruef.items(): print(('ok    ' if v else 'FEHLT ') + k)
gut = all(pruef.values()); print('USBRUECKWEGTEST', 'BESTANDEN' if gut else 'FEHLGESCHLAGEN'); sys.exit(not gut)
