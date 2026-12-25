#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Packt das Mesa-Testpaket: Programm, Lader und alle benoetigten Bibliotheken in einen Ordner."""
import pathlib, re, shutil, subprocess, tarfile
h = pathlib.Path(__file__).resolve().parent
L = [h/'wurzel/usr/lib/aarch64-linux-gnu', h/'wurzel/lib/aarch64-linux-gnu', h/'wurzel/usr/lib', h/'wurzel/lib']
z = h/'paket/grafik'
shutil.rmtree(h/'paket', ignore_errors=True); (z/'lib').mkdir(parents=True)
W = ['-I'+str(h/'wurzel/usr/include'), '-L'+str(L[0]), '-Wl,--allow-shlib-undefined']
subprocess.run(['aarch64-linux-gnu-gcc', '-O2', '-Wall', '-Wextra', *W, '-o', z/'bild', h/'quelle/bild.c', '-lEGL', '-lGLESv2'], check=True)
def finde(n):
    for p in L:
        if (p/n).exists(): return (p/n).resolve()
    raise SystemExit('fehlt: '+n)
offen, da = [z/'bild', 'libEGL_mesa.so.0', 'ld-linux-aarch64.so.1'], set()
while offen:
    n = offen.pop()
    if isinstance(n, str):
        if n in da: continue
        da.add(n); q = finde(n); shutil.copy(q, z/'lib'/n)
    else: q = n
    offen += re.findall(r'NEEDED\s+(\S+)', subprocess.run(['aarch64-linux-gnu-objdump', '-p', q], capture_output=True, text=True, check=True).stdout)
for f in (z/'lib').iterdir():
    subprocess.run(['aarch64-linux-gnu-strip', '--strip-unneeded', f], check=False)
(z/'mesa.json').write_text('{"file_format_version":"1.0.0","ICD":{"library_path":"libEGL_mesa.so.0"}}\n')
(z/'start').write_text('''#!/bin/sh
# Grafiktest mit Mesa. Parameter gehen an "bild".
d=$(cd "$(dirname "$0")" && pwd)
export __EGL_VENDOR_LIBRARY_FILENAMES=$d/mesa.json MESA_SHADER_CACHE_DISABLE=true
exec $d/lib/ld-linux-aarch64.so.1 --library-path $d/lib $d/bild "$@"
''')
(z/'start').chmod(0o755)
def neutral(t): t.uid = t.gid = 0; t.uname = t.gname = 'root'; t.mtime = 0; return t
with tarfile.open(h/'grafik.tar.gz', 'w:gz', compresslevel=9) as t: t.add(z, 'grafik', filter=neutral)
print(sorted(da)); print('Paket', (h/'grafik.tar.gz').stat().st_size >> 20, 'MiB')
