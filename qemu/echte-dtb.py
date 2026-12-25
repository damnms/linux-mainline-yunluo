#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""echte-dtb.py [BAU]: startet das Tablet-Image (BAU, Vorgabe out) mit der echten Bootloader-DTB und liest den Kernel-Log aus dem RAM.
Laeuft bewusst nur bis zum Interrupt-Controller: die Tablet-Hardware gibt es in QEMU nicht."""
import os, re, socket, subprocess, sys, tempfile, time
os.environ['TMPDIR'] = tempfile.tempdir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tmp'); os.makedirs(tempfile.tempdir, exist_ok=True)
os.chdir(os.path.dirname(os.path.abspath(__file__)))
S = f'{tempfile.gettempdir()}/echt-{os.getpid()}'
q = subprocess.Popen(['qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76', '-smp', '8', '-m', '4G',
    '-display', 'none', '-serial', 'none', '-monitor', f'unix:{S},server,nowait', '-no-reboot', '-nic', 'none',
    '-kernel', f'../bau/{sys.argv[1] if len(sys.argv) > 1 else "out"}/arch/arm64/boot/Image', '-dtb', '../tablet/fdt.dtb'], stderr=subprocess.PIPE)
time.sleep(8)
m = socket.socket(socket.AF_UNIX); m.connect(S); time.sleep(.3); m.recv(4096)
m.sendall(f'pmemsave 0x40000000 0x8000000 "{S}.roh"\n'.encode()); time.sleep(4); m.close(); q.terminate()
print(q.communicate()[1].decode()[:500])
d = open(S + '.roh', 'rb').read(); os.unlink(S + '.roh')
# Seriennummer: nur zeigen, ob sie angekommen ist, nie den Wert. Einmal steht sie in der DTB des Bootloaders, einmal in der eingebetteten
m = re.search(rb'^([0-9A-Za-z]{8,31})\0$', subprocess.run(['fdtget', '-t', 's', '../tablet/fdt.dtb', '/firmware/android', 'serialno'], capture_output=True).stdout.strip() + b'\0')
if m: print('Seriennummer im Speicher:', len(re.findall(re.escape(m[1]) + rb'\0', d)), 'mal, im Kernel-Log:', 'ja' if re.search(rb'embedded-dtb[^\0]*' + re.escape(m[1]), d) else 'nein')
# Jede Meldung liegt im Ringpuffer als 8 Byte Kennung + Text.
muster = re.compile(rb'(?:embedded-dtb: (?:boot|watch)|Machine model: X|OF: reserved mem: 0x0|Kernel panic - not|Internal error: |Booting Linux on physical CPU 0x|Unable to handle kernel|Root IRQ handler: gic|psci: PSCIv1|GICv3: \\d|Kernel command line: |Unhandled fault|pc : )[\x20-\x7e]*')
gesehen = []
for t in muster.findall(d):
    t = t.decode()
    if '%' not in t and t not in gesehen: gesehen.append(t); print(t[:190])
