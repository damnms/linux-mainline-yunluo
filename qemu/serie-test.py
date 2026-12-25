#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""serie-test.py [BAU]: was die Alltagsversion vom Kernel braucht, mit dem Kernel aus bau/qemu-haertung.config (BAU, Vorgabe ../bau/out-qemu).
Seriennummer: gute und kaputte Gerätebaeume des Bootloaders, sie kommt an oder fehlt, und sie steht nie im Kernel-Log.
Metadaten: das Ziel default-key mit der Zeile von Androids vold; der PC entschluesselt die Karte mit einer anderen AES-Umsetzung."""
import os, re, secrets, shutil, subprocess, sys, threading
from concurrent.futures import ThreadPoolExecutor
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
BAU = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '../bau/out-qemu')
if 'CONFIG_ARM64_EMBEDDED_DTB_SERIAL=y' not in open(f'{BAU}/.config').read(): sys.exit(f'{BAU} ist nicht mit bau/qemu-haertung.config gebaut')
os.chdir(os.path.dirname(os.path.abspath(__file__))); d = os.path.abspath('serie-test'); os.makedirs(d, exist_ok=True)
def lauf(*a, **k): return subprocess.run(a, check=True, capture_output=True, **k).stdout
Q = ['qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76', '-smp', '4', '-m', '4G', '-display', 'none', '-serial', 'stdio', '-monitor', 'none', '-no-reboot', '-nic', 'none', '-kernel', f'{BAU}/arch/arm64/boot/Image']
def start(a, ende, tippe=None):
    q = subprocess.Popen(Q + a, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT); uhr = threading.Timer(60, q.kill); uhr.start(); log = ''
    for z in q.stdout:
        z = z.decode(errors='replace').replace('\r', ''); log += z
        if tippe and 'mini: fertig' in z: threading.Timer(3, lambda: (q.stdin.write(tippe.encode()), q.stdin.flush())).start()
        if re.match(ende, z): q.kill()
    q.wait(); uhr.cancel(); return log
NR = 'TEST' + secrets.token_hex(6)
BAUM = {'gut': (f'serialno = "{NR}";', NR), 'fehlt': ('', None), 'zu lang': (f'serialno = "{NR * 3}";', None), 'fremde Zeichen': (f'serialno = "{NR[:8]} x=1";', None), 'ohne Ende': ('serialno = [41 42 43 44];', None), 'leer': ('serialno = "";', None),
    'viel Platz dahinter': (f'serialno = "{NR}";', NR), 'Baum zu gross': (f'serialno = "{NR}";', None)}
def serie(n):
    inhalt, soll = BAUM[n]; f = f'{d}/{n}'.replace(' ', '-'); t = open('virt.dts').read()
    if n != 'fehlt': i = t.rindex('};'); t = t[:i] + '\tfirmware {\n\t\tandroid {\n\t\t\tcompatible = "android,firmware";\n\t\t\t' + inhalt + '\n\t\t};\n\t};\n};\n'
    if n == 'Baum zu gross': open(f + '.voll', 'wb').write(bytes(260000)); t = t.replace('\tfirmware {', f'\tvoll {{ inhalt = /incbin/("{f}.voll"); }};\n\tfirmware {{')
    open(f + '.dts', 'w').write(t)
    lauf('dtc', '-q', '-I', 'dts', '-O', 'dtb', *(['-p', '300000'] if n == 'viel Platz dahinter' else []), '-o', f + '.dtb', f + '.dts')
    log = start(['-dtb', f + '.dtb'], 'SERIE-ENDE', 'X=$(cat /proc/device-tree/firmware/android/serialno 2>/dev/null | tr -d "\\0"); C=$(tr -d "\\0" </proc/device-tree/firmware/android/compatible 2>/dev/null); echo; echo "SERIE=[$X] [$C]"; dmesg | grep -c "$X" | sed "s/^/IMLOG=/"; echo SERIE-"ENDE"\n')
    open(f + '.log', 'w').write(log); m = re.search(r'^SERIE=\[(.*?)\] \[(.*?)\]', log, re.M); warn = 'embedded-dtb: no serial number' in log
    gut = bool(m) and 'using the embedded one' in log and ((m[1] == soll and m[2] == 'android,firmware' and '\nIMLOG=0' in log and not warn) if soll else (m[1] == '' and warn))
    return gut, f'Seriennummer, {n}', '' if gut else log[-400:]
def metadaten(_):
    f = f'{d}/karte.img'; r = f'{d}/r'; shutil.rmtree(r, ignore_errors=True); os.makedirs(r); M = 1 << 20; k = secrets.token_bytes(64)
    with open(f, 'wb') as x: x.write(b'\xaa' * (64 * M))
    shutil.copy('../mini-linux/busybox', r); lauf('aarch64-linux-gnu-gcc', '-O2', '-static', '-s', '-Wall', '-o', f'{r}/dm-test', 'quelle/dm-test.c')
    open(f'{r}/init', 'w').write(f'''#!/busybox sh
B=/busybox; $B mount -t proc p /proc; $B mount -t sysfs s /sys; $B mount -t devtmpfs d /dev
for m in mmc_core mmc_block sdhci sdhci-uhs2 cqhci sdhci-pci; do $B insmod /lib/modules/$m.ko 2>/dev/null; done; $B sleep 2
/dm-test /dev/mmcblk0 {k.hex()}; $B sync; echo DM-ENDE; $B reboot -f
'''); os.chmod(f'{r}/init', 0o755); open(f'{d}/r.cpio', 'wb').write(lauf('sh', '-c', 'find . | cpio -o -H newc --owner 0:0 --quiet', cwd=r))
    t = open('tausch.dts').read().replace('reg = <0x00 0x48', 'reg = <0x00 0x58').replace('linux,dummy-virt', 'linux,anderes-geraet'); open(f'{d}/geraet.dts', 'w').write(t); lauf('dtc', '-q', '-I', 'dts', '-O', 'dtb', '-o', f'{d}/geraet.dtb', f'{d}/geraet.dts')
    log = start(['-dtb', f'{d}/geraet.dtb', '-initrd', f'{d}/r.cpio', '-append', 'console=ttyAMA0 panic=1', '-device', 'sdhci-pci', '-drive', f'if=none,id=sd,file={f},format=raw', '-device', 'sd-card,drive=sd'], 'nie')
    open(f'{d}/metadaten.log', 'w').write(log); roh = open(f, 'rb').read(); n = len(roh) // 4096
    def klar(b): x = Cipher(algorithms.AES(k), modes.XTS(b.to_bytes(16, 'little'))).decryptor(); return x.update(roh[b * 4096:(b + 1) * 4096]) + x.finalize()
    passt = all(klar(b) == bytes((i * 7 + b) & 255 for i in range(4096)) for b in (0, 5, n - 1)); rest = roh[4096:5 * 4096] == b'\xaa' * 16384
    gut = f'DM GUT {n} Bloecke, verwerfen geht\n' in log and passt and rest and not re.search('WARNING|BUG:|CFI fail', log)
    return gut, 'Metadaten: default-key schreibt AES-256-XTS je 4096 Byte, Nachbarbloecke unberuehrt, Verwerfen geht', '' if gut else f'passt {passt}, Rest {rest}\n{log[-500:]}'
with ThreadPoolExecutor(9) as p: erg = [p.submit(metadaten, 0)] + [p.submit(serie, n) for n in BAUM]; erg = [e.result() for e in erg]
for g, w, t in erg: print('gut   ' if g else 'FEHLER', w, t)
print('SERIENTEST', 'BESTANDEN' if all(e[0] for e in erg) else 'FEHLGESCHLAGEN'); sys.exit(not all(e[0] for e in erg))
