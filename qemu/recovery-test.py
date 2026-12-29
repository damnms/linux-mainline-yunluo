#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""recovery-test.py [BAU] [FALL...]: Waehlt die Vorstufe (android/vorstufe/recovery) richtig zwischen System und Recovery? In QEMU, Aufbau und
BAU wie in vorstufe-test.py. Ein kleines Archiv spielt das Recovery; das echte prueft recovery-echt-test.py.
Geprueft: Taste, Android und beides, alle Auftraege in misc, auch kaputte, Rueckweg nach einem Fehlversuch, der eine Neustart vor Android, Stromausfall, fehlendes und
beschaedigtes Archiv, beide Slots, ein von Magisk geaendertes Startbild. Nichts wird geloescht ausser auf --wipe_data, alle anderen Partitionen bleiben Byte fuer Byte gleich."""
import functools, hashlib, importlib.util, lzma, os, re, shutil, sys
from concurrent.futures import ThreadPoolExecutor
hier = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True
s = importlib.util.spec_from_file_location('reset', f'{hier}/reset-test.py'); t = importlib.util.module_from_spec(s); s.loader.exec_module(t); v = t.v
M, W = v.M, v.W; d = v.d = t.d = f'{hier}/recovery-test'; os.makedirs(d, exist_ok=True); nachricht = t.nachricht
# Das gespielte Recovery meldet, was es vorfindet. Mit "Ende" nimmt es wie init.recovery.yunluo.rc den Merker zurueck
SPIEL = '''#!/bin/busybox sh
export PATH=/bin; /bin/busybox --install -s /bin; mount -t proc p /proc; mount -t sysfs s /sys; mount -t devtmpfs t /dev 2>/dev/null; exec >/dev/console 2>&1
echo "== RECOVERY $$"; echo "REST $(ls / | grep -v -e ^dev -e ^proc -e ^sys$ -e ^bin | tr '\\n' ' ')"; mount -t configfs c /sys/kernel/config; echo "GADGETS $(ls /sys/kernel/config/usb_gadget | tr '\\n' ' ')"
ps >/ps; echo "PROZESSE $(grep -E 'rettung|vorlauf|busybox' /ps | grep -v '{ps}' | tr -s ' \\n' ' ')"; echo "LAUFWERKE $(ls /sys/class/scsi_disk | tr '\\n' ' ')"; echo "NUR LESEN $(cat /sys/block/sd*/sd*/ro | sort | uniq -c | tr '\\n' ' ')"
for x in a b; do echo "PRELOADER $x $(sha256sum </yunluo/preloader_raw_$x)"; done; grep -r UDC -e controller /system/etc/init
[ ! -e /beenden ] || { m=$(grep -lx PARTNAME=misc /sys/block/sd*/sd*/uevent); mknod /m b $(tr : ' ' <${m%/uevent}/dev); dd if=/dev/zero of=/m bs=512 seek=2049 count=1 conv=notrunc,fsync 2>/dev/null; }
dmesg | grep -E "rettung: |WARNING|BUG:|Oops"; sync; echo "== ENDE"; reboot -f
'''
# Magisks init meldet sich, prueft das von Android und startet es
MAGISK = '''#!/bin/busybox sh
B=/bin/busybox; echo "MAGISK $$ $($B cmp /init.android /.backup/init && echo gleich) $($B ls /dev | $B tr '\\n' ' ')" >/dev/console
exec /.backup/init
'''
def magisk(art):
    r = f'{d}/{art}'.replace(' ', '-'); shutil.rmtree(r, ignore_errors=True); os.makedirs(f'{r}/.backup'); os.makedirs(f'{r}/overlay.d/sbin')
    for n, b in (('init', MAGISK.encode()), ('.backup/.magisk', b'KEEPVERITY=true\n'), ('overlay.d/sbin/magisk.xz', os.urandom(200000) + bytes(9 * M))): open(f'{r}/{n}', 'wb').write(b); os.chmod(f'{r}/{n}', 0o750)
    v.cpio(r, r + '.cpio'); b = v.lauf('lz4', '-lc', '-9', r + '.cpio'); return b[:9999] if art == 'Magisk kaputt' else b
@functools.cache
def archiv(beenden, kaputt):
    r = f'{d}/archiv-{beenden}-{kaputt}'; os.makedirs(f'{r}/system/etc/init', exist_ok=True)
    for o in ('bin', 'system/bin', 'yunluo', 'proc', 'sys', 'dev'): os.makedirs(f'{r}/{o}', exist_ok=True)
    datei = lambda n, b: (open(f'{r}/{n}', 'wb').write(b if isinstance(b, bytes) else b.encode()), os.chmod(f'{r}/{n}', 0o755))
    datei('bin/busybox', open(f'{W}/mini-linux/busybox', 'rb').read()); datei('init', SPIEL); datei('system/bin/init', SPIEL); datei('yunluo/module.sh', open(f'{W}/android/recovery/module.sh').read())
    if kaputt != 'unvollstaendig': datei('sepolicy', 'x')
    if beenden: datei('beenden', 'x')
    v.cpio(r, r + '.cpio'); a = lzma.compress(open(r + '.cpio', 'rb').read(), check=lzma.CHECK_CRC32, preset=1); summe = hashlib.sha256(a).hexdigest()
    if kaputt == 'Bit': a = a[:9999] + bytes([a[9999] ^ 1]) + a[10000:]
    kopf = {'zu gross': b'yunluo-recovery 1 99999999 ' + summe.encode(), 'Kopf': os.urandom(300), 'fehlt': b''}.get(kaputt, f'yunluo-recovery 1 {len(a)} {summe}'.encode())
    return v.startbild(kopf.ljust(4096, b'\0') + a, magisk(kaputt) if kaputt.startswith('Magisk') else b'\x1f\x8b leer')
LEER = b''; MENUE = nachricht(); SIDE = nachricht('--sideload_auto_reboot'); FRAGE = nachricht('--prompt_and_wipe_data', '--reason=set_policy_failed:/data/misc'); LOESCHE = t.ANDROID; NUR = b'boot-recovery'
FALSCH = nachricht('--wipe_data', '--reformat_data=ext4')
# Fall: Taste (Wunsch des Bootloaders), Nachricht, Merker, Archiv, was startet, Nachricht danach
F = {'nichts': (0, LEER, 0, '', 'System', LEER), 'Taste': (1, LEER, 0, '', 'Recovery', LEER), 'Menue': (1, MENUE, 0, '', 'Recovery', MENUE),
    'nur Nachricht': (0, MENUE, 0, '', 'Recovery', MENUE), 'Slot A': (1, LEER, 0, '', 'Recovery', LEER), 'Sideload': (1, SIDE, 0, '', 'Recovery', SIDE), 'Rueckfrage': (1, FRAGE, 0, '', 'Recovery', FRAGE),
    'Fastboot': (0, nachricht(befehl=b'boot-fastboot', text=b''), 0, '', 'Recovery', nachricht(befehl=b'boot-fastboot', text=b'')),
    'loeschen': (1, LOESCHE, 0, '', 'geloescht', LEER), 'loeschen nach Fehlversuch': (1, LOESCHE, 1, '', 'geloescht', LEER),
    'loeschen mit falschem Zusatz': (1, FALSCH, 0, '', 'Recovery', NUR), 'loeschen ohne Ende': (1, nachricht(text=b'recovery\n--wipe_data\n--reason='.ljust(768, b'x')), 0, '', 'Recovery', NUR),
    'loeschen mit Steuerzeichen': (1, nachricht('--wipe_data', '--reason=\x07'), 0, '', 'Recovery', NUR), 'Paket': (1, nachricht('--update_package=/data/x.zip'), 0, '', 'Recovery', NUR),
    'anderer Anfang': (1, nachricht(text=b'recover\n--wipe_data\n'), 0, '', 'Recovery', NUR), 'Zufall': (0, os.urandom(2048), 0, '', 'System', LEER), 'Zufall und Taste': (1, os.urandom(2048), 0, '', 'Recovery', LEER),
    'Bootloader': (0, nachricht(befehl=b'bootonce-bootloader', text=b''), 0, '', 'System', LEER),
    'Fehlversuch bei Taste': (1, LEER, 1, '', 'System', LEER), 'Fehlversuch bei Nachricht': (1, MENUE, 1, '', 'System', LEER), 'Merker belegt': (1, MENUE, b'etwas Fremdes', '', 'System', LEER),
    'Archiv fehlt': (1, MENUE, 0, 'fehlt', 'System', LEER), 'Archiv Bit': (1, LEER, 0, 'Bit', 'System', LEER), 'Archiv Kopf': (1, SIDE, 0, 'Kopf', 'System', LEER), 'Archiv zu gross': (1, MENUE, 0, 'zu gross', 'System', LEER),
    'Archiv unvollstaendig': (1, MENUE, 0, 'unvollstaendig', 'Neustart', LEER), 'Update kaputt': (1, FRAGE, 0, '', 'System', LEER), 'haengt': (1, MENUE, 0, '', 'zweimal', LEER),
    'Magisk': (0, LEER, 0, 'Magisk', 'System', LEER), 'Magisk in A': (0, LEER, 0, 'Magisk', 'System', LEER), 'Magisk kaputt': (0, LEER, 0, 'Magisk kaputt', 'System', LEER),
    'Magisk dreimal': (0, LEER, 0, 'Magisk', 'System', LEER), 'Magisk und Taste': (1, LEER, 0, 'Magisk', 'Recovery', LEER),
    # Hier steht der Zaehler der Fehlstarts noch auf 0
    'erster loeschen': (1, LOESCHE, 0, '', 'einmal neu', LEER), 'erster nach Fehlversuch': (1, MENUE, 1, '', 'einmal neu', LEER), 'erster und Taste klemmt': (1, LEER, 0, 'fehlt', 'einmal neu', LEER)}
v.SLOTS |= {'Slot A': ('_a', 0x97, 0x96, 0x97, 0x96), 'Magisk in A': ('_a', 0x97, 0x96, 0x97, 0x96), 'Update kaputt': ('_b', 0x9e, 0x67, 0x9e, 0x67)}
def fall(n):
    taste, inhalt, merker, kaputt, soll, _ = F[n]; slot = v.slots(n)[0]
    m = (b'yunluo 2\n' if n == 'Magisk dreimal' else b'yunluo 0\n' if n.startswith('erster') else b'yunluo 1\n').ljust(512, b'\0') + (merker if isinstance(merker, bytes) else b'recovery 1\n' if merker else b'')
    meta = t.ext4(16, {'vold/metadata_encryption/key/encrypted_key': t.SCHLUESSEL, 'ota/snapshots/state': b'Slot A'}); a = archiv(n != 'haengt', kaputt)
    pre = [b'UFS_BOOT'.ljust(4096, b'\0') + bytes([65 + i]) * 5000 for i in (0, 1)]
    lu = v.ufs_bauen(n, m, {'misc': 4, 'metadata': 16, 'userdata': 24, 'boot' + slot: 40}, {'misc': inhalt, 'metadata': meta, 'userdata': os.urandom(24 * M), 'boot' + slot: a})
    for i in (0, 1):
        with open(lu[i], 'r+b') as k: k.write(pre[i])
    # Den Wunsch des Bootloaders traegt am Tablet der Kernel ein (modell-test.py)
    if taste:
        x = open(f'{d}/geraet.dts').read(); z = f'{d}/geraet-{n}.dtb'
        v.lauf('dtc', '-q', '-I', 'dts', '-O', 'dtb', '-o', z, '-', input=f'{x}\n/ {{\n\tfirmware {{ android {{ compatible = "android,firmware"; slot_suffix = "{slot}"; recovery = "1"; }}; }};\n}};\n'.encode())
        v.SLOTS[n] = (f'-{n}',) + v.slots(n)[1:]
    vorher = t.stand(lu); init = v.initrd(n); logs = [v.starte(n, lu, init, zeit=100)]
    if soll in ('Neustart', 'zweimal', 'einmal neu'):
        z = n + ' danach'; logs.append(t.stand(lu))
        if 'klemmt' in n: v.SLOTS[z] = v.SLOTS[n]
        logs.append(v.starte(z, lu, init, zeit=100))
    return logs, vorher, t.stand(lu), pre
if __name__ == '__main__':
    v.PRUEFUNG = t.PRUEFUNG.split('\n')[0] + '\necho "== ENDE"; reboot -f\n'; nur = [a for a in sys.argv[1:] if not os.path.isdir(a)]; F = {n: f for n, f in F.items() if not nur or n in nur}; assert F, f'kein Fall heisst {nur}'; v.vorbereiten()
    v.SLOTS |= {n: v.slots(n) for n in F}
    for n, f in F.items(): archiv(n != 'haengt', f[3])   # vorab, die Faelle laufen gleichzeitig
    with ThreadPoolExecutor(int(os.environ.get('BAHNEN', 6))) as p: erg = dict(zip(F, p.map(fall, F)))
    for n, (logs, vorher, nachher, pre) in erg.items():
        taste, inhalt, merker, kaputt, art, danach = F[n]; log = logs[0]; soll = lambda was, gut, text='': v.soll(n, was, gut, text); leer = lambda b: not any(b)
        anders = {p for p in vorher if vorher[p] != nachher[p]} - {'misc'}; soll('sonst nichts veraendert', anders <= ({'metadata', 'userdata'} if inhalt == LOESCHE else set()), anders)
        soll('A/B-Zustand bleibt', nachher['misc'][2048:2080] == vorher['misc'][2048:2080]); soll('keine Kernelwarnung', not re.search(r'WARNING|BUG:|Oops|CFI fail', log), re.findall(r'.*(?:WARNING|BUG:|Oops|CFI fail).*', log)[:3])
        rec = '== RECOVERY 1\n' in log; sys_ = '== LAEUFT' in log; zaehler, mk = (nachher['misc'][M + o:M + o + 14].split(b'\0')[0].strip() for o in (0, 512))
        mag = re.findall(r'MAGISK .*', log); soll('Magisk laeuft vor Android' if n in ('Magisk', 'Magisk in A') else 'Magisk laeuft nicht', mag == ['MAGISK 1 gleich console null '] if n in ('Magisk', 'Magisk in A') else not mag, mag); soll('Nachricht danach', nachher['misc'][:2048] == danach.ljust(2048, b'\0'), nachher['misc'][:120])
        if art == 'Recovery':
            soll('Recovery startet als Prozess 1, das System nicht', rec and not sys_ and '== ENDE' in log, log[-700:]); soll('Zaehler der Fehlstarts unveraendert', zaehler == b'yunluo 1', zaehler); soll('Merker zurueckgenommen', mk == b'', mk)
            soll('von Android und der Vorstufe nichts uebrig', re.search(r'REST beenden init sepolicy system yunluo \n', log) and re.search(r'PROZESSE  ?1 0 \{init\} /bin/busybox sh /init *\n', log) and re.search(r'GADGETS \n', log), re.findall(r'(?:REST|PROZESSE|GADGETS).*', log))
            soll('nur LUN 2 da, 4 von 71 Partitionen beschreibbar', re.search(r'LAUFWERKE 0:0:0:2 \n', log) and re.search(r'NUR LESEN +4 0 +67 1 ', log), re.findall(r'(?:LAUFWERKE|NUR).*', log))
            for x, b in zip('ab', pre): soll(f'Kopie des Preloaders {x}', f'PRELOADER {x} {hashlib.sha256(b[4096:].ljust(4 * M - 4096, bytes(1))).hexdigest()}' in log)
        elif art == 'geloescht': soll('geloescht, dann startet das System', sys_ and not rec and leer(nachher['userdata'][:16 * M]) and {'metadata', 'userdata'} <= anders, log[-700:]); soll('kein Merker', mk in (b'', b'recovery 0'), mk)
        elif art == 'System':
            soll('System startet, das Recovery nicht', sys_ and not rec, log[-700:]); soll('Start gezaehlt', zaehler == (b'yunluo 3' if n == 'Magisk dreimal' else b'yunluo 2'), zaehler); soll('Merker steht nicht mehr', mk != b'recovery 1', mk)
        elif art == 'einmal neu':
            z, log2 = logs[1:]; soll('erster Start: Neustart statt Android, Nachricht schon weg', 'fuer Android einmal neu' in log and not sys_ and not rec and 'ZEIT' not in log and leer(z['misc'][:2048]), log[-700:])
            soll('zweiter Start: System, ohne Neustart', '== LAEUFT' in log2 and '== RECOVERY' not in log2 and 'einmal neu' not in log2 and 'ZEIT' not in log2, log2[-700:]); soll('zwei Starts gezaehlt', zaehler == b'yunluo 2', zaehler)
            if inhalt == LOESCHE: soll('geloescht, schon vor dem Neustart', leer(z['userdata'][:16 * M]) and z['userdata'] == nachher['userdata'] and z['metadata'] == nachher['metadata'])
        else:
            z, log2 = logs[1:]; soll('erster Start: Recovery versucht, Merker steht', z['misc'][M + 512:M + 522] == b'recovery 1' and not sys_ and (rec if art == 'zweimal' else 'nicht ausgepackt, Neustart' in log), log[-700:])
            soll('zweiter Start: System', '== LAEUFT' in log2 and '== RECOVERY' not in log2 and 'jetzt startet das System' in log2, log2[-700:]); soll('Merker steht nicht mehr', mk == b'recovery 0', mk)
    print('RECOVERYTEST', 'FEHLGESCHLAGEN' if v.schlecht else 'BESTANDEN'); sys.exit(bool(v.schlecht))
