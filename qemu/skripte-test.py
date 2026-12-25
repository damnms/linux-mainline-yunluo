#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Faehrt die Stufenskripte ueber seriell.py, so wie spaeter am Tablet."""
import os, re, subprocess, sys, time
os.chdir(os.path.dirname(os.path.abspath(__file__)))
q = subprocess.Popen(['qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76', '-smp', '8', '-m', '4G',
    '-display', 'none', '-serial', 'pty', '-monitor', 'none', '-no-reboot', '-nic', 'none',
    '-kernel', '../bau/out-qemu/arch/arm64/boot/Image'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
try:
    env = dict(os.environ, PORT=re.search(r'/dev/pts/\d+', q.stdout.readline()).group()); time.sleep(12)
    for b in (['60', 'export TESTLAUF=1', 'dmesg -n 1', 'grafik 3'], ['60', 'grafik 4'], ['60', 'touch-start', 'finger 16']):
        r = subprocess.run([sys.executable, '../werkzeuge/seriell.py', *b], env=env, capture_output=True, text=True); print(r.stdout, r.stderr, 'rc', r.returncode)
    q.kill(); q.wait(); r = subprocess.run([sys.executable, '../werkzeuge/seriell.py', '3', 'status'], env=env, capture_output=True, text=True); print('nach Ausfall:', r.returncode, r.stderr[-200:])
finally:
    if q.poll() is None: q.terminate()
