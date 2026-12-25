#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""android-kernel-test.py [alltag]: startet den Android-Kernel mit dem Mini-Linux in QEMU und prueft, was Android beim Start braucht:
Binder, Speicher- und Prozessverwaltung, SELinux, BPF, Dateisysteme. Der interne Speicher darf keinen Treiber haben.
Mit "alltag" den gehaerteten Kernel (out-android-alltag), dazu: KASLR, nur eigene unveraenderte Module, keine Hintertueren.
Der Kernel hat kein devtmpfs, also kein /dev/ttyAMA0: die Shell laeuft als init auf der Kernel-Konsole."""
import os, re, shutil, subprocess, sys, tempfile, time
os.environ['TMPDIR'] = tempfile.tempdir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tmp'); os.makedirs(tempfile.tempdir, exist_ok=True)
os.chdir(os.path.dirname(os.path.abspath(__file__)))
alltag = sys.argv[1:] == ['alltag']; bau = '../bau/out-android' + ('-alltag' if alltag else ''); zusatz = []; befehle = []
if alltag:
    # Ein Modul wie android/kopieren.sh es ablegt, dasselbe ohne Signatur und eins mit einem veraenderten Byte
    ablage = tempfile.TemporaryDirectory(); t = ablage.name; os.mkdir(f'{t}/m'); k = re.search(r'^CONFIG_MODULE_SIG_KEY="(.*)"$', open(f'{bau}/.config').read(), re.M)[1]
    subprocess.run(['aarch64-linux-gnu-strip', '--strip-debug', '-o', f'{t}/m/fremd.ko', f'{bau}/crypto/kpp.ko'], check=True); shutil.copy(f'{t}/m/fremd.ko', f'{t}/m/gut.ko')
    subprocess.run([f'{bau}/scripts/sign-file', 'sha256', k, k, f'{t}/m/gut.ko'], check=True)
    b = bytearray(open(f'{t}/m/gut.ko', 'rb').read()); b[len(b) // 3] ^= 1; open(f'{t}/m/veraendert.ko', 'wb').write(b)
    cpio = subprocess.run('find . | cpio -o -H newc --owner 0:0 --quiet', shell=True, cwd=t, capture_output=True, check=True).stdout; open(f'{t}/i', 'wb').write(cpio); zusatz = ['-initrd', f'{t}/i']
    befehle = ['for m in fremd veraendert gut; do insmod /m/$m.ko 2>/dev/null && echo "MODUL-$m ja" || echo "MODUL-$m nein"; done', 'mknod /run/mem c 1 1; dd if=/run/mem of=/dev/null bs=1 count=1 2>/dev/null && echo "MEM ja" || echo "MEM nein"',
        'echo 0 >/run/s/enforce 2>/dev/null; echo "ENFORCE $(cat /run/s/enforce)"; echo "SYSRQ $(cat /proc/sys/kernel/sysrq)"; dmesg | grep -E "KASLR|sync_state-probe"; ls /sys/module | grep -c -e yunluo_wecker']
q = subprocess.Popen(['qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76', '-smp', '4', '-m', '4G',
    '-display', 'none', '-serial', 'pty', '-monitor', 'none', '-no-reboot', '-nic', 'none',
    '-kernel', f'{bau}/arch/arm64/boot/Image', '-append', 'rdinit=/bin/sh', *zusatz], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
try:
    env = dict(os.environ, PORT=re.search(r'/dev/pts/\d+', q.stdout.readline()).group()); time.sleep(14)
    log = subprocess.run([sys.executable, '../werkzeuge/seriell.py', '30', 'export PATH=/bin; /bin/busybox --install -s /bin; mount -t proc p /proc; mount -t sysfs s /sys; dmesg -n 1', 'mkdir -p /run/b && mount -t binder binder /run/b && ls /run/b',
        'cat /proc/filesystems | tr "\\n" " "', 'cat /proc/pressure/memory', 'ls /sys/class/dma_heap', 'cat /proc/cgroups | cut -f1 | tr "\\n" " "',
        'mkdir -p /run/s && mount -t selinuxfs s /run/s && ls /run/s | tr "\\n" " "', 'ls /sys/class/udc /sys/class/block',
        'ls /sys/bus/platform/drivers | tr "\\n" " "', 'ls /sys/kernel/btf 2>&1; cat /proc/net/ip_tables_names /proc/sys/net/core/bpf_jit_enable',
        'dmesg | grep -iE "binder|WARNING|BUG|Oops|panic"; uname -a', *befehle], env=env, capture_output=True, text=True).stdout
finally:
    q.terminate(); q.wait()
open(f'../logs/qemu-android-kernel{"-alltag" if alltag else ""}.log', 'w').write(log)
P = {'Binder': all(re.search(rf'\b{x}\b', log) for x in ('binder', 'hwbinder', 'vndbinder', 'binder-control')),
     'Dateisysteme': all(re.search(rf'\b{x}\b', log) for x in ('ext4', 'f2fs', 'erofs', 'overlay', 'fuse', 'incremental-fs|bpf', 'pstore')),
     'Speicherdruck (PSI)': 'some avg10=' in log, 'dma-buf': re.search(r'^system', log, re.M), 'cgroups': all(x in log for x in ('cpuset', 'memory', 'freezer')),
     'SELinux': 'enforce' in log and 'policyvers' in log, 'Kartenleser fest dabei': 'mtk-msdc' in log,
     'kein UFS-Treiber': 'ufshcd' not in log, 'keine Kernelwarnung': not re.search(r'\] .*(WARNING|BUG:|Oops|panic)', log)}
if alltag: P |= {'KASLR': 'KASLR enabled' in log, 'nur eigene, unveraenderte Module': all(f'\n{x}' in log.replace('\r', '') for x in ('MODUL-fremd nein', 'MODUL-veraendert nein', 'MODUL-gut ja')),
    'kein debugfs, kein /dev/mem': 'debugfs' not in log and 'MEM nein' in log, 'SELinux nicht abschaltbar': 'ENFORCE 1' in log, 'SysRq ueber Tasten aus': 'SYSRQ 0' in log}
for n, w in P.items(): print('gut   ' if w else 'FEHLER', n)
print('ANDROID-KERNEL', 'GUT' if all(P.values()) else 'FEHLGESCHLAGEN'); sys.exit(not all(P.values()))
