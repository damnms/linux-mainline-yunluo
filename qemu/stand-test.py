#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""stand-test.py [laut]: Rechnung fuer den Akkustand (xiaomi-yunluo-soc.h) am PC gegen eine nachgebildete Zelle, in Sekunden
ueber Wochen. Die Zelle rechnet mit Xiaomis feinen Kurven aus tablet/fdt.dts, der Treiber sieht nur die groben aus dem DTS."""
import os, re, subprocess, sys, tempfile
os.environ['TMPDIR'] = tempfile.tempdir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tmp'); os.makedirs(tempfile.tempdir, exist_ok=True)
os.chdir(os.path.dirname(os.path.abspath(__file__)))
K = os.path.realpath('../bau/linux'); H = K + '/drivers/power/supply/xiaomi-yunluo-soc.h'
fdt = open('../tablet/fdt.dts').read(); dts = open(K + '/arch/arm64/boot/dts/mediatek/mt8781-xiaomi-yunluo.dts').read()
z = lambda t, n: [int(x, 0) for x in re.search(n + r' = <([^>]*)>', t).group(1).split()]
fein = [z(fdt, f'battery0_profile_t{i}') for i in range(5)]; anzahl = min(len(f) // 3 for f in fein)
grob = [re.findall(r'<(\d+) (\d+)>', re.search(rf'ocv-capacity-table-{i} =(.*?);', dts, re.S).group(1)) for i in range(5)]
feld = lambda name, werte: f'static const double {name}[5][{anzahl}] = {{' + ','.join('{' + ','.join(map(str, w)) + '}' for w in werte) + '};\n'
with tempfile.TemporaryDirectory() as d:
    open(d + '/kurve.h', 'w').write(f'#define KN {anzahl - 1}\n#define GN {len(grob[0])}\nstatic const int kt[5] = {{50,25,10,0,-7}};\n'
        + feld('ku', [[f[3 * i + 1] / 10 for i in range(anzahl)] for f in fein]) + feld('kr', [[f[3 * i + 2] / 10 for i in range(anzahl)] for f in fein])
        + 'static const struct power_supply_battery_ocv_table grob[5][GN] = {' + ','.join('{' + ','.join(f'{{{a},{b}}}' for a, b in g) + '}' for g in grob) + '};\n')
    os.mkdir(d + '/linux')
    for n in re.findall(r'#include <(linux/\S+)>', open(H).read()): open(f'{d}/{n}', 'w').close()
    subprocess.run(['gcc', '-O2', '-Wall', '-Wno-unused-function', '-Wno-misleading-indentation', '-fsanitize=undefined', '-I', d, '-I', 'stand', '-I', os.path.dirname(H), 'stand/stand.c', '-lm', '-o', d + '/stand'], check=True)
    r = subprocess.run([d + '/stand'] + sys.argv[1:], capture_output=True, text=True); aus = r.stdout
print(aus if len(sys.argv) > 1 else '', r.stderr, end='')
e = {m[0]: {k: float(v) for k, v in re.findall(r'(\w+)=(-?[\d.]+)', m[1])} for m in re.findall(r'^(\S+) (anzeige=.*)$', aus, re.M)}
if len(sys.argv) > 1: sys.exit()
def hoechst(n, f): return abs(e[n]['max_fehler']) <= f
pruef = {
    'Lastspruenge: Fehler hoechstens 2': hoechst('lastsprung', 2),
    'ganz entladen: Fehler hoechstens 5': all(hoechst(f'entladen{x}', 5) for x in '-0+'),
    'fuenf Tage im Schrank und 24 Stunden Tiefschlaf: hoechstens 4': hoechst('schlaf_danach', 4) and hoechst('tief', 4),
    'Neustart: Anzeige bleibt': abs(e['neustart']['anzeige'] - e['neustart']['wahr']) <= 2 and hoechst('neustart_danach', 3),
    'falscher gemerkter Wert: Spannung zaehlt': abs(e['schublade']['anzeige'] - e['schublade']['wahr']) <= 5,
    'gealterter Akku (6600 mAh): gelernt auf 5 % genau': 6270 <= e['lernen']['voll'] <= 6930 and hoechst('lernen', 6),
    'voll geladen: 100 %, danach ohne Sprung': e['voll']['anzeige'] == 100 and e['voll_steht']['anzeige'] == 100 and hoechst('voll_ab', 4),
    '0 Grad: hoechstens 4, -7 Grad: hoechstens 8': hoechst('kalt0', 4) and hoechst('kalt-7', 8),
    'Rueckfall ohne Zaehler: hoechstens 25, leer ist leer': hoechst('ohne_zaehler_tief', 25) and e['ohne_zaehler_tief']['anzeige'] <= 2,
    'nirgends mehr als 1 % auf einmal': all(v['sprung'] <= 1 for v in e.values()),
}
for k, v in pruef.items(): print(('ok    ' if v else 'FEHLT ') + k)
gut = all(pruef.values()) and not r.stderr and r.returncode == 0
print('STANDTEST', 'BESTANDEN' if gut else 'FEHLGESCHLAGEN'); sys.exit(not gut)
