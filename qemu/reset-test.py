#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""reset-test.py [BAU] [FALL...]: Werksreset der Vorstufe (android/vorstufe/werksreset) in QEMU. Aufbau und BAU wie in vorstufe-test.py.
Geprueft: der Auftrag aus Androids Domaene uncrypt, Stromausfall an fuenf Stellen, Auftraege, die nichts loeschen duerfen, kaputte Nachrichten,
Android wartet nicht mehr, metadata laesst sich nicht einbinden, langes Loeschen. Dazu die Funkdaten aus nvdata mit den Zeilen aus init.yunluo.rc
und yunluo-funk.sh. Nach jedem Fall sind alle anderen Partitionen Byte fuer Byte gleich."""
import hashlib, importlib.util, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
hier = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location('vorstufe', f'{hier}/vorstufe-test.py'); sys.dont_write_bytecode = True; v = importlib.util.module_from_spec(s); s.loader.exec_module(v)
M, W = v.M, v.W; d = v.d = f'{hier}/reset-test'; os.makedirs(d, exist_ok=True)
v.INIT = v.INIT.replace('libblake2b; do', 'libblake2b crc16 mbcache jbd2 ext4; do')
v.ZUSATZ = v.ZUSATZ.replace('allow { hal_bootctl_default_exec', 'allow { init_exec uncrypt_exec vendor_shell_exec vendor_toolbox_exec yunluo_start_exec vendor_file mnt_vendor_file hal_bootctl_default_exec')
rc = open(f'{W}/android/geraet/init/init.yunluo.rc').read()
MOUNT = re.search(r'^ +mount (ext4 \S+/nvdata .*)$', rc, re.M)[1]
assert re.search(r'mkdir /mnt/vendor/nvdata .*\n +mount .*\n +exec u:r:yunluo_start:s0 root system -- /vendor/bin/yunluo-funk.sh kopieren\n +umount /mnt/vendor/nvdata\n', rc)
PRUEFUNG = '''export PATH=/bin; echo "== LAEUFT"; sleep 2
mount -t tmpfs t /dev; mkdir -p /dev/block/by-name /dev/yunluo-funk /t /vendor /mnt
for n in misc nvdata; do m=$(grep -lx PARTNAME=$n /sys/block/sd*/sd*/uevent); mknod /dev/block/$n b $(tr : ' ' <${m%/uevent}/dev); ln -s /dev/block/$n /dev/block/by-name/$n; done
mknod -m 600 /dev/kmsg c 1 11; mknod -m 666 /dev/null c 1 3; mknod -m 600 /dev/console c 5 1
l() { k=$1; shift; /policy label u:object_r:$k:s0 "$@"; }
l device /dev; l block_device /dev/block /dev/block/by-name /dev/block/by-name/*; l misc_block_device /dev/block/misc; l sd_device /dev/block/nvdata
l kmsg_device /dev/kmsg; l null_device /dev/null; l yunluo_funk_dev_file /dev/yunluo-funk
mount -t tmpfs t /t; mount -t tmpfs t /vendor; mount -t tmpfs t /mnt; mkdir -p /vendor/bin /mnt/vendor/nvdata; cp /slotgut /t/; cp /policy /t/init; cp /bin/busybox /t/dd
cp /bin/busybox /vendor/bin/sh; cp /bin/busybox /vendor/bin/busybox; for p in cp stat cat; do ln -s busybox /vendor/bin/$p; done; cp /yunluo-funk.sh /vendor/bin/
l vendor_file /vendor /vendor/bin /vendor/bin/*; l vendor_shell_exec /vendor/bin/sh; l vendor_toolbox_exec /vendor/bin/busybox; l yunluo_start_exec /vendor/bin/yunluo-funk.sh
l mnt_vendor_file /mnt/vendor /mnt/vendor/nvdata; l hal_bootctl_default_exec /t/slotgut; l init_exec /t/init; l uncrypt_exec /t/dd
funk() { PATH=/vendor/bin /policy als u:r:yunluo_start:s0 /vendor/bin/yunluo-funk.sh $1 >/dev/null 2>&1 </dev/null; }
/policy als u:r:init:s0 /t/init mount @MOUNT@ >/dev/null 2>&1 </dev/null; echo "MOUNT $?"; grep nvdata /proc/mounts; funk kopieren
/policy als u:r:init:s0 /t/init umount ext4 /mnt/vendor/nvdata >/dev/null 2>&1 </dev/null; echo "UMOUNT $? $(grep -c nvdata /proc/mounts)"
echo "FUNK $(cat /dev/yunluo-funk/WIFI /dev/yunluo-funk/BT_Addr | sha256sum)"; funk
/policy als u:r:hal_bootctl_default:s0 /t/slotgut /dev/block/by-name/misc >/dev/null 2>&1 </dev/null; echo "SLOTGUT $?"
[ ! -e /nachricht ] || { /policy als u:r:uncrypt:s0 /t/dd if=/nachricht of=/dev/block/by-name/misc bs=2048 count=1 conv=notrunc,fsync >/dev/null 2>&1 </dev/null; echo "UNCRYPT $?"; }
sync; echo "== MELDUNGEN"; dmesg | grep -v scontext=u:r:yunluo_test: | grep -E "avc:|rettung: |slotgut|yunluo-funk|WARNING|BUG:|Oops|CFI fail"; echo "== ENDE"; reboot -f
'''.replace('@MOUNT@', MOUNT)
def nachricht(*worte, befehl=b'boot-recovery', text=None, rest=b''):
    # Wie update_bootloader_message_in_struct in bootable/recovery
    t = text if text is not None else b'recovery\n' + b''.join(w.encode() + b'\n' for w in worte)
    return (befehl.ljust(64, b'\0') + (t + b'\0' * (0 if len(t) == 768 else 1) + rest).ljust(768, b'\0')).ljust(2048, b'\0')
# So schreibt es RecoverySystem.rebootWipeUserData, samt der leeren Zeile am Ende
ANDROID = nachricht('--wipe_data', '--reason=MainClearConfirm,2026-12-25T10:00:00Z', '--locale=de-CH', '')
STROM = 'echo STROMWEG >/dev/kmsg; sleep 30\n'; RESET = open(f'{W}/android/vorstufe/werksreset').read()
def vor(stelle, was, text=RESET): assert text.count(stelle) == 1, stelle; return text.replace(stelle, was + stelle)
DD = 'dd if=/dev/zero of=/dev/userdata bs=1M count=16'; assert RESET.count(DD) == 1
AUSFALL = {'vor dem Loeschen des Schluessels': vor('for f in /m/*', STROM), 'metadata noch eingebunden': vor('sync; fstrim /m', STROM), 'nur der Schluessel weg': vor('# Android legt /data neu', STROM),
    'mitten in userdata': vor(DD, DD.replace('16', '5') + ' conv=notrunc,fsync 2>/dev/null\n' + STROM), 'vor dem Entfernen der Nachricht': vor('leere || fehler', STROM)}
# Fall: Alltagsversion, Nachricht, was danach gilt
FAELLE = {'alltag': (True, ANDROID, 'geloescht'), 'entwicklung': (False, ANDROID, 'geloescht'), 'alle Zusaetze': (True, nachricht('--shutdown_after', '--wipe_data', '--reason=Gerät weg', '--locale=de', '--keep_memtag_mode'), 'geloescht'),
    **{f'Strom weg {n}': (True, ANDROID, 'geloescht') for n in AUSFALL}, 'dauert 35 s': (False, ANDROID, 'geloescht'),
    'leer': (True, b'', 'bleibt'), 'mit Rueckfrage': (False, nachricht('--prompt_and_wipe_data', '--reason=init_user0_failed'), 'bleibt'), 'Sideload': (True, nachricht('--sideload_auto_reboot'), 'bleibt'),
    'nur recovery': (True, nachricht(text=b''), 'bleibt'), 'anderes Dateisystem': (True, nachricht('--wipe_data', '--reformat_data=ext4'), 'bleibt'), 'aehnlich': (True, nachricht('--wipe_data_with_tpm_check', '--wipe_data=1', ' --wipe_data', 'x--wipe_data'), 'bleibt'),
    'anderer Befehl': (True, nachricht('--wipe_data', befehl=b'bootonce-bootloader'), 'bleibt'), 'Zufall': (True, os.urandom(2048), 'bleibt'), 'falscher Anfang': (True, nachricht(text=b'recover\n--wipe_data\n'), 'bleibt'),
    'ohne Ende': (True, nachricht(text=b'recovery\n--wipe_data\n--reason='.ljust(768, b'x')), 'bleibt'), 'Rest dahinter': (True, nachricht('--wipe_data', rest=b'--wipe_data\n'), 'bleibt'), 'Steuerzeichen': (True, nachricht('--wipe_data', '--reason=\x07'), 'bleibt'),
    'Android wartet nicht': (True, ANDROID, 'spaeter'), 'metadata kaputt': (True, ANDROID, 'Bootloader')}
GROESSE = {'misc': 4, 'metadata': 16, 'nvdata': 4, 'userdata': 24}; SCHLUESSEL = b'GEHEIM' + os.urandom(58); FUNK = os.urandom(2050), os.urandom(440)
def ext4(mib, dateien, befehle=''):
    with tempfile.TemporaryDirectory() as t:
        for n, b in dateien.items(): os.makedirs(os.path.dirname(f'{t}/w/{n}'), exist_ok=True); open(f'{t}/w/{n}', 'wb').write(b)
        v.lauf('/sbin/mke2fs', '-q', '-t', 'ext4', '-b', '4096', '-I', '512', '-d', f'{t}/w', f'{t}/i', f'{mib}M')
        if befehle: v.lauf('/sbin/debugfs', '-w', '-f', '/dev/stdin', f'{t}/i', input=befehle.encode())
        return open(f'{t}/i', 'rb').read()
def stand(lu):
    r = open(lu[2], 'rb').read(); return {n: r[a:a + g] for n, (a, g) in v.teile(lu[2]).items()} | {f'LUN {i}': open(lu[i], 'rb').read() for i in (0, 1)}
def fall(name):
    alltag, n, soll = FAELLE[name]; dazu = {'yunluo-funk.sh': open(f'{W}/android/geraet/init/yunluo-funk.sh').read()}; r = f'{d}/r-{name}'
    meta = os.urandom(16 * M) if name == 'metadata kaputt' else ext4(16, {'vold/metadata_encryption/key/keymaster_key_blob': SCHLUESSEL * 9, 'vold/metadata_encryption/key/encrypted_key': SCHLUESSEL,
        'ota/snapshots/state': b'Slot A', 'password_slots/slot_map': b'alt', '.versteckt': b'alt'})
    # Besitz und Rechte wie bei MediaTek, das Journal nicht sauber abgeschlossen
    nv = ext4(4, {'APCFG/APRDEB/WIFI': FUNK[0], 'APCFG/APRDEB/BT_Addr': FUNK[1]}, ''.join(f'sif {p} uid 0\nsif {p} gid 1000\nsif {p} mode {m}\n' for p, m in
        (('/', '040771'), ('/APCFG', '040771'), ('/APCFG/APRDEB', '040771'), ('/APCFG/APRDEB/WIFI', '0100660'), ('/APCFG/APRDEB/BT_Addr', '0100660'))) + 'feature needs_recovery\n')
    # Zwei Starts: Android gibt den Auftrag selbst
    selbst = name in ('alltag', 'entwicklung')
    lu = v.ufs_bauen(name, b'yunluo 0\n', GROESSE, {'metadata': meta, 'nvdata': nv, 'userdata': os.urandom(24 * M)} | ({} if selbst else {'misc': n})); vorher = stand(lu); log0 = ''; dazwischen = None
    start = lambda art, mehr, **k: v.starte(f'{name}{art}', lu, None, v.initrd(f'{name}{art}', alltag, False, dazu | mehr), **k)
    if selbst: log0 = start(' davor', {'nachricht': n}); dazwischen = stand(lu)
    if name.startswith('Strom weg'): log0 = start(' davor', {'rettung/werksreset': AUSFALL[name[10:]]}, ende='STROMWEG'); dazwischen = stand(lu)
    if name == 'dauert 35 s': dazu['rettung/werksreset'] = vor('knoten() {', 'sleep 35\n')
    if name == 'Android wartet nicht': dazu |= {'init.vorstufe': open(f'{W}/android/vorstufe/init').read().replace('read -t 30', 'read -t 1'), 'rettung/werksreset': vor('echo warte', 'sleep 4\n')}
    log = start('', {}, zeit=100); return log0, dazwischen, log, vorher, stand(lu)
if __name__ == '__main__':
    v.PRUEFUNG = PRUEFUNG; nur = [a for a in sys.argv[1:] if not os.path.isdir(a)]; FAELLE = {n: f for n, f in FAELLE.items() if not nur or n in nur}; v.vorbereiten()
    # Der lange Fall zuerst
    with ThreadPoolExecutor(8) as p: laeufe = {n: p.submit(fall, n) for n in sorted(FAELLE, key=lambda n: n != 'dauert 35 s')}
    for n in FAELLE:
        alltag, inhalt, art = FAELLE[n]; log0, dazwischen, log, vorher, nachher = laeufe[n].result(); soll = lambda was, gut, text='': v.soll(n, was, gut, text)
        leer = lambda b: not any(b); bcb = nachher['misc'][:2048]; ganz = art != 'geloescht'
        anders = {p for p in vorher if vorher[p] != nachher[p]} - {'misc'}; soll('sonst nichts veraendert', anders <= (set() if ganz else {'metadata', 'userdata'}), anders)
        soll('A/B-Zustand bleibt', nachher['misc'][2048:2062] == vorher['misc'][2048:2062] and leer(nachher['misc'][2080:M]))
        soll('keine Kernelwarnung', not re.search(r'WARNING|BUG:|CFI fail', log0 + log), re.findall(r'.*(?:WARNING|BUG:|CFI fail).*', log0 + log)[:3])
        if dazwischen:
            soll('Auftrag steht vor dem Loeschen in misc', dazwischen['misc'][:2048] == inhalt, dazwischen['misc'][:80])
            if n.startswith('Strom'): soll('Strom faellt aus, Android laeuft nicht an, Schluessel schon ueberschrieben', 'STROMWEG' in log0 and '== LAEUFT' not in log0 and SCHLUESSEL[:32] not in dazwischen['metadata'], log0[-600:])
            else: soll('Android schreibt den Auftrag, Daten noch da', 'UNCRYPT 0' in log0 and dazwischen['userdata'] == vorher['userdata'] and dazwischen['metadata'] == vorher['metadata'], log0[-900:])
        eigene = [z for z in re.findall(r'rettung: .*', log) if 'watchdog0' not in z]
        if art in ('spaeter', 'Bootloader'):
            soll('nichts geloescht, Auftrag bleibt', bcb == inhalt and not anders)
            # Hier gibt es keinen Watchdog, der den Start mit geladenen Regeln abbricht
            if art == 'Bootloader': soll('Neustart in den Bootloader, Android startet nicht', art in ' '.join(eigene) and '== LAEUFT' not in log and 'ZEIT' not in log, eigene)
            else: soll('Android ist vorher weitergelaufen', '== ENDE' in log and 'ZEIT' not in log, log[-600:])
            continue
        soll('Android startet', '== ENDE' in log and 'ZEIT' not in log, log[-600:]); soll('Nachricht weg', leer(bcb), bcb[:80])
        zaehler = nachher['misc'][M:M + 10].split(b'\0')[0]; soll('Slot B gut, Zaehler auf 0', 'SLOTGUT 0' in log and nachher['misc'][2062] == 0x97 and zaehler == b'yunluo 0\n', zaehler)
        if art == 'geloescht':
            soll('Schluessel weg, auch aus freien Bloecken', SCHLUESSEL in vorher['metadata'] and SCHLUESSEL[:32] not in nachher['metadata'])
            open(f'{d}/{n}.meta', 'wb').write(nachher['metadata']); f = subprocess.run(['/sbin/e2fsck', '-fn', f'{d}/{n}.meta'], capture_output=True, text=True)
            rest = set(v.lauf('/sbin/debugfs', '-R', 'ls -p /', f'{d}/{n}.meta', text=True).split('/')[5::7]) - {'.', '..', 'lost+found'}
            soll('metadata in Ordnung, nur ota uebrig', f.returncode == 0 and rest == {'ota'} and v.lauf('/sbin/debugfs', '-R', 'cat /ota/snapshots/state', f'{d}/{n}.meta') == b'Slot A', (rest, f.stdout[-300:]))
            soll('userdata leer', leer(nachher['userdata'][:16 * M]))
        else: soll('nichts geloescht', not anders)
        soll('Funkdaten aus nvdata da, nvdata nicht mehr eingebunden', 'MOUNT 0' in log and 'UMOUNT 0 0' in log and f'FUNK {hashlib.sha256(b"".join(FUNK)).hexdigest()}' in log, re.findall(r'.*(?:MOUNT|FUNK|nvdata).*', log))
        soll('yunluo-funk.sh geht mit ihnen weiter', re.search(r'yunluo-funk: ABBRUCH: Modul', log) and 'yunluo-funk: keine' not in log, re.findall(r'yunluo-funk.*', log))
        avc = [z for z in re.findall(r'avc: .*', log0 + log) if 'scontext=u:r:yunluo_test:' not in z and 'kdevtmpfs' not in z]; soll('keine Verbote', not avc, '\n'.join(sorted(set(avc))[:12]))
        if alltag: soll('meldet nichts', not eigene, eigene)
        else: soll('meldet den Ablauf', any(('fertig' if art == 'geloescht' else 'kein Auftrag') in z for z in eigene), eigene)
        if n == 'dauert 35 s': soll('Android wartet das Ende ab', 0 < log.find('Werksreset: fertig') < log.find('== LAEUFT'))
    print('RESETTEST', 'FEHLGESCHLAGEN' if v.schlecht else 'BESTANDEN'); sys.exit(bool(v.schlecht))
