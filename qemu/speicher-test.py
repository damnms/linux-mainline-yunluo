#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""speicher-test.py: faehrt `speicher` und `akku` in QEMU mit einem UFS-Geraet aus drei LUNs.
LUN 0 und 1 wie die Boot-LUNs (4 MiB), LUN 2 mit GPT in 4-KiB-Sektoren und den Partitionen,
die `speicher` prueft. Danach schickt das Pruefmodul ufs-schreibtest WRITE(10) und UNMAP an LUN 2 vorbei an sd; die
Schreibsperre im UFS-Kern muss beide ablehnen.
Erfolg: Vergleich wie am Tablet gleich, beide Schreibbefehle abgelehnt, kein PMIC-Schreibzugriff auf
vemc und kein Byte der drei LUNs geaendert."""
import hashlib, json, os, re, subprocess, sys, time
os.chdir(os.path.dirname(os.path.abspath(__file__)))
d = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ufs-test')
os.makedirs(d, exist_ok=True)
lu = [f'{d}/lu{i}.img' for i in range(3)]
for i, g in enumerate((4, 4, 64)):
    open(lu[i], 'wb').write(os.urandom(g << 20))
teile = [('misc', 1), ('boot_a', 8), ('boot_b', 8), ('vbmeta_a', 1), ('dtbo_a', 2), ('lk_a', 1), ('userdata', 20)]
skript = 'label: gpt\nsector-size: 4096\nfirst-lba: 6\n' + ''.join(f'size={m}MiB, name={n}\n' for n, m in teile)
subprocess.run(['/sbin/sfdisk', '-q', '--sector-size', '4096', lu[2]], input=skript, text=True, check=True)
j = subprocess.run(['/sbin/sfdisk', '-J', '--sector-size', '4096', lu[2]], capture_output=True, text=True, check=True).stdout
roh = open(lu[2], 'rb').read()
ref = [f'sdc_sektoren512 {len(roh) // 512}']
for t in json.loads(j)['partitiontable']['partitions']:
    s, g, n = t['start'], t['size'], t['name']
    ref.append(f'teil {n} {s * 8} {g * 8}')
    if n in ('boot_a', 'vbmeta_a', 'dtbo_a', 'lk_a'):
        ref.append(f'sha {n} ' + hashlib.sha256(roh[s * 4096:(s + g) * 4096]).hexdigest())
    if n == 'boot_b':
        open(f'{d}/boot_b.img', 'wb').write(roh[s * 4096:(s + g) * 4096])
ref += ['gpt_vorn ' + hashlib.sha256(roh[:6 * 4096]).hexdigest(), 'gpt_hinten ' + hashlib.sha256(roh[-5 * 4096:]).hexdigest()]
open(f'{d}/referenz.txt', 'w').write('\n'.join(ref) + '\n')
vorher = [hashlib.sha256(open(f, 'rb').read()).hexdigest() for f in lu]
a = ['-device', 'ufs,serial=test,id=ufs0']
for i, f in enumerate(lu):
    a += ['-drive', f'if=none,id=lu{i},file={f},format=raw', '-device', f'ufs-lu,drive=lu{i},lun={i}']
q = subprocess.Popen(['qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76', '-smp', '8', '-m', '4G',
    '-display', 'none', '-serial', 'pty', '-monitor', 'none', '-no-reboot', '-nic', 'none', *a,
    '-kernel', '../bau/out-qemu/arch/arm64/boot/Image'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
gut = True
try:
    env = dict(os.environ, PORT=re.search(r'/dev/pts/\d+', q.stdout.readline()).group()); time.sleep(12)
    log = ''
    for b in (['90', 'export TESTLAUF=1', 'dmesg -n 1', 'speicher'], ['30', 'akku 2', 'status', 'insmod /lib/modules/ufs-schreibtest.ko',
              'echo "abgelehnt: $(cat /sys/module/ufshcd_core/parameters/bringup_ro_refused)"',
              'dmesg | grep -iE "pmic-test|bring-up|ufs-schreibtest|ufshcd|sd 0:"']):
        r = subprocess.run([sys.executable, '../werkzeuge/seriell.py', *b], env=env, capture_output=True, text=True)
        log += r.stdout; gut &= r.returncode == 0
    open(f'{d}/log.txt', 'w').write(log)
    print('\n'.join(z for z in log.splitlines() if re.search(r'speicher: (Stufe|vemc|UFS|SCSI|sd|Schreib|abgelehnt|fertig|ABBRUCH)|akku:|Speicher:|pmic-test|bring-up|ufs-schreibtest|Write Protect|abgelehnt:|ACHTUNG', z)))
finally:
    q.terminate(); q.wait()
v = subprocess.run([sys.executable, '../werkzeuge/ufs-vergleich.py', f'{d}/log.txt', f'{d}/referenz.txt', f'{d}/boot_b.img'], capture_output=True, text=True)
print(v.stdout.strip()); gut &= v.returncode == 0
nachher = [hashlib.sha256(open(f, 'rb').read()).hexdigest() for f in lu]
print('LUNs unveraendert:', [x == y for x, y in zip(vorher, nachher)])
gut &= vorher == nachher and 'speicher: fertig' in log and 'akku: fertig' in log
pruef = {'WRITE(10) abgelehnt': 'refused SCSI command 0x2a' in log and not re.search(r'WRITE\(10\) -> 0x0\b', log),
         'UNMAP abgelehnt': 'refused SCSI command 0x42' in log and not re.search(r'UNMAP -> 0x0\b', log),
         'Laufwerk meldet Schreibschutz': 'Write Protect is on' in log,
         'vemc nicht geschrieben': not re.search(r'pmic-test: 0x(1b1c|1b2a|1e38):', log)}
print(pruef); gut &= all(pruef.values())
print('SPEICHERTEST', 'BESTANDEN' if gut else 'FEHLGESCHLAGEN'); sys.exit(not gut)
