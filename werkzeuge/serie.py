#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""serie.py: prueft, ob die drei Reihen in patches-yunluo/ (mainline, local, android, in dieser
Reihenfolge) auf dem Stand von HEAD genau den Arbeitsbaum bau/linux ergeben.
serie.py schreiben: schreibt die Reihen vorher neu, mit git format-patch aus den Zweigen yunluo-7.4-v20-mainline,
    yunluo-7.4-v20-local und yunluo-7.4-v20 (alles) im Kernelordner yunluo-linux neben dem Projektordner.
    ZWEIG=name nimmt name-mainline, name-local und name, KERNEL=ordner einen anderen Kernelordner.
serie.py holen: bringt bau/linux auf den Stand der Reihen; fasst nur Dateien an, die abweichen.
Arbeitet mit einem eigenen Index, der echte Index bleibt unberuehrt."""
import glob, os, shutil, subprocess, sys, tempfile
os.environ['TMPDIR'] = tempfile.tempdir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tmp'); os.makedirs(tempfile.tempdir, exist_ok=True)
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
B = 'bau/linux'; P = os.path.abspath('patches-yunluo'); K = os.environ.get('KERNEL', os.path.abspath('../yunluo-linux'))
Z = os.environ.get('ZWEIG', 'yunluo-7.4-v20'); REIHEN = {'mainline': Z + '-mainline', 'local': Z + '-local', 'android': Z}
ablage = tempfile.TemporaryDirectory(); tmp = ablage.name; env = dict(os.environ, GIT_INDEX_FILE=os.path.join(tmp, 'index'))
def git(*a, ein=None, e=env, b=B):
    r = subprocess.run(['git', '-C', b, *a], input=ein, capture_output=True, env=e)
    if r.returncode: sys.exit(f"git {' '.join(a[:3])}: {r.stderr.decode()[:600]}")
    return r.stdout
def baum(): return git('write-tree').decode().strip()
befehl = sys.argv[1] if len(sys.argv) > 1 else ''
if befehl not in ('', 'schreiben', 'holen'): sys.exit(__doc__)
if befehl == 'schreiben':
    vor = git('rev-parse', 'HEAD').decode().strip()
    for r, zweig in REIHEN.items():
        shutil.rmtree(f'{P}/{r}', ignore_errors=True)
        git('format-patch', '-q', '--zero-commit', '--no-signature', '--abbrev=9', '-o', f'{P}/{r}', f'{vor}..{zweig}', b=K, e=os.environ); vor = zweig
git('read-tree', 'HEAD'); zahl = []
for r in REIHEN:
    liste = sorted(glob.glob(f'{P}/{r}/*.patch')); zahl.append(f'{r} {len(liste)}')
    git('apply', '--cached', '--whitespace=nowarn', *liste)
soll = baum()
# Baum des Arbeitsverzeichnisses, neue Dateien eingeschlossen
git('read-tree', 'HEAD'); git('add', '-A', '.'); ist = baum()
if befehl == 'holen' and ist != soll:
    git('read-tree', soll)
    for z in git('diff', '--name-status', '--no-renames', ist, soll).decode().splitlines():
        art, pfad = z.split('\t'); print(art, pfad)
        if art == 'D': os.remove(os.path.join(B, pfad))
        else: git('checkout-index', '-f', '--', pfad)
    git('add', '-A', '.'); ist = baum()
diff = git('diff', '--stat', soll, ist, e=os.environ).decode()
n = len(git('diff', '--name-only', 'HEAD', ist, e=os.environ).split())
print(diff or f"{', '.join(zahl)} Patches, {n} Dateien, 0 Abweichungen"); sys.exit(bool(diff))
