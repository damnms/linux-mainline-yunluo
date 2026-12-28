#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""recovery-echt-test.py VENDOR_BOOT [FALL...]: das echte Recovery aus android/recovery/bauen.sh in QEMU, mit seinen SELinux-Regeln und UFS.
Der Weg dorthin ist die echte Vorstufe. Es fehlen die Treiber des Tablets: Bild ueber virtio-gpu, USB ueber dummy_hcd, Akku und Panel gespielt. Kernel: bau/out-qemu-recovery (bau/qemu-recovery.config).
Geprueft: Start, Bild, Neustart ins System; adb sideload bis zur Anmeldung am USB; ein Update und das Installations-ZIP (kleine Abbilder,
Testschluessel aus dem Quellbaum) mit dem echten update_engine_sideload, dessen Weigerungen; "Format data". Danach sind alle Partitionen gleich, die es nicht angeht.
LINEAGE=ORDNER wie in android-start.sh."""
import hashlib, importlib.util, os, re, shutil, socket, struct, subprocess, sys, threading, time, zipfile
from concurrent.futures import ThreadPoolExecutor
hier = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; W = os.path.dirname(hier); M = 1 << 20
os.environ['TMPDIR'] = f'{W}/tmp'; os.makedirs(f'{W}/tmp', exist_ok=True); L = os.environ.setdefault('LINEAGE', os.path.abspath(f'{W}/../lineage')); os.environ['PATH'] += ':/usr/sbin'
d = f'{hier}/recovery-echt'; os.makedirs(d, exist_ok=True); H = f'{L}/out-mainline/host/linux-x86'; os.environ['LD_LIBRARY_PATH'] = f'{H}/lib64'; os.environ['SCHLUESSEL'] = S = f'{L}/build/make/target/product/security/testkey'
def lauf(*a, **k):
    r = subprocess.run(a, capture_output=True, **k)
    if r.returncode: sys.exit(f'{a[0]}: {(r.stdout + r.stderr)[-1500:]}')
    return r.stdout
spec = importlib.util.spec_from_file_location('v', f'{hier}/vorstufe-test.py'); alt = os.getcwd(); v = importlib.util.module_from_spec(spec); arg, sys.argv = sys.argv, sys.argv[:1]; spec.loader.exec_module(v); sys.argv = arg; v.d = d; v.BAU = f'{W}/bau/out-qemu-recovery'
FIRMWARE = re.search(r'^firmware="(.*)"$', open(f'{W}/android/installation/bauen.sh').read(), re.M)[1].split(); SUPER = 9126805504
def paket():
    """Kleines System, Update, Installations-ZIP und das Archiv des Recovery mit Testschluessel und Pruefskript"""
    p = f'{d}/paket'; shutil.rmtree(p, ignore_errors=True); os.makedirs(f'{p}/rel'); prop = {'ro.build.date.utc': '1800000000', 'ro.build.version.sdk': '37', 'ro.build.version.security_patch': '2026-12-01',
        'ro.build.version.incremental': 'test', 'ro.system.build.fingerprint': 'Xiaomi/lineage_yunluo_mainline/yunluo_mainline:17/TEST/test:user/release-keys', 'ro.lineage.build.version': '24.0'}
    for n in ('system', 'system_ext', 'product', 'vendor'):
        w = f'{p}/{n}'; os.makedirs(f'{w}/system'); open(f'{w}/system/build.prop', 'w').write(''.join(f'{a}={b}\n' for a, b in prop.items())); open(f'{w}/fuellung', 'wb').write(os.urandom(M))
        lauf('mke2fs', '-q', '-t', 'ext4', '-b', '4096', '-d', w, f'{p}/{n}.img', '8M'); shutil.rmtree(w)
    os.makedirs(f'{p}/s'); [os.rename(f'{p}/{n}.img', f'{p}/s/{n}.img') for n in ('system', 'system_ext', 'product', 'vendor')]
    for n in FIRMWARE: open(f'{p}/rel/{n}.img', 'wb').write(os.urandom(360448 if n == 'preloader_raw' else 65536))
    # Ein kleines Startbild, das Recovery kommt wie am Tablet dahinter
    boot = f'{p}/boot_b.img'; k, r = os.urandom(65536), os.urandom(65536); open(boot, 'wb').write((b'ANDROID!' + struct.pack('<IIIIIIIII', len(k), len(r), 0, 1584, 0, 0, 0, 0, 4)).ljust(4096, b'\0') + k + r)
    lauf('python3', f'{L}/external/avb/avbtool.py', 'add_hash_footer', '--image', boot, '--partition_name', 'boot', '--partition_size', str(64 * M), '--algorithm', 'NONE', '--salt', '00')
    lauf(f'{W}/android/recovery/bauen.sh', arg[1], '/dev/null', boot, env=os.environ | {'OHNE_TREIBER': 'ja', 'ARCHIV': f'{p}/teil'})
    with ThreadPoolExecutor(2) as e:
        a = e.submit(lauf, f'{W}/android/ota/bauen.sh', f'{p}/s', boot, f'{p}/ota.zip'); b = e.submit(lauf, f'{W}/android/installation/bauen.sh', f'{p}/s', boot, f'{p}/rel', f'{p}/inst.zip', env=os.environ | {'STAND': 'Test'}); a.result(); b.result()
    # Dasselbe ZIP verlangt einmal mehr Platz, als neben dem alten System da ist, aber nicht mehr, als super hat
    with zipfile.ZipFile(f'{p}/inst.zip') as q, zipfile.ZipFile(f'{p}/platz-roh.zip', 'w') as z:
        for x in q.infolist(): b = q.read(x); z.writestr(x, re.sub(rb'(?m)^PLATZ=.*$', b'PLATZ=%d' % (SUPER - 16 * M), b) if x.filename == 'yunluo/stand' else b, x.compress_type)
    lauf('java', f'-Djava.library.path={H}/lib64', '-jar', f'{H}/framework/signapk.jar', '-w', S + '.x509.pem', S + '.pk8', f'{p}/platz-roh.zip', f'{p}/platz.zip')
    r = f'{p}/r'; os.makedirs(r); teil = open(f'{p}/teil', 'rb').read()[4096:]; lauf('sh', '-c', 'xz -dc | cpio -idm --quiet --no-absolute-filenames', input=teil, cwd=r)
    with zipfile.ZipFile(f'{r}/system/etc/security/otacerts.zip', 'w') as z: z.write(S + '.x509.pem', 'testkey.x509.pem')
    open(f'{r}/system/etc/init/test.rc', 'w').write('on property:init.svc.recovery=running\n    start yunluo-test\n\nservice yunluo-test /system/bin/sh /yunluo/test.sh\n    seclabel u:r:recovery:s0\n    user root\n    oneshot\n    setenv YUNLUO_SYS /yunluo/sys\n    setenv YUNLUO_PROC /yunluo/proc\n')
    os.chmod(f'{r}/system/etc/init/test.rc', 0o644)
    os.makedirs(f'{r}/yunluo/sys/class/power_supply/yunluo-battery'); open(f'{r}/yunluo/sys/class/power_supply/yunluo-battery/capacity', 'w').write('80\n')
    x = f'{r}/yunluo/proc/device-tree'; os.makedirs(f'{x}/chosen'); open(f'{x}/chosen/bootargs', 'w').write('x'); os.makedirs(f'{x}/soc/dsi@14013000/panel@0'); open(f'{x}/soc/dsi@14013000/panel@0/compatible', 'w').write('xiaomi,yunluo-nt36523-36\0'); open(f'{r}/yunluo/proc/meminfo', 'w').write('MemTotal:        3900000 kB\n')
    # super wie nach dem Installieren: Slot B belegt
    a = ['--metadata-size', '65536', '--metadata-slots', '3', '--super-name', 'super', '--virtual-ab', '--device', f'super:{SUPER}', '--group', 'main_a:4290772992', '--group', 'main_b:4290772992', '--sparse', '--output', f'{p}/super.sparse']
    for n in ('system', 'system_ext', 'product', 'vendor'): a += ['--partition', f'{n}_b:readonly:{8 * M}:main_b', '--image', f'{n}_b={p}/s/{n}.img', '--partition', f'{n}_a:readonly:0:main_a']
    lauf(f'{H}/bin/lpmake', *a); lauf(f'{H}/bin/simg2img', f'{p}/super.sparse', f'{p}/super.img'); return p
TEST = '''exec >/dev/kmsg 2>&1; T() { echo "TEST $*"; }
sleep 8
T "Slot $(getprop ro.boot.slot_suffix) Geraet $(getprop ro.product.device) USB $(getprop sys.usb.controller) $(getprop sys.usb.state) $(cat /sys/class/udc/*/state)"
T "Dienste $(getprop | grep -E 'init.svc.(recovery|servicemanager|vendor|yunluo-watchdog)' | tr -d '\\n')"; T "ENFORCE $(cat /sys/fs/selinux/enforce)"
for n in misc super boot_a userdata tee_a nvdata; do T "NAME $(ls -lZ $(readlink -f /dev/block/by-name/$n) | tr -s ' ') $n nur lesen $(blockdev --getro /dev/block/by-name/$n)"; done
T "LAUFWERKE $(ls /sys/block | grep ^sd | tr '\\n' ' ')"; T "WATCHDOG $(cat /sys/class/watchdog/watchdog0/state)"; T bereit
'''
ZIP = 'stop recovery; cp /yunluo/x.zip /tmp/x.zip; (while ! grep -q time_total: /tmp/recovery.log; do sleep 1; done; sleep 4; T Frage) & /system/bin/recovery --show_text --update_package=/tmp/x.zip; sleep 60\n'
# Das Skript im Installations-ZIP muss vor dem ersten Schreiben aufhoeren
NEIN = r'''cd /tmp; Z=/yunluo/x.zip; unzip -o -q -p $Z META-INF/com/google/android/update-binary >/tmp/ub; cp -r /yunluo /tmp/y
nein() { T "NEIN $1: $(sh /tmp/ub 3 1 $Z 2>&1 | sed -n 's/^ui_print STOPPED: //p')"; }
nein Daten; echo 29 >/tmp/y/sys/class/power_supply/yunluo-battery/capacity; YUNLUO_SYS=/tmp/y/sys; nein Akku; YUNLUO_SYS=/yunluo/sys
export YUNLUO_RECOVERY=/tmp/y; echo x | dd of=/tmp/y/preloader_raw_a bs=1 seek=300000 conv=notrunc 2>/dev/null; nein Preloader; rm /tmp/y/preloader_raw_a; nein "Preloader fehlt"; YUNLUO_RECOVERY=/yunluo
echo anderes >/tmp/y/proc/device-tree/soc/dsi@14013000/panel@0/compatible; YUNLUO_PROC=/tmp/y/proc; nein Panel; setprop sys.powerctl reboot
'''
# Zu wenig Platz in super: Das ZIP traegt das alte System aus. Beim ersten Mal schreibt danach niemand, und das Tablet geht hart aus
PLATZ = r'''cd /tmp; Z=/yunluo/x.zip; unzip -o -q -p $Z META-INF/com/google/android/update-binary >/tmp/ub
x=$(YUNLUO_ENGINE=/system/bin/false sh /tmp/ub 3 1 $Z 2>&1 | grep '^ui_print .'); echo "$x" | sed 's/^/TEST ZIP /'
case $x in *Removing*) T Aus; sleep 60 ;; esac
''' + ZIP
# Nach einem Update fragt das Recovery, ob es neu starten soll, um noch etwas zu installieren: Das beantwortet die Eingabetaste mit Nein, die zweite startet neu
# Auftrag in misc, was der Test im Recovery tut. "Installation" laeuft auf dem Speicher, den "Daten" geleert hat
FAELLE = {'Menue': (b'', 'sleep 3; T fertig; sleep 5; T "MENUE $(getprop init.svc.recovery)"; setprop sys.powerctl reboot\n'),
    'Sideload': (b'--sideload\n', 'T fertig; sleep 2; setprop sys.powerctl reboot\n'), 'Update': (b'', ZIP.replace('time_total:', '"UnmapAllPartitions done"')), 'Daten': (b'', 'stop recovery; /system/bin/recovery --wipe_data; sleep 60\n'), 'Installation': (b'', ZIP), 'Abgelehnt': (b'', NEIN), 'Platz': (b'', PLATZ)}
def archiv(n):
    p = f'{d}/paket'; k = f'{d}/{n}'; shutil.rmtree(k, ignore_errors=True); shutil.copytree(f'{p}/r', f'{k}/r', symlinks=True)
    open(f'{k}/r/yunluo/test.sh', 'w').write(TEST + FAELLE[n][1])
    if n in ('Update', 'Installation', 'Abgelehnt', 'Platz'): shutil.copy(f'{p}/{dict(Update="ota", Platz="platz").get(n, "inst")}.zip', f'{k}/r/yunluo/x.zip')
    a = lauf('sh', '-c', 'find . | LC_ALL=C sort | cpio -o -H newc --owner 0:0 --quiet | xz -1 --check=crc32', cwd=f'{k}/r'); shutil.rmtree(k)
    teil = f'yunluo-recovery 1 {len(a)} {hashlib.sha256(a).hexdigest()}'.encode().ljust(4096, b'\0') + a; assert len(teil) <= 32 * M; return b'\0' * (32 * M) + teil
def fall(n, lu=None):
    p = f'{d}/paket'; misc = b'boot-recovery'.ljust(64, b'\0') + b'recovery\n' + FAELLE[n][0]
    if lu:
        with open(lu[2], 'r+b') as f:
            for x, b in (('misc', misc), ('boot_b', archiv(n))): f.seek(v.teile(lu[2])[x][0]); f.write(b)
    else:
        inhalt = {x: os.urandom(65536) for x in v.NAMEN if x not in ('misc', 'super')} | {'misc': misc, 'boot_b': archiv(n), 'metadata': LEER if n == 'Platz' else META, 'userdata': bytes(64 * M) if n == 'Platz' else os.urandom(64 * M)}
        lu = v.ufs_bauen(n, b'yunluo 1\n', {'misc': 4, 'metadata': 16, 'userdata': 512, 'super': SUPER // M, 'boot_a': 64, 'boot_b': 64}, inhalt); a = v.teile(lu[2])['super'][0]; assert a % M == 0
        lauf('dd', f'if={p}/super.img', f'of={lu[2]}', 'bs=1M', f'seek={a // M}', 'conv=notrunc,sparse')
        for i in (0, 1):
            with open(lu[i], 'r+b') as f: f.write(b'UFS_BOOT'.ljust(4096, b'\0') + open(f'{p}/rel/preloader_raw.img', 'rb').read())
    vorher = stand(lu); init = v.initrd(n, {'init': open(f'{W}/android/vorstufe/init').read()}); b = open(init, 'rb').read(); b = b[:b.rindex(b'yunluo.speicher')]
    bc = ('yunluo.speicher = "intern"\nandroidboot.hardware = "mt6789"\nandroidboot.boot_devices = "4010000000.pcie"\nandroidboot.slot_suffix = "_b"\nandroidboot.verifiedbootstate = "orange"\n').encode() + b'\0'; bc += b'\0' * (-(len(b) + len(bc) + 20) % 4)
    open(init, 'wb').write(b + bc + struct.pack('<II', len(bc), sum(bc) & 0xffffffff) + b'#BOOTCONFIG\n')
    log = starte(n, lu, init) + (starte(n, lu, init) if n == 'Platz' else ''); return {n: (log, vorher, stand(lu))} | (fall('Installation', lu) if n == 'Daten' else {})
def stand(lu):
    """Pruefsumme jeder Partition, ohne super; von misc der Inhalt"""
    z = {}
    with open(lu[2], 'rb') as f:
        for n, (a, g) in v.teile(lu[2]).items():
            if n == 'super': continue
            f.seek(a); b = f.read(g); z[n] = b if n in ('misc', 'metadata') or n[:-2] in FIRMWARE + ['boot'] else hashlib.sha256(b).hexdigest() + (' leer' if not any(b[:64 * M]) else '')
    return z | {f'LUN {i}': hashlib.sha256(open(lu[i], 'rb').read()).hexdigest() for i in (0, 1)}
def starte(n, lu, init):
    s = f'{d}/{n}.mon'; a = ['-device', 'ufs,serial=test,id=ufs0']; [os.unlink(x) for x in (s,) if os.path.exists(x)]
    for i, f in enumerate(lu): a += ['-drive', f'if=none,id=lu{i},file={f},format=raw,discard=unmap', '-device', f'ufs-lu,drive=lu{i},lun={i}']
    q = subprocess.Popen(['qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76', '-smp', '4', '-m', '4G', '-display', 'none', '-serial', 'stdio', '-monitor', f'unix:{os.path.relpath(s)},server,nowait', '-no-reboot', '-nic', 'none',
        '-device', 'virtio-gpu-pci,xres=1200,yres=2000', '-device', 'virtio-keyboard-pci', '-device', 'i6300esb', *a, '-kernel', f'{v.BAU}/arch/arm64/boot/Image', '-initrd', init, '-dtb', f'{d}/geraet_b.dtb',
        '-append', 'console=ttyAMA0 bootconfig scsi_mod.scan=manual ufshcd_core.write_lun=2 panic=1 log_buf_len=8M printk.devkmsg=on loglevel=7'], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    uhr = threading.Timer(170, q.kill); uhr.start(); log = ''; mit = open(f'{d}/{n}.log', 'w', buffering=1)
    def monitor(*zeilen):
        with socket.socket(socket.AF_UNIX) as m: m.connect(os.path.relpath(s)); [(m.sendall(z.encode() + b'\n'), time.sleep(1)) for z in zeilen]
    for z in q.stdout:
        z = z.decode(errors='replace').replace('\r', ''); log += z; mit.write(z)
        try:
            if 'TEST fertig' in z: monitor(f'screendump {d}/{n}.ppm', 'sendkey down', 'sendkey down', f'screendump {d}/{n}-2.ppm')
            if 'TEST Aus' in z: monitor('quit')
            if 'TEST Frage' in z: monitor(f'screendump {d}/{n}.ppm', 'sendkey ret', '', '', 'sendkey ret')   # Nein, dann Neustart ins System
        except OSError: pass   # QEMU ist schon fertig
    q.wait(); uhr.cancel(); log += f'\nQEMU {q.returncode}\n'; open(f'{d}/{n}.log', 'w').write(log); return log
if __name__ == '__main__':
    nur = arg[2:] or ['Update', 'Daten', 'Abgelehnt', 'Platz', 'Menue', 'Sideload']; v.vorbereiten(); t = f'{d}/geraet_b.dtb'
    x = open(f'{d}/geraet.dts').read(); lauf('dtc', '-q', '-I', 'dts', '-O', 'dtb', '-o', t, '-', input=f'{x}\n/ {{ firmware {{ android {{ compatible = "android,firmware"; slot_suffix = "_b"; recovery = "1"; }}; }}; }};\n'.encode())
    if not os.environ.get('PAKET_BLEIBT'): paket()
    os.makedirs(f'{d}/m/vold/metadata_encryption/key', exist_ok=True); open(f'{d}/m/vold/metadata_encryption/key/encrypted_key', 'w').write('x'); lauf('mke2fs', '-q', '-F', '-t', 'ext4', '-b', '4096', '-d', f'{d}/m', f'{d}/m.img', '16M'); META = open(f'{d}/m.img', 'rb').read(); lauf('mke2fs', '-q', '-F', '-t', 'ext4', '-b', '4096', f'{d}/m.img', '16M'); LEER = open(f'{d}/m.img', 'rb').read()
    erg = {}; rel = {n: open(f'{d}/paket/rel/{n}.img', 'rb').read() for n in FIRMWARE}; boot = open(f'{d}/paket/boot_b.img', 'rb').read()
    with ThreadPoolExecutor(3) as e: [erg.update(x) for x in e.map(fall, nur)]
    for n, (log, vorher, nachher) in erg.items():
        soll = lambda was, gut, text='': v.soll(n, was, gut, text); anders = {p for p in vorher if vorher[p] != nachher[p]} - {'misc'}; m = nachher['misc']; ab = m[2048:2080]; slot_a = ab[12] & 15 == 15 and ab[14] & 15 < 15
        soll('Recovery bereit, SELinux setzt durch', 'TEST bereit' in log and 'TEST ENFORCE 1' in log, log[-800:]); soll('Dienst bedient den Watchdog', 'TEST WATCHDOG active' in log, re.findall('TEST WATCHDOG.*', log))
        soll('USB bereit, der Wunsch kommt an', re.search(f'TEST Slot _b Geraet yunluo_mainline USB dummy_udc.0 {"sideload" if n == "Sideload" else "adb"} configured', log), re.findall('TEST Slot.*', log))
        soll('nur LUN 2 da, geraeteeigene Partitionen gesperrt', 'TEST LAUFWERKE sda \n' in log and [x[-1] for x in re.findall('TEST NAME .*', log)] == list('001011') * (1 + (n == 'Platz')), re.findall('TEST (?:LAUF|NAME).*', log))
        soll('sauber beendet, Merker und Nachricht weg', 'QEMU 0' in log and not any(m[M + 512:M + 1024]) and (n in ('Menue', 'Sideload', 'Abgelehnt') or not any(m[:64])), (log[-9:], m[:32], m[M + 512:M + 530])); soll('keine Kernelwarnung', not re.search(r'WARNING: C|BUG:|Oops|CFI fail', log))
        verbot = sorted({re.sub(r'(pid|ino)=\d+ ?', '', x) for x in re.findall(r'avc: .*permissive=0', log)} ); soll('keine neuen Verbote', all('comm="ueventd" capability=23' in x for x in verbot), '\n'.join(verbot[:9]))
        if n == 'Abgelehnt':
            x = re.findall(r'TEST NEIN (.*)', log); soll('hoert jedes Mal vorher auf', x == ['Daten: the tablet still has the data of another system', 'Akku: the battery is below 30 %'] + [f'Preloader{y}: the tablet has another preloader, this recovery cannot write it' for y in ('', ' fehlt')] + ['Panel: this tablet has a display panel that is not known'], x)
        if n in ('Menue', 'Sideload', 'Abgelehnt'): soll('nichts geaendert', not anders, anders); soll('A/B-Zustand bleibt', ab == vorher['misc'][2048:2080])
        if n == 'Menue': soll('Tasten bewegen die Auswahl', open(f'{d}/{n}.ppm', 'rb').read() != open(f'{d}/{n}-2.ppm', 'rb').read())
        if n == 'Update': soll('nur Startbild A und metadata geaendert', anders <= {'boot_a', 'metadata'}, anders); soll('Startbild mit Recovery in Slot A, Slot A startet', nachher['boot_a'] == boot and slot_a, ab)
        if n == 'Daten': soll('metadata neu, userdata leer (Android formatiert es beim ersten Start), sonst nichts geaendert', anders == {'metadata', 'userdata'} and nachher['userdata'].endswith(' leer') and nachher['metadata'][1080:1082] == b'\x53\xef' and b'encrypted_key' not in nachher['metadata'], anders); soll('A/B-Zustand bleibt', ab == vorher['misc'][2048:2080])
        if n == 'Platz':
            x = re.findall(r'TEST ZIP ui_print (.*)', log); soll('macht Platz, danach fehlt das Schreiben', any('Removing the old one in slot B' in y or 'Removing the old one in slot b' in y for y in x) and any('the system could not be written' in y for y in x), x)
            soll('nach dem harten Ausschalten startet wieder das Recovery', log.count('TEST bereit') == 2, log[-800:]); soll('beim zweiten Mal ist der Platz da', sum('Removing' in y for y in x) == 1, x)
        if n in ('Installation', 'Platz'):
            gleich = [x + s for x in FIRMWARE if x != 'preloader_raw' for s in ('_a', '_b') if nachher[x + s][:len(rel[x])] != rel[x]]; soll('Firmware in beiden Slots', not gleich, gleich); soll('Startbild mit Recovery in Slot A, Slot A startet', nachher['boot_a'] == boot and slot_a, ab)
            soll('sonst nichts geaendert, auch der Preloader nicht', anders <= {'boot_a', 'metadata'} | {x + s for x in FIRMWARE for s in ('_a', '_b')}, anders)
    print('RECOVERY-ECHT-TEST', 'FEHLGESCHLAGEN' if v.schlecht else 'BESTANDEN'); sys.exit(bool(v.schlecht))
