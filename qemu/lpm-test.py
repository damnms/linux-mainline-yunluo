#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""lpm-test.py YUNLUO.dtb: mtk-lpm und die Schlafzustaende in QEMU. Ein kleiner Geraetebaum aus `virt` bekommt den Knoten der Firmware und die
Zustaende aus mt6789.dtsi, die Schalter der Stufen c, d und e entscheiden, welche davon gelten. QEMU nimmt SMC an (virtualization=on), kennt die MediaTek-Aufrufe aber nicht: Der Treiber muss das aushalten."""
import os, re, subprocess, sys, tempfile, time
os.environ['TMPDIR'] = tempfile.tempdir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tmp'); os.makedirs(tempfile.tempdir, exist_ok=True)
yunluo = os.path.abspath(sys.argv[1])
os.chdir(os.path.dirname(os.path.abspath(__file__)))
M = ['qemu-system-aarch64', '-machine', 'virt,gic-version=3,virtualization=on', '-cpu', 'cortex-a57', '-smp', '4', '-m', '4G', '-display', 'none', '-nic', 'none']
ablage = tempfile.TemporaryDirectory(); d = ablage.name
subprocess.run([*M[:2], M[2] + f',dumpdtb={d}/v.dtb', *M[3:]], check=True, capture_output=True)
v = subprocess.run(['dtc', '-q', '-I', 'dtb', '-O', 'dts', f'{d}/v.dtb'], capture_output=True, text=True, check=True).stdout
y = subprocess.run(['dtc', '-q', '-I', 'dtb', '-O', 'dts', yunluo], capture_output=True, text=True, check=True).stdout
def block(t, kopf):
    i = t.index(kopf); n = 0
    for k in range(t.index('{', i), len(t)):
        n += {'{': 1, '}': -1}.get(t[k], 0)
        if n == 0: return t[i:k+2]
idle = block(y, 'idle-states {'); fw = block(y, 'low-power {')
cpu0 = re.search(r'cpu-idle-states = <[^>]*>;', block(y, 'cpu@0 {'))[0]
# QEMU nimmt cpu-off an, bildet das Abschalten der CPU aber nicht nach und haengt. Die tieferen Zustaende lehnt es ab, wie TF-A.
cpu0 = re.sub(r'<\S+ ', '<', cpu0, count=1)
assert 'linux,dummy-virt' in v   # sonst nimmt der Kernel die eingebaute DTB
v = v.replace('"linux,dummy-virt"', '"test,lpm"')
v = re.sub(r'(\tcpu@\d+ \{)', lambda m: m[1] + '\n\t\t\t' + cpu0, v)
# Kennungen von QEMU und yunluo duerfen sich nicht ueberschneiden
hoch = lambda s: re.sub(r'(phandle = |cpu-idle-states = )<([^>]*)>', lambda m: m[1] + '<' + ' '.join(hex(int(x, 16) + 0x1000) for x in m[2].split()) + '>', s)
v = v.replace(cpu0, hoch(cpu0)); c = block(v, '\tcpus {'); i = v.index(c) + c.rindex('};'); v = v[:i] + '\t' + hoch(idle) + '\n\t' + v[i:]
i = v.rindex('};'); v = v[:i] + '\tfirmware {\n\t\t' + fw + '\n\t};\n' + v[i:]
open(f'{d}/t.dts', 'w').write(v); subprocess.run(['dtc', '-q', '-I', 'dts', '-O', 'dtb', '-o', f'{d}/t.dtb', f'{d}/t.dts'], check=True)
q = subprocess.Popen([*M, '-serial', 'pty', '-monitor', 'none', '-no-reboot', '-kernel', '../bau/out-qemu/arch/arm64/boot/Image', '-dtb', f'{d}/t.dtb', '-append', os.environ.get('KZ', 'yunluo_sleep.stages=c')],
    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
try:
    env = dict(os.environ, PORT=re.search(r'/dev/pts/\d+', q.stdout.readline()).group()); time.sleep(12)
    ZEIG = lambda n: f'for s in /sys/devices/system/cpu/cpu[03]/cpuidle/state*; do echo "{n} $(cat $s/name) aus=$(cat $s/disable) $(cat $s/latency) $(cat $s/s2idle/usage 2>/dev/null)"; done'
    P = '/sys/module/yunluo_sleep/parameters/stages'
    SCHLAF = 'echo 0 >/sys/class/rtc/rtc0/wakealarm; echo +4 >/sys/class/rtc/rtc0/wakealarm; echo freeze >/sys/power/state; echo "rc=$?"'
    # Im Schlaf gehen Zeichen verloren: im Hintergrund schlafen, Ausgabe danach abholen
    def sende(*bef, danach=None):
        r = subprocess.run([sys.executable, '-I', '../werkzeuge/seriell.py', '30', *bef, *([f'(sleep 3; {SCHLAF}; {danach}) >/run/aus 2>&1 &'] if danach else [])], env=env, capture_output=True, text=True)
        if not danach: return r.stdout + r.stderr
        time.sleep(12); return r.stdout + r.stderr + sende('cat /run/aus')
    e = sende('dmesg -n 1', 'echo "start=$(cat /sys/module/yunluo_sleep/parameters/stages)"', 'grep -c mtk-spm /proc/interrupts', ZEIG('start'),
        'echo "qos=$(od -An -t d4 -N4 /dev/cpu_dma_latency)"', f'echo xyz >{P}; echo "falsch=$?"', danach=ZEIG('schlafc'))
    e += sende(f'echo cde >{P}; echo "an=$? $(cat {P})"', 'grep mtk-spm /proc/interrupts', ZEIG('alle'), danach=ZEIG('schlafd'))
    e += sende(f'echo >{P}; echo "leer=$? $(cat {P})"', ZEIG('leer'), danach=ZEIG('schlafleer'))
    e += sende('cat /sys/devices/system/cpu/cpuidle/current_driver', 'dmesg | grep -iE "lpm|low-power|yunluo-sleep|cpuidle|Machine model|psci|Oops|BUG|WARNING|Internal"')
finally:
    q.terminate(); q.wait()
open('../logs/qemu-lpm.log', 'w').write(e)
def z(n): return [(a, int(b), int(c), int(d or 0)) for a, b, c, d in re.findall(rf'^{n} (\S+) aus=(\d) (\d+) ?(\d*)', e, re.M)]
TIEF = {'cluster-mcusys': 'c', 'cluster-mem': 'e', 'cluster-pll': 'e', 'cluster-bus': 'e', 'cluster-suspend': 'd'}
def nur(n, stufen): return len(z(n)) > 12 and all((a == 0) == (TIEF.get(s, stufen[:1]) in stufen or s not in TIEF) for s, a, *_ in z(n))
def schlief(n, vor): return {s for (s, _, _, u), (_, _, _, v) in zip(z(n), z(vor)) if u > v}
L = {s: l for s, _, l, _ in z('start')}
pruef = {
    'Befehlszeile: nur Stufe c an, Firmware noch nicht angesprochen': 'start=c' in e and nur('start', 'c') and re.search(r'^0$', e, re.M) is not None,
    'Leerlauf auf 10 ms begrenzt': re.search(r'^qos=\s*10000', e, re.M) is not None,
    'Unbekannte Stufe abgelehnt': re.search(r'^falsch=[1-9]', e, re.M) is not None,
    'Schlaf mit Stufe c waehlt cluster-mcusys': schlief('schlafc', 'start') == {'cluster-mcusys'},
    'Umschalten im Betrieb: alle an, SPM-Interrupt angemeldet': 'an=0 cde' in e and nur('alle', 'cde') and re.search(r'^\s*\d+:.*mtk-spm', e, re.M) is not None,
    'unbekannter Firmware-Aufruf gibt nur eine Warnung': 'refuses the SPM interrupt' in e,
    'cluster-suspend hat die groesste Verzoegerung, nur er liegt ueber 10 ms': L.get('cluster-suspend') == 20000 and all(l < 10000 for s, l in L.items() if s != 'cluster-suspend'),
    'Schlaf mit allen Stufen waehlt cluster-suspend': schlief('schlafd', 'alle') == {'cluster-suspend'},
    'Alles wieder aus, Schlaf ohne tiefe Zustaende': re.search(r'^leer=0 *$', e, re.M) is not None and nur('leer', '') and not schlief('schlafleer', 'leer') & set(TIEF),
    'Schlaf wacht dreimal wieder auf': len(re.findall(r'^rc=0', e, re.M)) == 3,
    'kein Oops/BUG/WARNING': not re.search(r'^\[ *[\d.]+\].*(Oops|BUG|WARNING|Internal error)', e, re.M),
}
for k, w in pruef.items(): print(('ok    ' if w else 'FEHLT ') + k)
print('LPM-TEST', 'BESTANDEN' if all(pruef.values()) else 'FEHLGESCHLAGEN'); sys.exit(not all(pruef.values()))
