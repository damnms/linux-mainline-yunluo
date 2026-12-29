#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""vorstufe-test.py [BAU]: die Vorstufe (android/vorstufe) in QEMU, mit UFS-Geraet und Androids echten SELinux-Regeln, durchgesetzt.
BAU ist der Ordner mit dem Kernel aus bau/qemu-haertung.config, Vorgabe ../bau/out-qemu. Vorher werkzeuge/selinux-pruefen.py: von dort kommen
die Regeln. Ein kleines Programm spielt Androids init. Die Faelle laufen nebeneinander, siehe FAELLE.
qemu/reset-test.py benutzt die Funktionen hier."""
import json, os, re, shutil, struct, subprocess, sys, threading, zlib
from concurrent.futures import ThreadPoolExecutor
BAU = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]) else os.path.join(os.path.dirname(os.path.abspath(__file__)), '../bau/out-qemu')
os.chdir(os.path.dirname(os.path.abspath(__file__))); W = os.path.abspath('..')
d = os.path.abspath('vorstufe-test'); os.makedirs(d, exist_ok=True)
NAMEN = re.search(r"NAMEN = \((.*?)\)\.split", open('intern-test.py').read(), re.S)[1].replace("'", ' ').split(); assert len(NAMEN) == 71
CHECK = os.environ.get('LINEAGE', os.path.abspath('../../lineage')) + '/out-mainline/host/linux-x86/bin/checkpolicy'; M = 1 << 20
def lauf(*a, **k): return subprocess.run(a, check=True, capture_output=True, **k).stdout
# Fall: Inhalt von misc bei 1 MiB
FAELLE = {'normal': b'', 'zweites Mal': b'yunluo 0\n', 'viertes Mal': b'yunluo 3\n', 'misc belegt': b'etwas Fremdes', 'Update startet': b'yunluo 2\n', 'Update kaputt': b'yunluo 3\n',
    'Update kaputt in A': b'yunluo 3\n', 'Update kaputt B leer': b'yunluo 3\n', 'Slot unbekannt': b'yunluo 3\n'}
# Laufender Slot und die Eintraege von A und B in misc, danach. Vorgabe: B laeuft und war schon einmal fertig. 0x67: nach einem Update noch nie fertig
SLOTS = {'Update startet': ('_b', 0x9e, 0x67, 0x9e, 0x67), 'Update kaputt': ('_b', 0x9e, 0x5f, 0x9e, 0), 'Update kaputt in A': ('_a', 0x5f, 0x9e, 0, 0x9e),
    'Update kaputt B leer': ('_a', 0x5f, 0x0e, 0x5f, 0x0e), 'Slot unbekannt': ('', 0x9e, 0x5f, 0x9e, 0x5f)}
slots = lambda name: SLOTS.get(name, ('_b', 0x96, 0x97, 0x96, 0x97))
# Eine Testdomaene dazu, die alles darf; an den geprueften Domaenen aendert sich nichts
ZUSATZ = '''type yunluo_test, domain; permissive yunluo_test; role r types yunluo_test;
allow domain yunluo_test:fd use; allow domain yunluo_test:process sigchld; allow kernel yunluo_test:process dyntransition; allow kernel self:process setcurrent;
allow { hal_bootctl_default_exec yunluo_kernellog_exec yunluo_kernellog_data_file vendor_data_file } tmpfs:filesystem associate;
'''
def regeln():
    art = 'userdebug'
    z = open(f'{W}/logs/selinux-{art}/alles.conf').read(); z = re.sub(r'^\s*neverallow(xperm)?\b[^;]*;', '', z, flags=re.M)
    k = '#line 1 "system/sepolicy/private/roles_decl"'; assert z.count(k) == 1, art
    open(f'{d}/{art}.conf', 'w').write(z.replace(k, '\n' + ZUSATZ.replace(' role r types yunluo_test;', '') + k) + '')
    lauf(CHECK, '-M', '-c', '30', '-o', f'{d}/{art}.policy', f'{d}/{art}.conf')
INIT = '''#!/bin/busybox sh
export PATH=/bin; /bin/busybox --install -s /bin; mount -t proc p /proc; mount -t sysfs s /sys; mount -t devtmpfs d /dev
M=/lib/modules; lade() { insmod $M/$1.ko $2 2>/dev/null; }
for m in pinctrl-mt6789 pwrap-test mfd-core mt6397 mt6358-regulator libblake2b; do lade $m; done
lade ufshcd-core write_lun=2; lade ufshcd-pci; lade sd_mod
echo 0 >/proc/sys/kernel/printk_ratelimit; umount /dev /sys /proc; exec /init.vorstufe
'''
ANDROID = '''#!/bin/busybox sh
/bin/busybox mount -t proc p /proc; /bin/busybox mount -t sysfs s /sys; exec >/dev/console 2>&1
exec /policy laden /regeln /bin/busybox sh /pruefung
'''
PRUEFUNG = '''export PATH=/bin; sleep 4; mount -t configfs c /sys/kernel/config; echo "== LAEUFT"
zeig() { for p in /proc/[0-9]*; do read -r k <$p/attr/current; [ "$k" = "${k#u:r:yunluo_[rk]}" ] || echo "DOMAENE $k $(tr '\\0' ' ' <$p/cmdline)"; done 2>/dev/null; }
zeig; echo "GADGETS $(ls /sys/kernel/config/usb_gadget 2>/dev/null | tr '\\n' ' ')"
r=$(for p in /proc/[0-9]*; do read -r k <$p/attr/current; case $k in u:r:yunluo_rettung:*) echo $p; break ;; esac; done 2>/dev/null)
! tr '\\0' '\\n' <$r/environ | grep -qx NEU=1 || echo "RUECKFALL MOEGLICH"
echo "DEBUGFS $(grep -c debugfs $r/mounts)"; echo "GERAETE $(ls $r/root/dev | tr '\\n' ' ')"
# Was Android nach dem Start tut: /dev wie dort, Dienst yunluo-slotgut
mount -t tmpfs t /dev; m=$(grep -lx PARTNAME=misc /sys/block/sd*/sd*/uevent); mkdir -p /dev/block/by-name; mknod /dev/block/m b $(tr : ' ' <${m%/uevent}/dev); ln -s /dev/block/m /dev/block/by-name/misc
mknod -m 600 /dev/kmsg c 1 11; mknod -m 666 /dev/null c 1 3; mknod -m 600 /dev/console c 5 1
/policy label u:object_r:device:s0 /dev; /policy label u:object_r:block_device:s0 /dev/block /dev/block/by-name /dev/block/by-name/misc
/policy label u:object_r:misc_block_device:s0 /dev/block/m; /policy label u:object_r:kmsg_device:s0 /dev/kmsg; /policy label u:object_r:null_device:s0 /dev/null
echo "rettung: bleib" >/dev/kmsg; sleep 1
mkdir /t; mount -t tmpfs t /t; mkdir /t/kernellog; cp /slotgut /kmsglog.v /t/; /policy label u:object_r:hal_bootctl_default_exec:s0 /t/slotgut; /policy label u:object_r:yunluo_kernellog_exec:s0 /t/kmsglog.v
/policy label u:object_r:vendor_data_file:s0 /t; /policy label u:object_r:yunluo_kernellog_data_file:s0 /t/kernellog
/policy als u:r:hal_bootctl_default:s0 /t/slotgut /dev/block/by-name/misc >/dev/null 2>&1 </dev/null; echo "SLOTGUT $?"
if [ -e /fuellen ]; then
	/policy als u:r:yunluo_kernellog:s0 /t/kmsglog.v /t/kernellog/log >/dev/null 2>&1 </dev/null & sleep 1
	i=0; while [ $i -lt 26 ]; do n=0; while [ $n -lt 1200 ]; do echo "FUELLEN $i $n ##############################################################" >/dev/kmsg; n=$((n + 1)); done; i=$((i + 1)); done
	sleep 1; zeig; echo "DATEI $(dd if=/t/kernellog/log bs=1M skip=8 2>/dev/null | head -n1), $(tr '\\0' '\\n' </t/kernellog/log | grep -c "FUELLEN 25 1199") letzte Meldung, $(tr '\\0' '\\n' </t/kernellog/log | grep -c "FUELLEN 0 0 ") erste"
fi
sync; echo "== MELDUNGEN"; dmesg | grep -v -e FUELLEN -e scontext=u:r:yunluo_test: | grep -E "avc:|rettung: |slotgut|WARNING|BUG:|Oops|CFI fail"; echo "== ENDE"
reboot -f
'''
def cpio(ordner, ziel): open(ziel, 'wb').write(lauf('sh', '-c', 'find . | sort | cpio -o -H newc --owner 0:0 --quiet', cwd=ordner))
def startbild(teil, ramdisk=b'\x1f\x8b leer'):
    """Startbild mit gespieltem Kernel: Kopf Version 4, Kernel, Ramdisk, dann das Recovery als Signatur"""
    voll = lambda b: b + b'\0' * (-len(b) % 4096); kern = os.urandom(70000)
    kopf = (b'ANDROID!' + struct.pack('<IIIIIIIII', len(kern), len(ramdisk), 0, 1584, 0, 0, 0, 0, 4)).ljust(1580, b'\0') + struct.pack('<I', len(voll(teil)))
    return voll(kopf) + voll(kern) + voll(ramdisk) + voll(teil)
def initrd(name, dazu={}):
    r = f'{d}/r-{name}'.replace(' ', '-'); shutil.rmtree(r, ignore_errors=True); os.makedirs(f'{r}/rettung')
    for n, t in (('init', INIT), ('init.android', ANDROID), ('pruefung', PRUEFUNG)): open(f'{r}/{n}', 'w').write(t); os.chmod(f'{r}/{n}', 0o755)
    shutil.copy(f'{W}/android/vorstufe/init', f'{r}/init.vorstufe'); os.chmod(f'{r}/init.vorstufe', 0o755)
    for f in ('start', 'vorlauf', 'werksreset', 'nachricht', 'recovery', 'rettung', 'intern'): shutil.copy(f'{W}/android/vorstufe/{f}', f'{r}/rettung/')
    shutil.copy(f'{W}/android/recovery/umstieg', f'{r}/rettung/')
    for f in ('busybox', 'neustart'): shutil.copy(f'{W}/mini-linux/{f}', f'{r}/rettung/')
    for q, z in (('android/vorstufe/wechsel.c', 'rettung/wechsel'), ('android/vorstufe/rueckfall.c', 'rettung/rueckfall'), ('android/vorstufe/startbild.c', 'rettung/startbild'), ('android/vorstufe/slotgut.c', 'slotgut'), ('android/vorstufe/kmsglog.c', 'kmsglog.v'), ('qemu/quelle/policy.c', 'policy')):
        lauf('aarch64-linux-gnu-gcc', '-O2', '-static', '-s', '-o', f'{r}/{z}', f'{W}/{q}')
    shutil.copy(f'{d}/userdebug.policy', f'{r}/regeln')
    if name == 'zweites Mal': open(f'{r}/fuellen', 'w')
    for n, t in dazu.items(): open(f'{r}/{n}', 'wb').write(t if isinstance(t, bytes) else t.encode()); os.chmod(f'{r}/{n}', 0o755)
    for f in os.listdir(f'{r}/rettung'): os.chmod(f'{r}/rettung/{f}', 0o755)
    z = r + '.cpio'; cpio(r, z); b = open(z, 'rb').read(); b += b'\0' * (-len(b) % 4)
    # Bootconfig hinter der Ramdisk: Laenge, Pruefsumme, Kennung
    bc = b'yunluo.speicher = "intern"\n\0'; bc += b'\0' * (-(len(b) + len(bc) + 20) % 4)
    open(z, 'wb').write(b + bc + struct.pack('<II', len(bc), sum(bc) & 0xffffffff) + b'#BOOTCONFIG\n')
    return z
def ufs_bauen(name, inhalt, groesse={'misc': 4}, inhalte={}):
    # groesse in MiB, sonst 1
    lu = [f'{d}/{name}-{i}.img'.replace(' ', '-') for i in range(3)]
    for f, g in zip(lu, (4, 4, 160 + sum(groesse.values()))):
        if os.path.exists(f): os.unlink(f)
        open(f, 'wb').truncate(g * M)
    lauf('/sbin/sfdisk', '-q', '--sector-size', '4096', lu[2], input=('label: gpt\nfirst-lba: 256\n' + ''.join(f'size={groesse.get(n, 1)}MiB, name={n}\n' for n in NAMEN)).encode())
    b = b'_b\0\0BCAB' + bytes([1, 2, 0, 0, slots(name)[1], 0, slots(name)[2], 0]); b += b'\0' * (28 - len(b)); b += struct.pack('<I', zlib.crc32(b))
    with open(lu[2], 'r+b') as k:
        k.seek(M + 2048); k.write(b); k.seek(2 * M); k.write(inhalt)
        for n, t in inhalte.items(): k.seek(teile(lu[2])[n][0]); k.write(t)
    return lu
def teile(f):
    """Partitionen eines Abbilds: Name, Anfang und Groesse in Bytes"""
    t = json.loads(lauf('/sbin/sfdisk', '-J', '--sector-size', '4096', f))['partitiontable']['partitions']
    return {p['name']: (p['start'] * 4096, p['size'] * 4096) for p in t}
def starte(name, lu, ramdisk, ende=None, zeit=75):
    """Ein Start mit den Abbildern lu. Kommt der Text ende, faellt der Strom aus."""
    a = ['-device', 'ufs,serial=test,id=ufs0']
    for i, f in enumerate(lu): a += ['-drive', f'if=none,id=lu{i},file={f},format=raw', '-device', f'ufs-lu,drive=lu{i},lun={i}']
    q = subprocess.Popen(['qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76', '-smp', '4', '-m', '4G', '-display', 'none', '-serial', 'stdio', '-monitor', 'none',
            '-no-reboot', '-nic', 'none', *a, '-kernel', f'{BAU}/arch/arm64/boot/Image', '-initrd', ramdisk, '-dtb', f'{d}/geraet{slots(name)[0]}.dtb',
            '-append', 'console=ttyAMA0 bootconfig scsi_mod.scan=manual panic=1 log_buf_len=8M'],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT); uhr = threading.Timer(zeit, q.kill); uhr.start(); log = ''; aus = False
    for z in q.stdout:
        z = z.decode(errors='replace').replace('\r', ''); log += z
        if 'mini: init laeuft' in z: log += 'FALSCHES SYSTEM\n'; q.kill()
        if ende and ende in z: aus = True; q.kill()
    q.wait(); uhr.cancel()
    if q.returncode and not aus: log += '\nZEIT ABGELAUFEN\n'
    open(f'{d}/{name}.log'.replace(' ', '-'), 'w').write(log)
    return log
def fall(name):
    lu = ufs_bauen(name, FAELLE[name]); log = starte(name, lu, initrd(name))
    with open(lu[2], 'rb') as r: r.seek(M); return log, r.read(4 * M)
def vorbereiten():
    assert os.path.exists(f'{W}/logs/selinux-userdebug/alles.conf'), 'vorher werkzeuge/selinux-pruefen.py'
    # QEMU legt die Ramdisk auf 0x48000000, dort hat das Tablet ramoops
    t = open('tausch.dts').read().replace('reg = <0x00 0x48', 'reg = <0x00 0x58').replace('linux,dummy-virt', 'linux,anderes-geraet'); open(f'{d}/geraet.dts', 'w').write(t); 
    # Den Slot traegt am Tablet der Kernel ein (qemu/modell-test.py)
    for x in ('', '_a', '_b'):
        z = f'\tfirmware {{ android {{ compatible = "android,firmware"; slot_suffix = "{x}"; }}; }};\n' if x else ''
        lauf('dtc', '-q', '-I', 'dts', '-O', 'dtb', '-o', f'{d}/geraet{x}.dtb', '-', input=f'{t}\n/ {{\n{z}}};\n'.encode())
    regeln()
schlecht = 0
def soll(fall, was, gut, text=''):
    global schlecht
    print('gut   ' if gut else 'FEHLER', f'{fall}: {was}', '' if gut else text); schlecht += not gut
if __name__ == '__main__':
    vorbereiten()
    with ThreadPoolExecutor(6) as p: erg = dict(zip(FAELLE, p.map(fall, FAELLE)))
    for n, (log, misc) in erg.items():
        inhalt = FAELLE[n]; meld = log.split('== MELDUNGEN')[-1].split('== ENDE')[0] if '== ENDE' in log else log
        zm = misc[M:M + 16].split(b'\0')[0]
        ab = misc[2048:2080]; soll(n, 'Eintrag der Slots', (ab[12], ab[14]) == slots(n)[3:] and ab[28:] == struct.pack('<I', zlib.crc32(ab[:28])), ab)
        if 'kaputt' in n or n == 'Slot unbekannt':
            zurueck = 0 in slots(n)[3:]
            soll(n, 'zurueck auf den anderen Slot' if zurueck else 'Neustart in den Bootloader', ('zurueck auf den anderen' in log) == zurueck and ('Neustart in den Bootloader' in log) == (not zurueck) and '== LAEUFT' not in log, log[-600:])
            soll(n, 'Zaehler beginnt neu', zm == b'yunluo 0\n', zm); soll(n, 'keine Kernelwarnung', not re.search(r'WARNING|BUG:|CFI fail', log)); continue
        if n == 'viertes Mal':
            soll(n, 'Neustart in den Bootloader', 'dreimal nicht fertig gestartet' in log and '== LAEUFT' not in log, log[-600:]); soll(n, 'Zaehler beginnt neu', zm == b'yunluo 0\n', zm)
            continue
        avc = [z for z in re.findall(r'avc: .*', meld) if 'scontext=u:r:yunluo_test:' not in z and 'kdevtmpfs' not in z]
        soll(n, 'fertig', '== ENDE' in log and 'ZEIT' not in log, log[-500:]); soll(n, 'keine Verbote', not avc, '\n'.join(sorted(set(avc))[:12]))
        soll(n, 'Vorstufe in eigener Domaene', re.search(r'DOMAENE u:r:yunluo_rettung:s0 .*sh /bin/rettung', log))
        soll(n, 'keine USB-Konsole', 'GADGETS g1 rettung' not in log and 'ttyGS0' not in log.split('GERAETE')[-1].split('\n')[0])
        soll(n, 'kein debugfs', 'DEBUGFS 0' in log)
        soll(n, 'Dienst nach dem Start', 'SLOTGUT 0' in log)
        soll(n, 'Rettung weiss vom Update', ('RUECKFALL MOEGLICH' in log) == (n == 'Update startet'))
        soll(n, 'Zaehler nach dem Start', zm == (inhalt if n == 'misc belegt' else b'yunluo 0\n'), zm)
        eigene = [z for z in re.findall(r'rettung: .*', meld) if 'bleib' not in z and 'watchdog0' not in z]
        soll(n, 'meldet nur Fehler', eigene == (['rettung: misc: Platz des Zaehlers ist belegt'] if n == 'misc belegt' else []), eigene)
        soll(n, 'keine Kernelwarnung', not re.search(r'WARNING|BUG:|CFI fail', log), re.findall(r'.*(?:WARNING|BUG:|CFI fail).*', log)[:3])
        if n == 'zweites Mal': soll(n, 'Kernel-Log in der Datei, voller Platz geht weiter', re.search(r'DATEI [2-9], 1 letzte Meldung', log) and 'u:r:yunluo_kernellog:s0' in log, re.findall('DATEI.*', log))
    print('VORSTUFENTEST', 'FEHLGESCHLAGEN' if schlecht else 'BESTANDEN'); sys.exit(bool(schlecht))
