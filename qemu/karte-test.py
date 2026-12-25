#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""karte-test.py: faehrt `karte` in QEMU mit einer SD-Karte (1 GiB, MBR, FAT32 und ext4).
Lesen darf kein Byte aendern, `karte loeschen` ohne `ja` auch nicht. `karte loeschen ja` muss die
Partitionen entfernen und einen fehlerfreien Schreibtest melden. Der UFS-Platzhalter (virtio) bleibt unberuehrt."""
import hashlib, os, re, subprocess, sys, time
os.chdir(os.path.dirname(os.path.abspath(__file__)))
d = 'karte-test'; os.makedirs(d, exist_ok=True)
sd, fremd = f'{d}/sd.img', f'{d}/fremd.img'
def lauf(*a, **k): return subprocess.run(a, check=True, capture_output=True, text=True, **k).stdout
for f, g in ((sd, 1024), (fremd, 32)):
    if os.path.exists(f): os.unlink(f)
    open(f, 'wb').truncate(g << 20)
open(fremd, 'r+b').write(os.urandom(1 << 20))
lauf('/sbin/sfdisk', '-q', sd, input='label: dos\nstart=2048, size=512MiB, type=c\ntype=83\n')
os.makedirs(f'{d}/inhalt/ordner', exist_ok=True); open(f'{d}/inhalt/ordner/probe.txt', 'w').write('probe\n')
lauf('/sbin/mkfs.vfat', '-F', '32', '-n', 'TESTFAT', '--offset', '2048', sd, str(512 * 1024))
lauf('/sbin/mke2fs', '-q', '-t', 'ext4', '-L', 'testext', '-d', f'{d}/inhalt', '-E', f'offset={513 << 20}', sd, '500M')
def summe(f): return hashlib.file_digest(open(f, 'rb'), 'sha256').hexdigest()
vorher, fremd_vorher = summe(sd), summe(fremd)
q = subprocess.Popen(['qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76', '-smp', '4', '-m', '4G',
    '-display', 'none', '-serial', 'pty', '-monitor', 'none', '-no-reboot', '-nic', 'none',
    '-device', 'sdhci-pci', '-drive', f'if=none,id=sd,file={sd},format=raw', '-device', 'sd-card,drive=sd',
    '-device', 'ufs,serial=test,id=ufs0', '-drive', f'if=none,id=lu,file={fremd},format=raw', '-device', 'ufs-lu,drive=lu,lun=0',
    '-kernel', '../bau/out-qemu/arch/arm64/boot/Image'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
def konsole(*b):
    r = subprocess.run([sys.executable, '../werkzeuge/seriell.py', *b], env=env, capture_output=True, text=True)
    global log, gut
    log += r.stdout; gut &= r.returncode == 0
    return r.stdout
log = ''; gut = True; pruef = {}
try:
    env = dict(os.environ, PORT=re.search(r'/dev/pts/\d+', q.stdout.readline()).group()); time.sleep(12)
    a = konsole('120', 'export TESTLAUF=1', 'dmesg -n 1', 'karte loeschen ja', 'karte')
    b = konsole('30', 'karte loeschen', 'sync'); time.sleep(1)
    pruef['ohne Karte wird nichts geloescht'] = 'ABBRUCH: keine microSD eingebunden' in a
    pruef['Karte erkannt und gelesen'] = 'karte: fertig' in a and 'ordner' in a and 'probe.txt' in a
    pruef['Regler wie am Tablet'] = 'vmch 2900000 disabled, vmc 2900000 disabled' in a
    pruef['FAT und ext4 erkannt'] = all(x in a for x in ('p1 vfat', 'p2 ext4'))
    pruef['ohne ja wird nichts geloescht'] = 'ABBRUCH: Aufruf' in b
    pruef['Karte nach dem Lesen unveraendert'] = summe(sd) == vorher
    c = konsole('180', 'karte loeschen ja', 'ls /sys/block/mmcblk0', 'karte aus', 'dmesg | grep -E "WARNING|BUG|Oops"')
    pruef['Schreibtest gut'] = 'KARTE GUT' in c and c.count('geschrieben und gleich gelesen') == 3
    pruef['Partitionen weg'] = 'mmcblk0p1' not in c.split('KARTE GUT')[-1].split('karte aus')[0]
    pruef['Kartenleser entladen'] = 'karte: aus' in c
    pruef['keine Kernelwarnung'] = not re.search(r'\] .*(WARNING|BUG|Oops)', c)
    pruef['fremdes Laufwerk unveraendert'] = summe(fremd) == fremd_vorher
finally:
    q.terminate(); q.wait(); open(f'{d}/log.txt', 'w').write(log)
print('\n'.join(z for z in log.splitlines() if z.startswith('karte: ')))
for n, w in pruef.items(): print('gut   ' if w else 'FEHLER', n)
gut &= len(pruef) == 11 and all(pruef.values())
print('KARTENTEST', 'BESTANDEN' if gut else 'FEHLGESCHLAGEN'); sys.exit(not gut)
