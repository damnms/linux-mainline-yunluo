#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""start.py IMAGE LOG BILD.ppm [--dtb X] [--append S] [--nach MUSTER BEFEHL]... [--ende MUSTER]
Startet QEMU, tippt Befehle in die serielle Konsole und speichert Log und Framebuffer."""
import argparse, os, re, select, socket, struct, subprocess, sys, tempfile, time
os.environ['TMPDIR'] = tempfile.tempdir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tmp'); os.makedirs(tempfile.tempdir, exist_ok=True)
p = argparse.ArgumentParser()
p.add_argument('image'); p.add_argument('log'); p.add_argument('bild')
p.add_argument('--dtb'); p.add_argument('--append'); p.add_argument('--befehl', action='append', default=[])
p.add_argument('--danach', action='append', default=[], help='Befehle nach dem zweiten Start')
p.add_argument('--beendet', action='store_true', help='Erfolg = QEMU beendet sich selbst durch Neustart')
p.add_argument('--ende', default='TESTENDE'); p.add_argument('--zeit', type=int, default=120)
a = p.parse_args()
sock = f'{tempfile.gettempdir()}/qmon-{os.getpid()}'
c = ['qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76', '-smp', '8', '-m', '4G',
     '-display', 'none', '-serial', 'stdio', '-monitor', f'unix:{sock},server,nowait', *([] if a.danach else ['-no-reboot']), '-nic', 'none', '-kernel', a.image]
if a.dtb: c += ['-dtb', a.dtb]
if a.append: c += ['-append', a.append]
q = subprocess.Popen(c, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
puf = b''; t0 = time.time(); offen = list(a.befehl); bereit = False; gut = False
while time.time() - t0 < a.zeit:
    if select.select([q.stdout], [], [], 0.5)[0]:
        d = os.read(q.stdout.fileno(), 65536)
        if not d: q.wait(10); gut = a.beendet; break
        puf += d
    if not bereit and b'mini: fertig' in puf and b'# ' in puf.split(b'mini: fertig')[-1]:
        bereit = True; time.sleep(3)
        for b in offen: q.stdin.write(b.encode() + b'\n'); q.stdin.flush(); time.sleep(0.3)
    if a.danach and puf.count(b'Booting Linux on') == 2 and b'mini: fertig' in puf.split(b'Booting Linux on')[-1]:
        time.sleep(3)
        for b in a.danach: q.stdin.write(b.encode() + b'\n'); q.stdin.flush(); time.sleep(0.3)
        a.danach = []
    if re.search(rb'^' + a.ende.encode(), puf, re.M): gut = True; break
def monitor(s):
    m = socket.socket(socket.AF_UNIX); m.connect(sock); m.settimeout(5)
    time.sleep(.3); m.recv(4096); m.sendall(s.encode() + b'\n'); time.sleep(2); m.close()
if q.poll() is None:
    roh = sock + '.roh'; monitor(f'pmemsave 0xfec1d000 {1200*2000*4} "{roh}"')
    b = open(roh, 'rb').read(); os.unlink(roh)
    rgb = bytearray(1200*2000*3); rgb[0::3], rgb[1::3], rgb[2::3] = b[2::4], b[1::4], b[0::4]
    open(a.bild, 'wb').write(b'P6 1200 2000 255\n' + bytes(rgb))
    print('Framebuffer: Alpha-Werte', sorted(set(b[3::4])), 'helle Bildpunkte', sum(1 for x in b[1::4] if x > 100))
    q.terminate()
q.wait(); open(a.log, 'wb').write(puf)
if os.path.exists(sock): os.unlink(sock)
print('Ende erreicht' if gut else 'ENDE NICHT ERREICHT', f'nach {time.time()-t0:.0f} s'); sys.exit(not gut)
