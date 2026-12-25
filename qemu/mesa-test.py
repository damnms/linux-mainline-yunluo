#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Uebertraegt das Grafikpaket ueber eine virtuelle serielle Leitung und startet es ohne GPU (Softwaremodus)."""
import os, re, socket, subprocess, sys, tempfile, time
os.environ['TMPDIR'] = tempfile.tempdir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tmp'); os.makedirs(tempfile.tempdir, exist_ok=True)
os.chdir(os.path.dirname(os.path.abspath(__file__)))
S = f'{tempfile.gettempdir()}/mesa-{os.getpid()}'
q = subprocess.Popen(['qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76', '-smp', '8', '-m', '4G', '-accel', 'tcg,thread=multi',
    '-display', 'none', '-serial', 'pty', '-monitor', f'unix:{S},server,nowait', '-no-reboot', '-nic', 'none',
    '-kernel', '../bau/out-qemu/arch/arm64/boot/Image'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
try:
    port = re.search(r'/dev/pts/\d+', q.stdout.readline()).group(); print('Leitung', port, flush=True)
    env = dict(os.environ, PORT=port); time.sleep(15)
    lauf = lambda *a: subprocess.run([sys.executable, *a], env=env, capture_output=True, text=True)
    print(lauf('../werkzeuge/seriell.py', '3', 'bleib', 'dmesg -n 1', 'stty -F /dev/ttyAMA0 115200').stdout[-300:])
    r = lauf('../werkzeuge/senden.py', '../grafik/grafik.tar.gz', '/tmp/g.tgz'); print(r.stdout, r.stderr, flush=True)
    if r.returncode: sys.exit(1)
    print(lauf('../werkzeuge/seriell.py', '400', 'cd /tmp && tar xzf g.tgz && rm g.tgz; grafik/start --software --bilder 5; grafik/start --software --last 1; echo Rueckgabe $?').stdout, flush=True)
    m = socket.socket(socket.AF_UNIX); m.connect(S); time.sleep(.3); m.recv(4096)
    m.sendall(f'pmemsave 0xfec1d000 {1200*2000*4} "{S}.roh"\n'.encode()); time.sleep(2); m.close()
    b = open(S + '.roh', 'rb').read(); os.unlink(S + '.roh')
    rgb = bytearray(1200*2000*3); rgb[0::3], rgb[1::3], rgb[2::3] = b[2::4], b[1::4], b[0::4]
    open('mesa.ppm', 'wb').write(b'P6 1200 2000 255\n' + bytes(rgb))
finally:
    q.terminate(); q.wait()
    if os.path.exists(S): os.unlink(S)
