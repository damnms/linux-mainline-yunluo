#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""schlaf-usb-test.py: Schlaf mit eingeschaltetem USB-Controller als Geraet und ohne Rolle, in QEMU. Die Register von
Controller und PHY liegen im RAM (wie in usb-host-test.py), der Zustand waehrend des Schlafs kommt ueber den QEMU-Monitor.
Ohne Stufe a bleibt der PHY im Schlaf an. Prueft auch schlafmess.ko mit Attrappen-Registern."""
import os, re, socket, subprocess, sys, tempfile, time
os.environ['TMPDIR'] = tempfile.tempdir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tmp'); os.makedirs(tempfile.tempdir, exist_ok=True)
os.chdir(os.path.dirname(os.path.abspath(__file__)))
b = open('../bau/out-qemu/arch/arm64/boot/Image', 'rb').read(); assert b.count(b'mediatek,aus789-musb') == 1
t = tempfile.NamedTemporaryFile(suffix='-Image'); t.write(b.replace(b'mediatek,aus789-musb', b'mediatek,mt6789-musb')); t.flush()
S = tempfile.mktemp(suffix='-mon')
q = subprocess.Popen(['qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76', '-smp', '4', '-m', '4G',
    '-display', 'none', '-serial', 'pty', '-monitor', f'unix:{S},server,nowait', '-no-reboot', '-nic', 'none', '-kernel', t.name,
    '-device', 'loader,addr=0x9001001f,data=4,data-len=1'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
e = {}
def sende(n, *bef):
    r = subprocess.run([sys.executable, '-I', '../werkzeuge/seriell.py', '20', *bef], env=env, capture_output=True, text=True)
    e[n] = r.stdout if r.returncode == 0 else 'ABGERISSEN ' + r.stdout + r.stderr
def phy():
    m = socket.socket(socket.AF_UNIX); m.connect(S); m.settimeout(2); time.sleep(.2); m.recv(4096)
    m.sendall(b'xp /1wx 0x90006368\n'); time.sleep(.3); r = m.recv(4096).decode(); m.close()
    v = int(re.findall(r'90006368: (0x[0-9a-f]+)', r)[0], 16); return v >> 18 & 1, v >> 3 & 1   # FORCE_SUSPENDM, RG_SUSPENDM
def schlaf(n):
    p = [phy()]
    # Die Endmarke geht im Schlaf verloren, deshalb nur kurz darauf warten
    los = subprocess.Popen([sys.executable, '-I', '../werkzeuge/seriell.py', '8', 'echo 6 >/sys/module/yunluo_wecker/parameters/sekunden; echo freeze >/sys/power/state; echo "rc=$?"'],
        env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    time.sleep(5); p.append(phy()); e[n] = los.communicate()[0]; p.append(phy()); return p
try:
    env = dict(os.environ, PORT=re.search(r'/dev/pts/\d+', q.stdout.readline()).group()); time.sleep(10)
    sende('start', 'export TESTLAUF=1', 'dmesg -n 1', 'insmod /lib/modules/pwrap-test.ko; insmod /lib/modules/i2c-sy6970-test.ko', 'insmod /lib/modules/yunluo-wecker.ko 2>/dev/null; ls /sys/module/yunluo_wecker/parameters',
        'insmod /lib/modules/schlafmess.ko attrappe=1; echo "mess=$?"',
        'd=$(ls -d /sys/bus/platform/devices/musb-hdrc*); d=${d##*/}; cd /sys/kernel/config/usb_gadget; mkdir g2; cd g2; echo 0x1d6b >idVendor; mkdir -p configs/c.1 functions/acm.7; ln -s functions/acm.7 configs/c.1/; echo $d >UDC; cd /',
        'echo "rolle=$(cat /sys/class/usb_role/*/role)"')
    aus = schlaf('aus')
    sende('stufe', 'echo a >/sys/module/yunluo_sleep/parameters/stages; echo "stufen=$(cat /sys/module/yunluo_sleep/parameters/stages)"')
    geraet = schlaf('geraet')
    sende('mess', 'P=/sys/module/schlafmess/parameters; cat $P/runden; grep -c . $P/kurz $P/danach $P/jetzt; cat $P/sperren; cat $P/pmic | head -3; cat $P/strom')
    sende('ohne', 'for r in /sys/class/usb_role/*/role; do echo none >$r; done; echo "rolle=$(cat /sys/class/usb_role/*/role)"')
    keine = schlaf('keine')
    sende('zurueck', 'for r in /sys/class/usb_role/*/role; do echo device >$r; done; echo "rolle=$(cat /sys/class/usb_role/*/role)"'); da = phy()
    sende('ende', 'rmmod schlafmess; echo "weg=$?"; cat /sys/power/suspend_stats/success; dmesg | grep -E "musb|phy|Oops|BUG|WARNING|Call trace|unbalanced|PM: "')
finally:
    q.terminate(); q.wait(); t.close()
    if os.path.exists(S): os.unlink(S)
open('../logs/qemu-schlaf-usb.log', 'w').write('\n'.join(f'######## {n}\n{x}' for n, x in e.items()) + f'\nPHY {aus} {geraet} {keine} {da}\n')
A = (1, 0)   # schlaeft
pruef = {
    'Schlafmess-Modul laedt': re.search(r'^mess=0', e['start'], re.M) is not None,
    'Ohne Stufe a: PHY bleibt im Schlaf wach': 'rc=0' in e['aus'] and A not in aus and 'stufen=a' in e['stufe'],
    'Als Geraet: PHY wach, im Schlaf aus, danach wach': 'rc=0' in e['geraet'] and geraet[0] != A and geraet[1] == A and geraet[2] != A,
    'Ohne Rolle: PHY bleibt aus': 'rolle=none' in e['ohne'] and 'rc=0' in e['keine'] and keine == [A, A, A],
    'Danach als Geraet wieder wach': 'rolle=device' in e['zurueck'] and da != A,
    'Messung kurz vor und nach dem Schlaf da': re.search(r'^runden [1-9]', e['mess'], re.M) is not None and re.search(r'kurz:\d\d', e['mess']) is not None,
    'Modul geht weg, drei Schlafphasen': 'weg=0' in e['ende'] and re.search(r'^3$', e['ende'], re.M) is not None,
    'kein Oops/BUG/WARNING': not re.search(r'^\[ *[\d.]+\].*(Oops|BUG|WARNING|Call trace|unbalanced)', e['ende'], re.M),
}
for k, v in pruef.items(): print(('ok    ' if v else 'FEHLT ') + k)
print('SCHLAF-USB-TEST', 'BESTANDEN' if all(pruef.values()) else 'FEHLGESCHLAGEN'); sys.exit(not all(pruef.values()))
