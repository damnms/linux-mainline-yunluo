#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""modul-reihenfolge.py BAU...: laedt yunluo-module.sh jedes Modul erst nach denen, die es braucht? BAU ist ein Bauordner, zum Beispiel
bau/out-android-alltag, davor auf Wunsch das Skript, zum Beispiel android/recovery/module.sh. "liste SKRIPT" nennt nur die Module. insmod loest keine Abhaengigkeiten auf, ein Modul an der falschen Stelle fehlt nach dem Start."""
import os, re, subprocess, sys
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FUNK = {'isee', 'isee-rpmb'}    # aus treiber/, nicht aus dem Kernel
liste = sys.argv[1:2] == ['liste']; args = sys.argv[1 + liste:]; name = args.pop(0) if args and args[0].endswith('.sh') else 'android/geraet/init/yunluo-module.sh'
skript = re.sub(r'^\s*#.*', '', open(f'{W}/{name}').read(), flags=re.M)
folge = []
for z in skript.splitlines():
    if m := re.search(r'for m in ([^;]+); do lade \$m', z): folge += m[1].split()
    else: folge += re.findall(r'(?<![\w-])lade (?!\(\))([a-z0-9][\w-]*)', z)
assert len(folge) > (20 if 'recovery' in name else 40), folge
if liste: print('\n'.join(folge)); sys.exit()
schlecht = 0
for bau in args:
    ko = {os.path.basename(f)[:-3].replace('-', '_'): os.path.join(d, f) for d, _, fs in os.walk(bau) for f in fs if f.endswith('.ko') and 'module' not in d.split(os.sep)}
    geladen = set(); n = 0
    for m in folge:
        if m in FUNK: continue
        k = m.replace('-', '_')
        if k not in ko: print(f'{bau}: {m} fehlt im Bau'); schlecht = 1; continue
        d = subprocess.run(['/usr/sbin/modinfo', '-F', 'depends', ko[k]], check=True, capture_output=True, text=True).stdout.strip()
        for x in filter(None, d.replace('-', '_').split(',')):
            if x not in geladen: print(f'{bau}: {m} braucht {x}, das kommt erst spaeter oder nie'); schlecht = 1
        if k in geladen: print(f'{bau}: {m} steht zweimal da'); schlecht = 1
        geladen.add(k); n += 1
    print(f'{bau}: {n} Module geprueft')
sys.exit(schlecht)
