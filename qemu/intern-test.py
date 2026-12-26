#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""intern-test.py: faehrt `intern` und damit android/vorstufe/intern in QEMU mit einem UFS-Geraet aus drei LUNs. LUN 2 traegt die
71 Partitionen des Tablets in klein. Danach schreibt ufs-schreibtest mit WRITE(10) und UNMAP an sd vorbei auf LUN 0 und 1.
Erfolg: LUN 0 und 1 Byte fuer Byte gleich, Geraetedateien gibt es nur fuer Androids Partitionen, dort kommt Geschriebenes an,
jede gesperrte Partition lehnt das Schreiben auch ueber eine neu angelegte Geraetedatei ab und bleibt gleich."""
import hashlib, json, os, re, subprocess, sys, time
os.chdir(os.path.dirname(os.path.abspath(__file__)))
d = 'ufs-test'; os.makedirs(d, exist_ok=True)
NAMEN = ('misc para expdb frp nvcfg nvdata vbmeta_a vbmeta_system_a vbmeta_vendor_a vbmeta_b vbmeta_system_b vbmeta_vendor_b metadata persist '
  'protect1 protect2 seccfg otp spmfw_a pi_img_a dpm_a scp_a sspm_a mcupm_a gz_a lk_a logo_a boot_a vendor_boot_a connsys_bt_a connsys_wifi_a '
  'connsys_gnss_a dtbo_a tee_a sec1 proinfo efuse nvram boot_para dram_para spmfw_b pi_img_b dpm_b scp_b sspm_b mcupm_b gz_b lk_b logo_b boot_b '
  'vendor_boot_b connsys_bt_b connsys_wifi_b connsys_gnss_b dtbo_b tee_b super gsort ffu mem oops oem_misc1 backup1 backup2 backup3 backup4 '
  'backup5 cust rescue userdata flashinfo').split()
# Auch die Startbilder beider Slots sind gesperrt, nur Androids update_engine oeffnet das andere
FREI = {'misc', 'metadata', 'super', 'userdata'}
lu = [f'{d}/i{i}.img' for i in range(3)]
for f, g in zip(lu, (4, 4, 96)): open(f, 'wb').write(os.urandom(g << 20))
subprocess.run(['/sbin/sfdisk', '-q', '--sector-size', '4096', lu[2]], text=True, check=True,
    input='label: gpt\nfirst-lba: 6\n' + ''.join(f'size=1MiB, name={n}\n' for n in NAMEN))
t = json.loads(subprocess.run(['/sbin/sfdisk', '-J', '--sector-size', '4096', lu[2]], capture_output=True, text=True, check=True).stdout)['partitiontable']['partitions']
summe = lambda b: hashlib.sha256(b).hexdigest()
def teile(): r = open(lu[2], 'rb').read(); return {p['name']: summe(r[p['start'] * 4096:(p['start'] + p['size']) * 4096]) for p in t}, summe(r[:6 * 4096])
vor, gpt = teile(); boot = [summe(open(f, 'rb').read()) for f in lu[:2]]
a = ['-device', 'ufs,serial=test,id=ufs0']
for i, f in enumerate(lu): a += ['-drive', f'if=none,id=lu{i},file={f},format=raw', '-device', f'ufs-lu,drive=lu{i},lun={i}']
q = subprocess.Popen(['qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76', '-smp', '8', '-m', '4G',
    '-display', 'none', '-serial', 'pty', '-monitor', 'none', '-no-reboot', '-nic', 'none', *a,
    '-kernel', '../bau/out-qemu/arch/arm64/boot/Image'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
try:
    env = dict(os.environ, PORT=re.search(r'/dev/pts/\d+', q.stdout.readline()).group()); time.sleep(12)
    M = '/lib/modules'
    log = subprocess.run([sys.executable, '../werkzeuge/seriell.py', '60', 'dmesg -n 1', 'mkdir -p /run/w; export TESTLAUF=1', 'intern; echo "Rueckgabe $?"',
        'ls /sys/block | tr "\\n" " "',
        'D=/sys/bus/scsi/devices/0:0:0:2/block; for p in $D/*/sd*; do n=$(sed -n s/^PARTNAME=//p $p/uevent); [ ! -b /dev/${p##*/} ] || echo "da: $n"; rm -f /run/w/d; mknod /run/w/d b $(tr : " " <$p/dev); echo neu >/run/w/x; dd if=/run/w/x of=/run/w/d bs=4096 conv=sync,fsync 2>/dev/null && echo "ging: $n"; done',
        'echo "0 0 0" >/sys/class/scsi_host/host0/scan; echo "0 0 1" >/sys/class/scsi_host/host0/scan; sleep 1',
        *[f'insmod {M}/ufs-schreibtest.ko lun={l} lba=1; rmmod ufs-schreibtest' for l in (0, 1)],
        'echo "abgelehnt: $(cat /sys/module/ufshcd_core/parameters/bringup_ro_refused)"', 'sync; sleep 1; dmesg | grep -iE "refused|schreibtest|WARNING|BUG:|Oops"'],
        env=env, capture_output=True, text=True).stdout
finally:
    q.terminate(); q.wait()
open(f'{d}/intern.log', 'w').write(log)
nach, gpt2 = teile(); ging = set(re.findall(r'^ging: (\w+)$', log, re.M)); anders = {n for n in vor if vor[n] != nach[n]}
P = {'Skript fertig': 'Rueckgabe 0' in log, 'gemeldet: 67 gesperrt': 'gesperrt: 67' in log, 'Geraetedateien nur fuer Androids Partitionen': set(re.findall(r'^da: (\w+)$', log, re.M)) == FREI,
     'nur Androids Partitionen beschreibbar': ging == FREI,
     'nur dort geaendert': anders == FREI, 'GPT gleich': gpt == gpt2, 'Boot-LUNs gleich': boot == [summe(open(f, 'rb').read()) for f in lu[:2]],
     'vier Befehle an die Boot-LUNs abgelehnt': len(re.findall(r'refused SCSI command 0x(?:2a|42)', log)) >= 4,
     'keine Kernelwarnung': not re.search(r'WARNING|BUG:|Oops', log.split('grep -iE')[-1].split('\n', 1)[-1])}
for n, w in P.items(): print('gut   ' if w else 'FEHLER', n)
print('INTERNTEST', 'BESTANDEN' if all(P.values()) else f'FEHLGESCHLAGEN ging={ging} anders={anders}'); sys.exit(not all(P.values()))
