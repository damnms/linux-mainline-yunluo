#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""selinux-pruefen.py [user] [userdebug]: Regeln und Dateilabels dieses Projekts pruefen, ohne Soong und ohne den Bau zu veraendern.
Nimmt die Befehle aus dem letzten Android-Bau, setzt Bauart und Geraetebaum (android/geraet) ein und schreibt nach logs/selinux-BAUART.
LINEAGE=ORDNER: LineageOS-Baum, Vorgabe lineage neben dem Projektordner.
Geprueft: alle neverallow-Regeln, der Vendor-Teil fuer sich (er darf nur oeffentliche Typen benutzen), permissive Domaenen, Labels."""
import glob, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
P = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); L = os.environ.get('LINEAGE', os.path.abspath(P + '/../lineage'))
Z = 'out-mainline/soong/.intermediates/system/sepolicy/'; B = 'out-mainline/host/linux-x86/bin/'; G = 'device/xiaomi/yunluo_mainline/'
TEILE = {'alles': 'sepolicy_neverallows.checkpolicy.conf', 'analyse': 'sepolicy_neverallows.sepolicy_analyze.conf', 'vendor': 'vendor_sepolicy.conf'}
os.chdir(L); befehl = {}
for n in glob.glob('out-mainline/soong/build.lineage_yunluo_mainline.*.ninja'):
    r = subprocess.run(['grep', '-aA1', '^rule m\\.\\(sepolicy_neverallows\\.[a-z_]*\\|vendor_sepolicy\\)\\.conf_android_common[a-z_]*\\.conf$', n], capture_output=True, text=True).stdout
    for m in re.finditer(r'^rule m\.(\S+?)_android_common\S*\n\s+command = (.*)$', r, re.M): befehl[m[1]] = m[2]
def lauf(c, **k): return subprocess.run(c, shell=True, capture_output=True, text=True, **k)
def pruefe(art):
    w = f'{P}/logs/selinux-{art}'; os.makedirs(w, exist_ok=True); fehler = []
    def baue(t):
        c = befehl[TEILE[t]]
        if c.endswith('.sh'): c = open(c).read().split('set -eu', 1)[1]
        c = c.replace('$$', '$'); ziel = re.search(r' >  (\S+) &&', c)[1]; z = f'{w}/{t}.conf'; leer = f'{w}/{t}.leer'
        c = re.sub(r'echo > (\S+)/newline', f'echo > {leer}', c); c = re.sub(r'out-mainline\S*/newline', leer, c)
        c = c.replace(ziel, z).replace(G, f'{P}/android/geraet/'); c = re.sub(r'target_build_variant=\w+', f'target_build_variant={art}', c)
        c = c.replace('out-mainline/host/linux-x86/bin/sepolicy_filter_neverallow', B + 'sepolicy_filter_neverallow')
        r = lauf(c)
        if r.returncode: fehler.append(f'{t}: {r.stderr[-600:]}')
        return z
    with ThreadPoolExecutor(3) as p: conf = dict(zip(TEILE, p.map(baue, TEILE)))
    if fehler: return art, fehler, ''
    with ThreadPoolExecutor(2) as p:
        a = p.submit(lauf, f'{B}checkpolicy -M -c 30 -o {w}/policy {conf["alles"]}'); v = p.submit(lauf, f'{B}checkpolicy -C -M -c 30 -o {w}/vendor.cil {conf["vendor"]}')
        for n, r in (('neverallow', a.result()), ('Vendor-Teil', v.result())):
            if r.returncode: fehler.append(f'{n}: {(r.stderr + r.stdout)[-3000:]}')
    if fehler: return art, fehler, ''
    r = lauf(f'{B}sepolicy-analyze {w}/policy neverallow -w -f {conf["analyse"]}')
    if r.returncode or r.stdout.strip(): fehler.append(f'sepolicy-analyze: {r.stdout[-1500:]}{r.stderr[-500:]}')
    fc = [f'{P}/android/geraet/{x}' for x in ('sepolicy/vendor/file_contexts', 'tee/sepolicy/file_contexts', 'widevine/sepolicy/file_contexts')]
    r = lauf(f'cat {" ".join(fc)} > {w}/fc && {B}checkfc {w}/policy {w}/fc')
    if r.returncode: fehler.append(f'Labels: {r.stderr[-600:]}')
    return art, fehler, ' '.join(lauf(f'{B}sepolicy-analyze {w}/policy permissive').stdout.split()) or 'keine'
arten = sys.argv[1:] or ['user', 'userdebug']
assert set(TEILE.values()) <= set(befehl), f'Befehle fehlen im Bau: {set(TEILE.values()) - set(befehl)}'
with ThreadPoolExecutor(2) as p: erg = list(p.map(pruefe, arten))
for art, f, perm in erg:
    print(f'GUT    {art}: neverallow, Vendor-Teil, Labels; permissive Domaenen: {perm}' if not f else f'FEHLER {art}\n' + '\n'.join(f))
sys.exit(any(f for _, f, _ in erg))
