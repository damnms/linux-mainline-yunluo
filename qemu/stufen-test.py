#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""stufen-test.py [LOG]: prueft in QEMU das Umschalten der GPU-Stufen mit den echten Takt-, Regler-, OPP-
und Panfrost-Quellen (bau/pruefung/gpu-stufen-test.c). Die Taktregister liegen im RAM und sind wie am
Tablet vorbelegt (MAINPLL 2184 MHz, MFGPLL 390 MHz), ebenso die drei Spannungs-Fuses bei 1100, 700 und 390 MHz. Aus dem Log wird jeder Schreibzugriff nachgerechnet:
die Spannung muss zu jedem Zeitpunkt fuer den Takt reichen, die GPU steht waehrend des PLL-Wechsels auf
26 MHz, und ausser vgpu und vsram_gpu wird kein PMIC-Register beruehrt."""
import os, re, signal, subprocess, sys, time
os.chdir(os.path.dirname(os.path.abspath(__file__)))
BASIS = 0x90000000
START = {0x50: 1 << 23 | 1 << 18, 0x1268: 1, 0x126c: 2 << 24 | 0xf0000, 0x1274: 1, 0x1340: 0xff800001, 0x1344: 0x150000, 0x134c: 1}
# Je Fuse: MHz ab Bit 8, Spannung in Schritten von 6250 uV. Daraus rechnet der Treiber die Spannungen in STUFEN
FUSES = {0x75c0: 1100 << 8 | 128, 0x75c4: 700 << 8 | 100, 0x75c8: 390 << 8 | 92}
STUFEN = {390: 575000, 493: 593750, 596: 612500, 700: 625000, 801: 675000, 880: 706250, 962: 743750}
q = subprocess.Popen(['qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76', '-smp', '8', '-m', '4G',
    '-display', 'none', '-serial', 'pty', '-monitor', 'none', '-no-reboot', '-nic', 'none',
    *[x for a, w in (START | FUSES).items() for x in ('-device', f'loader,addr={BASIS + a:#x},data={w:#x},data-len=4')],
    '-kernel', '../bau/out-qemu/arch/arm64/boot/Image'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
log = ''; teile = {}
D = 'D=$(ls -d /sys/class/devfreq/*gpu*)'; L = '/sys/module/gpu_stufen_test/parameters/last'
def sende(name, sek, *b):
    global log
    r = subprocess.run([sys.executable, '-I', '../werkzeuge/seriell.py', str(sek), '; '.join(b).replace('&;', '&')], env=env, capture_output=True, text=True)
    teile[name] = r.stdout; log += r.stdout
    if r.returncode: raise RuntimeError(f'{name}: {r.stderr.strip()}')
try:
    signal.signal(signal.SIGTERM, lambda *_: sys.exit('beendet'))
    env = dict(os.environ, PORT=re.search(r'/dev/pts/\d+', q.stdout.readline()).group()); time.sleep(8)
    sende('laden', 20, 'export TESTLAUF=1', 'dmesg -n 1', *[f'insmod /lib/modules/{m}.ko' for m in ('pwrap-test', 'mfd-core', 'mt6397', 'mt6358-regulator', 'gpu-sched')],
          'echo MARKE laden >/dev/kmsg', 'insmod /lib/modules/gpu-stufen-test.ko', D, 'echo start $(cat $D/governor)', 'echo powersave >$D/governor', 'sleep 1', 'takt')
    sende('sperre', 15, 'takt 493', 'takt frei 962', 'takt 1003', 'takt pruefen', 'takt 596')
    for m in STUFEN: sende(f's{m}', 15, f'echo MARKE {m} >/dev/kmsg', f'takt {m}')
    sende('aus', 20, 'echo MARKE aus >/dev/kmsg', 'takt aus')
    sende('frei', 15, 'echo MARKE frei >/dev/kmsg', 'takt frei 962', D, f'echo 1 >{L}', 'sleep 1', 'echo last $(cat $D/cur_freq)',
          f'echo 0 >{L}', 'sleep 1', 'echo leer $(cat $D/cur_freq) $(cat $D/device/power/runtime_status)')
    # Bremse wie bei 75 Grad: hoechste Kuehlstufe, danach wieder frei
    sende('warm', 15, 'echo MARKE warm >/dev/kmsg', D, 'K=$(grep -l devfreq /sys/class/thermal/cooling_device*/type | head -n1); K=${K%/type}',
          f'echo 1 >{L}', 'sleep 1', 'cat $K/max_state >$K/cur_state', 'sleep 1', 'echo gebremst $(cat $D/cur_freq)',
          'echo 0 >$K/cur_state', 'sleep 1', 'echo wieder $(cat $D/cur_freq)')
    # Standby aus voller Last
    # Die Konsole legt im Schlaf auf, darum losgeloest wie bei schlaf
    sende('schlaf', 15, 'echo MARKE schlaf >/dev/kmsg', 'insmod /lib/modules/yunluo-wecker.ko', D, 'echo Vorher $(cat $D/cur_freq)',
          "setsid sh -c 'sleep 1; echo 3 >/sys/module/yunluo_wecker/parameters/sekunden; echo freeze >/sys/power/state' </dev/null >/dev/null 2>&1 &")
    time.sleep(7)
    sende('wach', 15, 'export TESTLAUF=1', 'dmesg -n 1', 'echo MARKE wach >/dev/kmsg', 'cat /sys/power/suspend_stats/success', D, 'echo nachher $(cat $D/cur_freq)',
          f'echo 0 >{L}', 'sleep 1', 'takt aus')
    sende('ende', 15, 'dmesg | grep -E "MARKE|takt-test|pmic-test|takt:|Oops|BUG|WARNING|Call trace|underflow|opp|devfreq|gpu-stufen"')
except RuntimeError as e: print('ABGEBROCHEN', e); teile.setdefault('ende', '')
finally:
    q.terminate(); q.wait()
open(sys.argv[1] if len(sys.argv) > 1 else '../logs/qemu-stufen.log', 'w').write(log)

# Nachrechnen
fehler = []; marke = 'vor'; reg = dict(START); vgpu = 42 * 6250 + 500000; vsram = vgpu; an = None
stufen = {}; pmic = {}; mainpll = 0; wechsel = 0; hoechste = 0
def pll(): return (reg[0x126c] & 0x3fffff) * 26 / 16384 / (1 << (reg[0x126c] >> 24 & 7))
def gpu(): return pll() if reg[0x50] >> 18 & 1 else (26 if not reg[0x50] >> 16 & 3 else 364)
def noetig(f): return next((v for m, v in STUFEN.items() if f <= m + .01), 10**9)
for z in teile['ende'].splitlines():
    if m := re.search(r'MARKE (\w+)', z): marke = m[1]; continue
    if m := re.search(r'takt-test: 0x(\w+): 0x(\w+)', z):
        a, w = int(m[1], 16), int(m[2], 16)
        if a in (0x1340, 0x1344, 0x134c): mainpll += 1
        if a == 0x126c and w & 0x7ffffff != reg[a] & 0x7ffffff:
            wechsel += 1
            if reg[0x50] >> 18 & 1: fehler.append(f'{marke}: PLL geaendert, waehrend die GPU daran haengt')
        reg[a] = w
    elif m := re.search(r'pmic-test: 0x(\w+): 0x(\w+) -> 0x(\w+)', z):
        a, w = int(m[1], 16), int(m[3], 16)
        if marke != 'vor' or a in (0x1526, 0x1bf4): pmic.setdefault(a, []).append((marke, int(m[2], 16), w))
        if a == 0x1526: vgpu = 500000 + (w & 127) * 6250
        if a == 0x1bf4: vsram = 500000 + (w & 127) * 6250
    else: continue
    # Bis der Treiber laedt, steht vgpu auf der Obergrenze der DTS (750 mV)
    f = gpu(); hoechste = max(hoechste, vgpu if marke not in ('vor', 'laden') else 0)
    if marke != 'vor' and vgpu < noetig(f): fehler.append(f'{marke}: {f:.1f} MHz bei {vgpu} uV')
    if marke != 'vor' and not 0 <= vsram - vgpu <= 200000: fehler.append(f'{marke}: vsram_gpu {vsram}, vgpu {vgpu}')
    if not stufen.get(marke) or stufen[marke][-1] != (round(f), vgpu): stufen.setdefault(marke, []).append((round(f), vgpu))
for k, v in stufen.items(): print(f'{k:7}', ' '.join(f'{f}/{u / 1000:g}' for f, u in v))
print('PMIC-Register', {f'{a:#06x}': len(v) for a, v in pmic.items()}, 'PLL-Wechsel', wechsel)
for f in fehler[:10]: print('  ', f)
if 'wach' not in teile: print(log[-3000:]); sys.exit(1)
def zahl(t, wort): m = re.search(rf'^{wort} (\d+)', teile[t], re.M); return int(m[1]) // 10**6 if m else None
pruef = {
    'startet mit simple_ondemand': re.search(r'^start simple_ondemand', teile['laden'], re.M) is not None,
    'vgpu schon vor dem Laden hoechstens 750 mV': stufen['vor'][-1][1] <= 750000,
    'steht auf 390 MHz mit 575 mV': '390 MHz (powersave' in teile['laden'] and 'vgpu 575000' in teile['laden'],
    'Sperren: ohne Pruefung, uebersprungen, unbekannt': all(t in teile['sperre'] for t in ('erst: takt pruefen', 'Stufe 962 ist nicht bestanden', 'keine Stufe: 1003', 'erst Stufe 390')),
    'jede Stufe erreicht': all(f'Stufe {m} GUT' in teile[f's{m}'] and (stufen.get(str(m)) or [0])[-1] == (m, v) for m, v in list(STUFEN.items())[1:]),
    'zurueck auf 390 MHz': stufen.get('aus', [0])[-1] == (390, 575000),
    'unter Last auf 962, im Leerlauf auf 390 und Schlaf': zahl('frei', 'last') == 962 and re.search(r'^leer 390000000 suspended', teile['frei'], re.M) is not None,
    'Kuehlung bremst auf 390 und gibt wieder frei': zahl('warm', 'gebremst') == 390 and zahl('warm', 'wieder') == 962,
    'Standby aus voller Last': zahl('schlaf', 'Vorher') == 962 and re.search(r'^1$', teile['wach'], re.M) is not None and zahl('wach', 'nachher') == 962,
    'Spannung reicht immer, PLL nur im Leerlauf gewechselt': not fehler and wechsel >= 12,
    'nie ueber 743,75 mV': hoechste == 743750,
    'MAINPLL nie beschrieben': mainpll == 0,
    'nur die zwei GPU-Regler geschrieben': set(pmic) <= {0x1526, 0x1508, 0x1bf4, 0x1bc8} and 0x1526 in pmic,
    'vsram_gpu bleibt 750 mV': vsram == 750000 and all(w & 127 == 40 for _, _, w in pmic.get(0x1bf4, [])),
    'kein Oops/BUG/WARNING': not any(re.search(r'Oops|BUG:|WARNING:|Call trace|underflow', z) for z in teile['ende'].splitlines() if re.match(r'\[ *\d+\.\d+\] ', z)),
}
for k, v in pruef.items(): print(('ok    ' if v else 'FEHLT ') + k)
gut = all(pruef.values())
print('STUFENTEST', 'BESTANDEN' if gut else 'FEHLGESCHLAGEN'); sys.exit(not gut)
