#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Packt die Funkwerkzeuge (iw, wpa_supplicant, wpa_cli, iperf3, btmgmt) mit Lader und Bibliotheken in funk.tar.gz.
Vorher: grafik/hole-pakete.py iw wpasupplicant iperf3 bluez. Aufruf am Tablet: /run/funk/start PROGRAMM ..."""
import pathlib, re, shutil, subprocess, tarfile
h = pathlib.Path(__file__).resolve().parent
w = h.parent/'grafik/wurzel'
L = [w/'usr/lib/aarch64-linux-gnu', w/'lib/aarch64-linux-gnu', w/'usr/lib', w/'lib']
z = h/'paket/funk'
shutil.rmtree(h/'paket', ignore_errors=True); (z/'lib').mkdir(parents=True)
def finde(n, orte):
    for p in orte:
        if (p/n).exists(): return (p/n).resolve()
    raise SystemExit('fehlt: ' + n)
# libgcc_s laedt glibc erst beim Beenden eines Threads, es steht in keiner NEEDED-Liste.
offen, da = ['ld-linux-aarch64.so.1', 'libgcc_s.so.1'], set()
for n in ('iw', 'wpa_supplicant', 'wpa_cli', 'iperf3', 'btmgmt'):
    shutil.copy(finde(n, [w/'usr/sbin', w/'sbin', w/'usr/bin', w/'bin']), z/n); offen.append(z/n)
while offen:
    n = offen.pop()
    if isinstance(n, str):
        if n in da: continue
        da.add(n); q = finde(n, L); shutil.copy(q, z/'lib'/n)
    else: q = n
    offen += re.findall(r'NEEDED\s+(\S+)', subprocess.run(['aarch64-linux-gnu-objdump', '-p', q], capture_output=True, text=True, check=True).stdout)
for f in (z/'lib').iterdir():
    subprocess.run(['aarch64-linux-gnu-strip', '--strip-unneeded', f], check=False)
(z/'start').write_text('''#!/bin/sh
d=/run/funk; p=$1; shift
exec $d/lib/ld-linux-aarch64.so.1 --library-path $d/lib $d/$p "$@"
''')
(z/'start').chmod(0o755)
def neutral(t): t.uid = t.gid = 0; t.uname = t.gname = 'root'; t.mtime = 0; return t
with tarfile.open(h/'funk.tar.gz', 'w:gz', compresslevel=9) as t: t.add(z, 'funk', filter=neutral)
print(sorted(da)); print('Paket', round((h/'funk.tar.gz').stat().st_size / 1e6, 1), 'MB')
