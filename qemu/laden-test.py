#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""laden-test.py: faehrt `laden` in QEMU mit simuliertem SY6970 (bau/pruefung/i2c-sy6970-test.c) und
simuliertem AUXADC (pwrap-test.c). Der Chip startet mit den Registern vom Tablet, protokolliert jeden
Schreibzugriff und meldet ALARM, sobald er mit Grenzen ueber denen von Xiaomi laedt.
Mehrere Maschinen laufen gleichzeitig, jede faehrt einen Teil.
laden-test.py ORDNER GRUPPE...: nur diese Gruppen fahren, die uebrigen aus den Ausgaben im ORDNER nehmen"""
import concurrent.futures, os, re, subprocess, sys, tempfile, time
os.environ['TMPDIR'] = tempfile.tempdir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tmp'); os.makedirs(tempfile.tempdir, exist_ok=True)
os.chdir(os.path.dirname(os.path.abspath(__file__)))
A = '/sys/class/power_supply/yunluo-battery'; L = '/sys/class/power_supply/bq25890-charger-0'
PM = '/sys/module/pwrap_test/parameters'; LT = '/sys/module/i2c_sy6970_test/parameters'
ST = '/sys/module/soc_adc_test/parameters'
def ntc(grad):
    """mV am Teiler fuer eine Temperatur aus Xiaomis Tabelle"""
    ohm = {-30: 2149000, -15: 837800, -10: 624100, -5: 469100, 0: 355600, 25: 100000, 4: 293900, 7: 252500, 40: 50680, 45: 40900, 50: 33190, 55: 27090, 60: 22220, 65: 18320, 100: 5000}[grad]
    return round(2800 * ohm / (ohm + 100000))
def platine(lader=25, gehaeuse=25, ma=1984):
    """Fuehler am Lader und am Gehaeuse, mV aus der Tabelle im DTS; ma: so viel darf der Lader dann"""
    t = {25: 900, 38: 645, 40: 605, 41: 588, 43: 556, 45: 523, 46: 508, 47: 493, 50: 449, 53: 410, 54: 397, 56: 372, 66: 270, 76: 196}
    return f'echo {ma} >{LT}/max_ma; echo 900,{t[lader]},900,{t[gehaeuse]},900 >{ST}/mv'
def quelle(n): return f'echo 1 >{LT}/befehl; sleep 2; echo {n} >{LT}/quelle; echo 2 >{LT}/befehl'
# Kurve bei 25 Grad aus dem DTS. 100 % ist der Punkt, an dem der Lader aufhoert: 4416 mV minus 448 mA an 82 mOhm
KURVE = [(int(u) / 1000, int(c)) for u, c in re.findall(r'<(\d+) (\d+)>', re.search(r'ocv-capacity-table-1 =(.*?);',
    open('../bau/linux/arch/arm64/boot/dts/mediatek/mt8781-xiaomi-yunluo.dts').read(), re.S)[1])]
def kurve(mv): return next(c0 + (mv - u0) * (c1 - c0) / (u1 - u0) for (u1, c1), (u0, c0) in zip(KURVE, KURVE[1:]) if mv >= u0)
OBEN = kurve(4416 - .448 * 82); GANZ = 8000 * OBEN / 100
def stand(mv): return min(100, 100 * kurve(mv) / OBEN)
ruhe_mv = 4000
def spannung(mv): return f'echo {mv} >{PM}/akku_mv; echo {mv} >{LT}/akku_mv'
def welt(grad=None, mv=None):
    """Temperatur und Ruhespannung. Der Ladungszaehler laeuft mit: mit 2 A so lange, bis der Akku dort ist"""
    global ruhe_mv; b = []
    if grad is not None: b.append(f'echo {ntc(grad)} >{PM}/ntc_mv')
    if mv is not None:
        d = stand(mv) - stand(ruhe_mv); ruhe_mv = mv; b.append(spannung(mv))
        if d: b.append(f'echo {round(abs(d) / 100 * GANZ / 2000 * 3600)} {2000 if d > 0 else -2000} >{PM}/vor')
    return '; '.join(b)
def neu():
    """Jede Maschine faengt bei 4000 mV an"""
    global ruhe_mv; ruhe_mv = 4000; return hoch
KERN = '../bau/out-qemu/arch/arm64/boot/Image'
ORDNER = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix='laden-test-')
def faehrt(name, schritte):
    if len(sys.argv) > 2 and name not in sys.argv[2:]:
        x = re.split(rf'^######## {name}: (\w+)\n', open(f'{ORDNER}/{name}').read(), flags=re.M)
        return name, {k: v.removesuffix('\n') for k, v in zip(x[1::2], x[2::2])}
    selbst = name == 'selbst'   # Startskript laedt Schutz und Licht wie am Tablet
    q = subprocess.Popen(['qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76', '-smp', '2', '-m', '4G',
        '-display', 'none', '-serial', 'pty', '-monitor', 'none', '-no-reboot', '-nic', 'none',
        # Spannungs-Fuses der GPU wie in stufen-test.py, ohne sie hat sie nur vier Stufen
        *[x for a, w in ((0x900075c0, 0x44c80), (0x900075c4, 0x2bc64), (0x900075c8, 0x1865c)) for x in ('-device', f'loader,addr={a:#x},data={w:#x},data-len=4')],
        '-kernel', KERN_START if selbst else KERN], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    teile = {}
    try:
        env = dict(os.environ, PORT=re.search(r'/dev/pts/\d+', q.stdout.readline()).group()); time.sleep(45 if selbst else 15)
        # Kernelmeldungen dieses Schritts stehen am Ende jedes Teils
        for t, warte, *b in [('start', 0, 'export TESTLAUF=1', 'dmesg -n 1')] + schritte:
            r = subprocess.run([sys.executable, '-I', '../werkzeuge/seriell.py', '40', 'dmesg -c >>/run/alles; ' + b[0], *b[1:], *([f'sleep {warte}'] if warte else []),
                'echo KERNEL; dmesg | grep -E "lader-test|critical temp|yunluo-battery|battery-super|bq25890|WARN|BUG|Oops|Call trace|schlaf:"', 'laden folge 1 2>/dev/null'], env=env, capture_output=True, text=True)
            teile[t] = r.stdout if r.returncode == 0 else 'ABGERISSEN ' + r.stdout + r.stderr
    finally:
        q.terminate(); q.wait()
    # Gleich sichern: Bricht die Auswertung ab, sind die Ausgaben trotzdem da
    open(f'{ORDNER}/{name}', 'w').write('\n'.join(f'######## {name}: {k}\n{x}' for k, x in teile.items()))
    return name, teile
an, aus = 'lader-test: laedt\n', 'lader-test: laedt nicht\n'
hoch = [('hoch', 16, 'insmod /lib/modules/pwrap-test.ko; insmod /lib/modules/i2c-sy6970-test.ko', welt(25, 4000), 'laden 2', 'laden an')]
neu()
ablauf = [
    ('s1', 0, 'laden 1'),
    ('s2', 6, 'insmod /lib/modules/pwrap-test.ko; insmod /lib/modules/i2c-sy6970-test.ko', welt(25, 4000), 'laden 2'),
    ('ruhe', 16, 'true'),
    ('s3', 0, 'laden 3', 'laden zeige'),
    ('ohnegrenze', 6, welt(mv=4300)),
    ('grenze', 6, 'laden grenze 80', welt(mv=4250)),
    ('band', 16, welt(mv=4170)),
    ('weiter', 6, welt(mv=4100)),
    ('grenze90', 6, 'laden grenze 90', welt(mv=4250)),
    ('zurueck', 0, 'laden grenze 80', 'laden grenze 101; laden grenze 50 60', welt(mv=4000)),
]
warm = neu() + [
    ('hoch60', 6, 'laden grenze 95', welt(60)),
    ('hoch59', 8, f'echo 520 >{PM}/ntc_mv'),   # 59,3 Grad: bleibt aus
    ('warm55', 22, welt(55)),                    # laedt wieder, 4096 mV
    ('warmvoll', 11, welt(mv=4300)),
    ('kuehl', 22, welt(25)),
]
# Voll ist der Akku, wenn der Lader fertig meldet
voll = neu() + [
    ('fastvoll', 6, welt(mv=4400)),
    ('voll', 12, welt(mv=4420), f'cat {A}/capacity'),
    ('vollzeige', 0, f'cat {A}/capacity {A}/status; laden zeige', 'cat /sys/kernel/debug/wakeup_sources | grep -i battery'),
    ('vollruht', 11, welt(mv=4350)),             # etwa 97 %: bleibt aus
    ('nachladen', 11, welt(mv=4260)),            # unter 90 %: laedt wieder
    ('wiedervoll', 12, welt(mv=4420)),
    ('neuweg', 11, welt(mv=4350), f'echo 1 >{LT}/befehl'),
    ('neuda', 22, f'echo 2 >{LT}/befehl'),       # neu angesteckt: laedt sofort, auch ueber 90 %
    ('warmfertig', 22, 'laden probe 55', welt(mv=4090)),
]
kalt = neu() + [
    ('kalt', 6, welt(-15)),
    ('kalt9', 8, f'echo 2380 >{PM}/ntc_mv'),   # etwa -9 Grad: bleibt aus
    ('kalt5', 16, welt(-5)),
]
probe = neu() + [
    ('probe', 6, welt(25), 'laden probe 61'),
    ('probeweg', 22, 'laden probe weg'),
    ('probekalt', 6, 'laden probe -11'),
    ('probefalsch', 6, 'laden probe 200'),
    ('vollprobe', 6, 'laden probe weg', welt(mv=4390), 'laden probe 61'),
    ('ende', 0, 'laden probe weg', 'laden aus'),
]
fehler = neu() + [
    ('offen', 6, f'echo 2795 >{PM}/ntc_mv'), ('offengut', 16, welt(25)),
    ('schluss', 6, f'echo 5 >{PM}/ntc_mv'), ('schlussgut', 16, welt(25)),
    ('adc', 8, f'echo 1 >{PM}/adc_stumm'), ('adcgut', 16, f'echo 0 >{PM}/adc_stumm'),
]
stumm = neu() + [
    ('i2c', 7, f'echo 1 >{LT}/stumm'), ('i2caus', 0, 'laden aus', 'laden an'), ('i2cgut', 16, f'echo 0 >{LT}/stumm'),
]
kabel = neu() + [
    ('kabelweg', 6, f'echo 1 >{LT}/befehl'), ('kabelda', 16, f'echo 2 >{LT}/befehl'),
    ('chiphebt', 22, f'echo 4 >{LT}/befehl'), ('werk', 22, f'echo 3 >{LT}/befehl'),
]
sysfs = neu() + [
    ('sysfs', 0, f'for p in constant_charge_current constant_charge_voltage input_current_limit; do for v in 9999999 -1; do echo $v >{L}/$p || echo "$p gesperrt"; done; echo "$p $(cat {L}/$p)"; done',
        f'echo auto >{L}/charge_behaviour; echo "direkt rc=$?"', f'echo 3000000 >{L}/input_current_limit; cat {L}/input_current_limit'),
    ('sysfsdanach', 16, 'true'),
    ('falschewerte', 0, f'for v in 0 101 -5; do echo $v >{A}/charge_control_end_threshold; echo "rc=$?"; done; echo 100 >{A}/charge_control_start_threshold; echo "rc=$?"'),
    ('waechterweg', 0, 'rmmod xiaomi-yunluo-battery', 'laden zeige'),
    ('waechterda', 16, 'insmod /lib/modules/xiaomi-yunluo-battery.ko; laden an'),
    ('treiberweg', 0, 'rmmod xiaomi-yunluo-battery; rmmod bq25890_charger', 'laden zeige'),
]
ruhe = neu() + [
    ('schlaf', 14, 'schlaf 5'), ('schlaflog', 12, 'schlaf log'),
]
leer = neu() + [
    ('entleeren', 6, 'laden entleeren 60'), ('leer', 14, welt(mv=3950)), ('leer2', 16, 'true'),
]
# Akkustand. zeig: Stand, Spannung, Strom, Ladung, Unsicherheit
W = 'for i in capacity voltage_now current_now current_avg charge_counter charge_full cycle_count capacity_error_margin status; do echo "$i=$(cat ' + A + '/$i 2>&1)"; done'
def last(ma, mohm=82): return f'echo {-ma} >{PM}/strom_ma; ' + spannung(round(ruhe_mv - ma * mohm / 1000))
WM = 'rmmod xiaomi-yunluo-battery'; WI = 'insmod /lib/modules/xiaomi-yunluo-battery.ko; sleep 2'
zaehler = neu() + [
    ('zruhe', 0, 'laden aus', W),
    ('zlast', 40, last(2000), W), ('zlast2', 0, W), ('zlast3', 12, last(200)), ('zlast4', 0, W),
    ('zstrom0', 1, last(0)),
    # Acht Stunden mit 50 mA, die Spannung passt danach
    ('zschlaf', 7, spannung(3942) + f'; echo 28800 -50 >{PM}/vor'), ('zschlaf2', 0, W),
    ('zneustart', 0, WM + '; ' + spannung(3930) + '; ' + WI, W),
    ('zschublade', 0, WM + '; ' + spannung(3750) + '; ' + WI, W),
    ('zohne', 0, WM + f'; echo 8 >{PM}/fg_null; ' + WI, W),
    ('zgelernt', 0, f'echo "6500000 160000" >{A}/learned; cat {A}/learned; for v in "1000000 5" "99999999 5" x; do echo "$v" >{A}/learned; echo "rc=$?"; done', W),
]
ruhe_mv = 4000
kaelte = neu() + [
    ('kruhe', 7, 'laden aus', welt(0)), ('kruhe2', 0, W), ('klast', 40, last(800, 173)), ('klast2', 0, W),
]
ausfall = neu() + [
    ('astumm', 12, f'echo 1 >{PM}/fg_stumm'), ('astumm2', 0, W, 'laden zeige'), ('agut', 12, f'echo 0 >{PM}/fg_stumm'), ('agut2', 0, W, 'laden zeige'),
    ('asteht', 12, f'echo 1 >{PM}/fg_steht'), ('asteht2', 0, W), ('aneu', 12, f'echo 0 >{PM}/fg_steht; echo 0 >{PM}/fg_null'), ('aneu2', 0, W),
    ('asprung', 7, f'echo 4 -4000000 >{PM}/vor'), ('asprung2', 0, W),
    ('aadc', 7, f'echo 1 >{PM}/adc_stumm'), ('aadc2', 0, W), ('aadcgut', 8, f'echo 0 >{PM}/adc_stumm'), ('aadcgut2', 0, W),
]
Z = 'Z=$(grep -lx battery-thermal /sys/class/thermal/thermal_zone*/type); Z=${Z%/type}; K=$(grep -l devfreq /sys/class/thermal/cooling_device*/type | head -n1); K=${K%/type}; echo "Zone $(cat $Z/type) $(cat $Z/temp) Stufe $(cat $K/cur_state) von $(cat $K/max_state)"'
def taeusche(*grad): return '; '.join(f'echo {round(g * 10)} >/sys/module/xiaomi_yunluo_battery/parameters/test_temp; sleep 5' for g in grad)
waerme = [('hoch', 16, 'insmod /lib/modules/pwrap-test.ko; insmod /lib/modules/i2c-sy6970-test.ko', welt(25, 4000), 'laden 2', 'laden an',
        *[f'insmod /lib/modules/{m}.ko' for m in ('mt6358-regulator', 'gpu-sched', 'gpu-stufen-test')]),
    ('w25', 0, Z), ('w44', 12, taeusche(44)), ('w44b', 0, Z),
    ('w46', 12, taeusche(46, 46.4, 46.8)), ('w47', 14, taeusche(47.2, 47.6, 48)), ('w48', 0, Z),
    ('w51', 12, taeusche(50, 50.4, 50.8)), ('w52', 14, taeusche(51.2, 51.6, 52)), ('w53', 0, Z),
    ('w61', 25, taeusche(61)), ('w61b', 0, Z), ('wab', 18, taeusche(47, 43, 40)), ('wab2', 0, Z),
    ('w62', 6, 'laden probe weg', welt(65)), ('w62b', 1, welt(25)), ('w62c', 12, 'true'), ('w62d', 0, Z),
    ('waus', 25, welt(65)),
]
ganzleer = [('hoch', 12, 'insmod /lib/modules/pwrap-test.ko; insmod /lib/modules/i2c-sy6970-test.ko', welt(25, 4000) + '; ' + spannung(3650), 'laden 2', 'laden aus'),
    ('lvor', 0, W), ('llast', 38, f'echo -500 >{PM}/strom_ma; ' + spannung(3390)), ('lleer', 0, W), ('llast2', 20, 'true'), ('lleer2', 0, W),
    ('lkabel', 25, f'echo 1000 >{PM}/strom_ma; ' + spannung(3700) + f'; echo 900 1000 >{PM}/vor', 'laden an'), ('lkabel1', 20, 'true'), ('lkabel2', 0, W),
]
# Netzteil mit 2 A und alles, was den Strom kleiner macht
netzteil = neu() + [
    ('dcp', 24, quelle(3)), ('dcpzeige', 0, 'laden zeige', f'cat {L}/usb_type'),
    ('gehaeuse41', 7, platine(25, 41, 1792)), ('gehaeuse43', 7, platine(25, 43, 1024)), ('gehaeuse46', 7, platine(25, 46, 512)),
    ('gehaeuse45', 7, platine(25, 45, 512)), ('gehaeuse53', 7, platine(25, 53)), ('gehaeuse25', 22, platine()),
    ('lader56', 7, platine(56, 25, 1024)), ('lader66', 7, platine(66, 25, 512)), ('lader76', 7, platine(76, 25)), ('lader25', 22, platine()),
]
fuehler = neu() + [
    ('fdcp', 24, quelle(3)),
    ('fweg', 7, f'echo 512 >{LT}/max_ma; echo 900,1500,900,900,900 >{ST}/mv'), ('fda', 7, platine()),
    ('fstumm', 7, f'echo 512 >{LT}/max_ma; echo 1 >{ST}/stumm'), ('fgut', 7, f'echo 0 >{ST}/stumm; echo 1984 >{LT}/max_ma'),
    ('kuehl4', 7, f'echo 704 >{LT}/max_ma', welt(4)), ('kuehl7', 7, f'echo 1984 >{LT}/max_ma', welt(7)),
    ('vor53', 7, 'echo 530 >/sys/module/xiaomi_yunluo_battery/parameters/test_board'),
    ('vorweg', 22, 'echo -2147483648 >/sys/module/xiaomi_yunluo_battery/parameters/test_board'),
]
quellen = neu() + [
    # Der Anschluss gibt kurz nach: nicht neu erkennen, die Erkennung trennt die Datenleitungen. Danach neu angesteckt
    ('cdp', 24, quelle(2)), ('sackt', 24, f'echo 1 >{LT}/befehl; sleep 0.3; echo 2 >{LT}/befehl'), ('sacktzeige', 0, f'cat {L}/usb_type {L}/online'), ('sacktneu', 24, quelle(2)),
    ('dcpweg', 24, quelle(3)), ('dcpsackt', 24, f'echo 1 >{LT}/befehl; sleep 0.3; echo 2 >{LT}/befehl'), ('sdp', 20, quelle(1)), ('fremd', 28, quelle(5)), ('wackelt', 28, f'echo 1 >{LT}/wackelt', quelle(3)),
    ('haengt', 34, f'echo 0 >{LT}/wackelt', quelle(0)), ('typweg', 0, f'echo 1 >{LT}/befehl; sleep 1; cat {L}/usb_type {L}/online'),
]
wechsel = neu() + [
    ('wdcp', 24, quelle(3)), ('wschlaf', 24, 'schlaf 5'), ('wlog', 12, 'schlaf log'),
    # Im Schlaf gegen eine schwache Quelle getauscht
    ('wtausch', 24, f'(sleep 3; echo 1 >{LT}/quelle) & schlaf 5'), ('wtlog', 12, 'schlaf log'),
    ('wsysfs', 8, f'echo 3000000 >{L}/input_current_limit; cat {L}/input_current_limit'),
]
VT = '$(echo /sys/bus/platform/devices/*vbus-test)/state'
ausgang = neu() + [
    ('modul', 1, 'insmod /lib/modules/userspace-consumer.ko; ls /sys/bus/platform/devices | grep vbus', f'cat {VT}'),
    ('gegen', 1, f'echo enabled >{VT}; cat {VT}'),
    ('schwach', 1, f'echo 1 >{LT}/befehl; echo 3400 >{LT}/fremd_mv; sleep 3; echo enabled >{VT}; cat {VT}'),
    ('frei', 8, f'echo 0 >{LT}/fremd_mv; echo enabled >{VT}; cat {VT}; cat {L}/online'),
    ('freiaus', 1, f'cat {VT}; echo disabled >{VT}; cat {VT}'),
    ('ueberlast', 3, f'echo enabled >{VT}; sleep 1; echo 5 >{LT}/befehl'), ('ueberlastaus', 1, f'echo disabled >{VT}'),
    ('hoch60v', 4, f'echo enabled >{VT}; sleep 1; echo 6000 >{LT}/fremd_mv'), ('hochaus', 1, f'echo 0 >{LT}/fremd_mv; echo disabled >{VT}'),
    ('vschlaf', 1, f'echo enabled >{VT}; echo freeze >/sys/power/state; echo "rc=$?"; cat {VT}'),
    ('vweg', 1, f'echo disabled >{VT}'), ('wiederladen', 16, f'echo 2 >{LT}/befehl'),
]
# 9 V: nur mit dem Schalter. netzteil: Volt, die es auf Anforderung liefert
def neunvolt(volt, an=1): return f'echo {volt} >{LT}/netzteil; echo 3584 >{LT}/max_ma; echo {an} >/sys/module/xiaomi_yunluo_battery/parameters/charge_9v'
def auf9(*vor): return neu() + [('dcp', 22, neunvolt(9), quelle(3)), ('hv', 30, *(vor or ['true'])), ('hvzeige', 0, 'laden zeige', f'cat {L}/input_voltage_limit {L}/usb_type')]
HV5 = f'cat {L}/input_voltage_limit'
hvwaerme = auf9() + [
    ('g41', 7, platine(25, 41, 3200)), ('g43', 7, platine(25, 43, 3000)), ('g45', 7, platine(25, 45, 2800)), ('g46', 30, platine(25, 47, 512)), ('g25', 14, platine(), HV5), ('g25b', 14, 'true', HV5),
    ('neuweg', 8, f'echo 1 >{LT}/befehl'), ('neuda', 22, f'echo 3584 >{LT}/max_ma; echo 2 >{LT}/befehl'), ('neu9', 30, 'true'),
]
hvweg = auf9() + [
    ('ab', 6, f'echo 1 >{LT}/befehl'), ('abzeige', 0, 'laden zeige', HV5), ('sdp', 24, quelle(1)), ('sdpzeige', 0, 'laden zeige', HV5),
    # Ohne Quelle geht der 5-V-Ausgang wieder
    ('hvboost', 3, f'echo 1 >{LT}/befehl; insmod /lib/modules/userspace-consumer.ko; sleep 2; echo enabled >$(echo /sys/bus/platform/devices/*vbus-test)/state'),
]
hvfaellt = auf9() + [('faellt', 30, f'echo 6 >{LT}/befehl'), ('faelltzeige', 0, 'laden zeige', HV5)]
hvzwoelf = neu() + [('dcp', 22, neunvolt(12), quelle(3)), ('zwoelf', 30, 'true'), ('zwoelfzeige', 0, 'laden zeige', HV5)]
hvsprung = auf9() + [('sprung', 30, f'echo 7 >{LT}/befehl'), ('sprungzeige', 0, 'laden zeige', HV5), ('sprunggas', 24, f'echo 9 >{LT}/netzteil', quelle(3)), ('wieder9', 30, 'true')]
hvfuenf = neu() + [('dcp', 22, neunvolt(0), quelle(3)), ('nur5', 32, 'true'), ('nur5zeige', 0, 'laden zeige', HV5)]
hvfuehler = auf9() + [
    ('platineweg', 30, f'echo 512 >{LT}/max_ma; echo 900,1500,900,900,900 >{ST}/mv'), ('platinezeige', 0, 'laden zeige', HV5),
]
hvadc = auf9() + [('adcweg', 14, f'echo 1 >{PM}/adc_stumm'), ('adczeige', 0, 'laden zeige', HV5), ('adcda', 26, f'echo 0 >{PM}/adc_stumm'), ('adcdazeige', 0, 'laden zeige', HV5)]
# Akku bei 7 Grad: 2340 mA wie bei Xiaomi
hvkuehl = auf9() + [('hkuehl', 14, f'echo 2340 >{LT}/max_ma', welt(7))]
# Netzteil mit 11 W schaltet einmal ab, eines mit 5 W auch beim zweiten Versuch
hvelf = auf9(f'echo 1400 >{LT}/schwach') + [('elfzeige', 0, 'laden zeige', HV5), ('elfneu', 8, f'echo 1 >{LT}/befehl'), ('elfstark', 26, f'echo 0 >{LT}/schwach; echo 2 >{LT}/befehl'), ('elfwarten', 26, 'true'), ('elfstarkzeige', 0, 'laden zeige', HV5)]
hvfuenfw = auf9(f'echo 500 >{LT}/schwach') + [('fuenfw', 28, 'true'), ('fuenfwzeige', 0, 'laden zeige', HV5)]
hvklebt = auf9(f'echo 1 >{LT}/klebt') + [
    ('klebt', 20, 'echo 0 >/sys/module/xiaomi_yunluo_battery/parameters/charge_9v'), ('klebtzeige', 0, 'laden zeige', HV5),
    ('klebtneu', 24, f'echo 1984 >{LT}/max_ma; echo 0 >{LT}/klebt', quelle(3)),
]
hvschlaf = auf9() + [('hschlaf', 24, 'schlaf 5'), ('hschlaflog', 12, 'schlaf log'), ('hschlafzeige', 0, 'laden zeige', HV5)]
hvweglad = auf9() + [('hrmmod', 6, 'rmmod xiaomi-yunluo-battery; rmmod bq25890_charger'), ('hrmmodzeige', 0, 'laden zeige')]
hvstumm = auf9() + [('hstumm', 12, f'echo 1 >{LT}/stumm'), ('hstummda', 30, f'echo 0 >{LT}/stumm'), ('hstummzeige', 0, 'laden zeige', HV5)]
# Das Netzteil koennte 9 V, der Schalter ist aus wie ab Werk
hvaus = neu() + [('dcp', 22, f'cat /sys/module/xiaomi_yunluo_battery/parameters/charge_9v; echo 9 >{LT}/netzteil', quelle(3)), ('aus', 25, 'true'), ('auszeige', 0, 'laden zeige', HV5)]
HV = 'hvwaerme hvweg hvfaellt hvzwoelf hvsprung hvfuenf hvfuehler hvadc hvklebt hvschlaf hvweglad hvstumm hvaus hvkuehl hvelf hvfuenfw'
neu()
selbst = [
    ('selbst', 16, 'cat /run/start.log', welt(25, 4000), 'status', 'laden zeige', 'cat /sys/class/backlight/ktz8866-backlight/actual_brightness', 'licht dauer 10'),
    ('dunkel', 20, 'true'),
    ('dunkel2', 0, 'licht zeige', 'grep -c "mini: Licht aus nach" /run/alles; dmesg | grep "mini: Licht aus"', 'licht dauer 0', 'licht setze 1100'),
    ('bleibthell', 0, 'sleep 20; licht zeige', 'licht aus'),
]
neu()
startfehler = [
    ('startstumm', 0, 'insmod /lib/modules/pwrap-test.ko; insmod /lib/modules/i2c-sy6970-test.ko', welt(25, 4000), f'echo 1 >{LT}/stumm', 'laden start; echo "rc=$?"; status'),
    ('startgut', 16, f'echo 0 >{LT}/stumm', 'laden start >/dev/null; echo "rc=$?"; status'),
]
neu()
ohnewaechter = [
    ('ohnewaechter', 0, 'insmod /lib/modules/pwrap-test.ko; insmod /lib/modules/i2c-sy6970-test.ko', welt(25, 4000), 'mv /lib/modules/xiaomi-yunluo-battery.ko /run/', 'laden start; echo "rc=$?"; status', 'laden zeige'),
    ('chipfrei', 0, 'i2cset -f -y $(ls /sys/bus/i2c/devices | sed -n "s/-006a//p") 0x6a 0x03 0x1a; rmmod bq25890_charger; mv /lib/modules/bq25890_charger.ko /run/', 'laden start; echo "rc=$?"; status', 'laden zeige'),
]
schlafstumm = neu() + [
    ('schlafstumm', 6, f'echo 1 >{LT}/stumm; echo freeze >/sys/power/state; echo "rc=$?"'), ('wieder', 16, f'echo 0 >{LT}/stumm'),
]
# Dasselbe Image, nur der Schalter in den Startargumenten der eingebetteten DTB ist umgelegt
b = open(KERN, 'rb').read(); assert b.count(b'mini_start=ohne') == 1
t = tempfile.NamedTemporaryFile(suffix='-Image'); t.write(b.replace(b'mini_start=ohne', b'mini_start=test')); t.flush(); KERN_START = t.name
with concurrent.futures.ThreadPoolExecutor(int(os.environ.get('JOBS', 10))) as p:
    erg = dict(p.map(lambda a: faehrt(*a), ((n, globals()[n]) for n in 'ablauf warm voll kalt probe fehler stumm kabel sysfs ruhe leer schlafstumm selbst startfehler ohnewaechter netzteil fuehler quellen wechsel ausgang zaehler kaelte ausfall ganzleer waerme'.split() + HV.split())))
open('../logs/qemu-laden.log', 'w').write('\n'.join(f'######## {n}: {t}\n{x}' for n, e in erg.items() for t, x in e.items()))
n = {k: v for g in 'netzteil fuehler quellen wechsel ausgang'.split() for k, v in erg[g].items() if k not in ('start', 'hoch')}
a, f, r, z = ({k: v for n in t.split() for k, v in erg[n].items()} for t in ('ablauf warm voll kalt probe', 'fehler stumm kabel sysfs', 'ruhe leer schlafstumm', 'selbst startfehler ohnewaechter'))
g = {k: v for n in 'zaehler kaelte ausfall ganzleer waerme'.split() for k, v in erg[n].items()}
def w(t, n):
    m = re.search(rf'^{n}=(-?\d+)$', g[t], re.M); return int(m[1]) if m else None
def stufe(t):
    m = re.search(r'^Zone battery-thermal (\d+)\d{3} Stufe (\d+) von 9', g[t], re.M); return (int(m[1]), int(m[2])) if m else (-1, -1)
def nah(t, soll, um=1): return w(t, 'capacity') is not None and abs(w(t, 'capacity') - soll) <= um
h = {g[2:]: {k: v for k, v in erg[g].items() if k not in ('start', 'hoch')} for g in HV.split()}
allesh = '\n'.join(x for g in HV.split() for x in erg[g].values())
alles = '\n'.join(x for n, e in erg.items() if n not in HV.split() for x in e.values())
def kern(x): return x.split('\nKERNEL\n')[-1]
def laedt(x): return re.search(r'Ladestrom 400 mA, Charging, Halt: none', x) is not None
def ma(x, *w):
    """letzte geschriebene Grenze fuer den Ladestrom, oder keine neue"""
    return (re.findall(r'schreibt 0x04 = 0x(\S+)', kern(x)) or ['keine'])[-1] in w
def eingang(x, *w): return (re.findall(r'schreibt 0x00 = 0x(\S+)', kern(x)) or ['keine'])[-1] in w
def steht(x, g): return f'Halt: {g}' in x and 'kein Ladestrom' in x
def reihe(x): return re.findall(r'lader-test: (schreibt 0x\S+ = 0x\S+|/CE = \d|laedt nicht|laedt)', kern(x))
def reg(x): return dict(re.findall(r'0x([0-9a-f]{2})=0x([0-9a-f]{2})', x.split('laden: Register:')[-1].split('\n')[0]))
def zuerst(x, erst, dann): return erst in x and dann in x and x.index(erst) < x.index(dann)
def spannung5(x): return re.search(r'^5000000$', x, re.M) is not None
def neun(x): r = reg(x); return laedt(x) and '9000000' in x and (r['00'][1:], r['04'], r['0d']) == ('7', '38', 'b8') and int(r['00'], 16) & 0x3f == 0x27
def elf(x): r = reg(x); return laedt(x) and '9000000' in x and (r['04'], r['0d']) == ('25', 'b8') and int(r['00'], 16) & 0x3f == 0x1a
def zurueck(x):
    """500 mA am Eingang, hoechstens 1984 mA, Schwelle 4,5 V, HVDCP_EN aus"""
    r = reg(x); return int(r['00'], 16) & 0x3f == 8 and int(r['04'], 16) <= 0x1f and r['0d'] == '93' and not int(r['02'], 16) & 8
s2 = reg(a['s2']); vor = reg(a['s1'])
erlaubt = {'00', '02', '03', '04', '06', '08'}   # 0d (Schwelle am Eingang) steht vom Bootloader her schon richtig
pruef = {
    'Stufe 1 schreibt nichts': 'schreibt' not in kern(a['s1']) and vor.get('06') == '9b',
    'Stufe 2: erster Schreibzugriff sperrt das Laden': next((z for z in reihe(a['s2']) if z.startswith('schreibt')), '') == 'schreibt 0x03 = 0x0a',
    'Stufe 2: 4416 mV, 512 mA, Eingang 500 mA, keine Kompensation': (s2.get('06'), s2.get('04'), s2.get('00'), s2.get('08')) == ('93', '08', '08', '03'),
    'Stufe 2: nur diese Register anders': {k for k in vor if vor[k] != s2.get(k)} - {'0b', '0e', '12'} == erlaubt,
    'nirgends andere Register geschrieben': set(re.findall(r'schreibt 0x(\S\S)', '\n'.join(kern(x) for x in alles.split('########')))) <= erlaubt,
    'laedt nach Stufe 2 nicht von allein': steht(a['s2'], 'off') and steht(a['ruhe'], 'off') and 'laedt' not in reihe(a['s2'])[1:],
    'Stufe 3: laedt': laedt(a['s3']) and an in a['s3'],
    'ohne Grenze: laedt bei 4300 mV weiter': laedt(a['ohnegrenze']),
    'Lader fertig: Akku voll, 100 %': re.search(r'^100\nFull$', a['vollzeige'], re.M) is not None and 'Halt: limit' in a['vollzeige'],
    'voll: bleibt aus, bis der Akku auf 90 % ist': 'Full, Halt: limit' in a['vollruht'] and laedt(a['nachladen']),
    'neu angesteckt: laedt auch ueber 90 %': 'Halt: no-input' in a['neuweg'] and laedt(a['neuda']),
    'ueber 47 Grad gilt fertig nicht als voll': 'Full, Halt: limit' not in a['warmfertig'],
    'Stopp bei 80 %': steht(a['grenze'], 'limit') and aus in a['grenze'],
    'zwischen 75 und 80 % bleibt es aus': steht(a['band'], 'limit'),
    'ab 75 % weiter': laedt(a['weiter']),
    'Grenze 90 %': laedt(a['grenze90']),
    'Grenze 101 und 50/60 abgelehnt': a['zurueck'].count('ABBRUCH: Grenze hoechstens 100') == 2,
    'Stopp bei 60 Grad': steht(a['hoch60'], 'too-hot'),
    '59 Grad: noch aus': steht(a['hoch59'], 'too-hot'),
    '55 Grad: laedt mit 4096 mV': laedt(a['warm55']) and 'schreibt 0x06 = 0x43' in kern(a['hoch60']) and 'schreibt 0x06' not in kern(a['warm55']),
    '55 Grad, Akku bei 4300 mV: Stopp, Regelspannung wieder ueber dem Akku': steht(a['warmvoll'], 'warm-voltage') and 'schreibt 0x06 = 0x93' in kern(a['warmvoll']),
    '25 Grad: laedt wieder mit 4416 mV': laedt(a['kuehl']) and 'schreibt 0x06' not in kern(a['kuehl']),
    'Stopp unter -10 Grad': steht(a['kalt'], 'too-cold'),
    '-9 Grad: noch aus': steht(a['kalt9'], 'too-cold'),
    '-5 Grad: laedt': laedt(a['kalt5']),
    'vorgetaeuschte 61 Grad: Stopp, echte Temperatur bleibt sichtbar': steht(a['probe'], 'too-hot') and 'Akku 25.0 Grad' in a['probe'],
    'danach weiter': laedt(a['probeweg']),
    'vorgetaeuschte -11 Grad: Stopp': steht(a['probekalt'], 'too-cold'),
    'vorgetaeuscht unlesbar: Stopp': steht(a['probefalsch'], 'no-reading'),
    'voller Akku und 61 Grad: Regelspannung bleibt': steht(a['vollprobe'], 'too-hot') and 'schreibt 0x06' not in kern(a['vollprobe']),
    'laden aus': steht(a['ende'], 'off'),
    'NTC offen: Stopp, Wert unlesbar': steht(f['offen'], 'no-reading') and 'Akku unlesbar' in f['offen'],
    'NTC Kurzschluss: Stopp': steht(f['schluss'], 'no-reading') and laedt(f['schlussgut']),
    'AUXADC antwortet nicht: Stopp': steht(f['adc'], 'no-reading') and laedt(f['adcgut']),
    'I2C tot: Stopp ueber den Pin': '/CE = 1' in reihe(f['i2c']) and 'laedt nicht' in reihe(f['i2c']) and 'Halt: charger-error' in f['i2c'],
    'I2C tot: laden aus meldet den Fehler': 'SPERREN GESCHEITERT' in f['i2caus'],
    'I2C wieder da: laedt': laedt(f['i2cgut']),
    'Kabel weg und wieder da': 'Halt: no-input' in f['kabelweg'] and laedt(f['kabelda']) and 'erkennt 1' in kern(f['kabelda']),
    'Chip hebt Eingangsgrenze: zurueckgesetzt': 'schreibt 0x00 = 0x08' in kern(f['chiphebt']) and laedt(f['chiphebt']),
    'Chip faellt auf Einschaltwerte: erst Stopp, dann Grenzen': '/CE = 1' in reihe(f['werk'])[:3] and laedt(f['werk']),
    'sysfs: zu hohe und negative Werte wirken nicht': all(x in f['sysfs'] for x in ('constant_charge_current 512000', 'constant_charge_voltage 4416000', 'input_current_limit 500000')),
    'sysfs: Strom und Spannung nur lesbar': all(f['sysfs'].count(p + ' gesperrt') == 2 for p in ('constant_charge_current', 'constant_charge_voltage', 'input_current_limit')) and laedt(f['sysfsdanach']),
    'sysfs: Lader laesst sich nicht am Waechter vorbei freigeben': re.search(r'direkt rc=[1-9]', f['sysfs']) is not None,
    'falsche Grenzen abgelehnt': len(re.findall(r'^rc=[1-9]', f['falschewerte'], re.M)) == 4,
    'Waechter entladen: Stopp': 'laedt nicht' in reihe(f['waechterweg']) and 'Laden gesperrt' in f['waechterweg'],
    'Waechter wieder da: laedt nach Freigabe': laedt(f['waechterda']),
    'Treiber entladen: gesperrt': 'Laden gesperrt' in f['treiberweg'],
    'Standby: Stopp vor dem Schlaf, danach weiter': 'suspended' in kern(r['schlaf']) and 'ENDE GUT' in r['schlaflog'] and laedt(r['schlaflog']) and
        kern(r['schlaf']).index('lader-test: laedt nicht') < kern(r['schlaf']).index('wach nach'),
    'Entleeren: laeuft vom Akku, endet von selbst': 'Halt: no-input' in r['entleeren'] and laedt(r['leer2']),
    'Standby abgelehnt, wenn der Lader den Stopp nicht annimmt': re.search(r'^rc=[1-9]', r['schlafstumm'], re.M) is not None and laedt(r['wieder']),
    'Start: Schutz laedt von selbst, dann laedt der Akku': 'Schutz an' in z['selbst'] and laedt(z['selbst']) and 'ABBRUCH' not in z['selbst'],
    'Start: erst gesperrt, dann freigegeben': z['selbst'].index('laden: fertig bis Stufe 2') < z['selbst'].index('laden: freigegeben'),
    'Start: Lichttreiber da, Licht noch an': 'licht: fertig' in z['selbst'] and re.search(r'^1\d\d\d$', z['selbst'], re.M) is not None,
    'Licht geht von selbst aus': 'Helligkeit im Chip 0, Licht aus' in z['dunkel2'],
    'licht dauer 0: Licht bleibt an': 'Helligkeit im Chip 1822, Licht an' in z['bleibthell'],
    'Start mit stummem Chip: meldet nicht gesperrt': 'rc=1' in z['startstumm'] and 'FEHLT, LADEN NICHT GESPERRT' in z['startstumm'],
    'danach laesst sich der Schutz nachholen': 'rc=0' in z['startgut'] and 'Schutz an' in z['startgut'] and laedt(z['startgut']),
    'Start ohne Waechter: Laden bleibt gesperrt': 'rc=1' in z['ohnewaechter'] and 'FEHLT, Laden im Chip gesperrt' in z['ohnewaechter'] and 'Laden gesperrt' in z['ohnewaechter'],
    'Start ohne Ladertreiber: sperrt den freigegebenen Chip direkt': 'schreibt 0x03 = 0x1a' in kern(z['chipfrei']) and 'schreibt 0x03 = 0x0a' in kern(z['chipfrei']).split('schreibt 0x03 = 0x1a')[-1] and 'FEHLT, Laden im Chip gesperrt' in z['chipfrei'],
    'Netzteil: 2 A am Eingang, 1984 mA in den Akku, nachgeben bei 4,5 V': laedt(n['dcp']) and eingang(n['dcp'], '26') and ma(n['dcp'], '1f') and '0x0d=0x93' in n['dcpzeige'] and n['dcp'].count('erkennt 3') == 2 and '[DCP]' in n['dcpzeige'],
    'Gehaeuse 41, 43, 46 Grad: 1792, 1024, 512 mA ohne Unterbrechung': [ma(n['gehaeuse' + g], w) and not reihe(n['gehaeuse' + g]).count('laedt nicht') for g, w in (('41', '1c'), ('43', '10'), ('46', '08'))] == [True] * 3,
    'Gehaeuse 45 Grad: bleibt bei 512 mA': ma(n['gehaeuse45'], 'keine', '08'),
    'Gehaeuse 53 Grad: Stopp': steht(n['gehaeuse53'], 'board-hot'),
    'Gehaeuse 25 Grad: wieder 1984 mA': laedt(n['gehaeuse25']) and ma(n['gehaeuse25'], '1f'),
    'Lader 56, 66 Grad: 1024, 512 mA': ma(n['lader56'], '10') and ma(n['lader66'], '08'),
    'Lader 76 Grad: Stopp, bei 25 Grad weiter': steht(n['lader76'], 'board-hot') and laedt(n['lader25']) and ma(n['lader25'], '1f'),
    'Fuehler fehlt oder stumm: 512 mA, danach 1984 mA': ma(n['fweg'], '08') and ma(n['fda'], '1f') and ma(n['fstumm'], '08') and ma(n['fgut'], '1f') and laedt(n['fgut']),
    'Akku 4 Grad: 704 mA, 7 Grad: 1984 mA': ma(n['kuehl4'], '0b') and laedt(n['kuehl4']) and ma(n['kuehl7'], '1f'),
    'vorgetaeuschte 53 Grad auf der Platine: Stopp, danach weiter': steht(n['vor53'], 'board-hot') and laedt(n['vorweg']),
    'CDP: 1,5 A am Eingang': laedt(n['cdp']) and eingang(n['cdp'], '1c'),
    'CDP gibt kurz nach: 500 mA ohne neue Erkennung': laedt(n['sackt']) and 'erkennt' not in kern(n['sackt']) and 'Input sagged, up to 500 mA' in kern(n['sackt']) and eingang(n['sackt'], '08') and ma(n['sackt'], '08') and re.search(r'\[CDP\][\s\S]*^1$', n['sacktzeige'], re.M) is not None,
    'neu angesteckt: wieder 1,5 A': laedt(n['sacktneu']) and eingang(n['sacktneu'], '1c'),
    'Netzteil gibt kurz nach: neu erkannt': laedt(n['dcpsackt']) and 'erkennt 3' in kern(n['dcpsackt']) and eingang(n['dcpsackt'], '26'),
    'Rechner: 500 mA, 512 mA': laedt(n['sdp']) and eingang(n['sdp'], '08') and ma(n['sdp'], '08'),
    'unbekannte Quelle: 500 mA': laedt(n['fremd']) and eingang(n['fremd'], '08', 'keine') and 'input up to 500 mA' in kern(n['fremd']) and ma(n['fremd'], '08', 'keine'),
    'Erkennung haengt: 500 mA': laedt(n['haengt']) and eingang(n['haengt'], '08', 'keine') and 'input up to 500 mA' in kern(n['haengt']),
    'Ergebnis wechselt: 500 mA': laedt(n['wackelt']) and eingang(n['wackelt'], '08') and 'input up to 500 mA' in kern(n['wackelt']) and n['wackelt'].count('lader-test: erkennt') == 4,
    'ohne Kabel kein Typ': '[Unknown]' in n['typweg'],
    'Standby am Netzteil: davor 500 mA, danach neu erkannt': 'suspended' in kern(n['wschlaf']) and laedt(n['wlog']) and 'schreibt 0x00 = 0x08' in kern(n['wschlaf']) and 'erkennt 3' in kern(n['wschlaf']),
    'im Standby gegen eine schwache Quelle getauscht: 500 mA': laedt(n['wtlog']) and 'erkennt 1' in kern(n['wtausch']) and '500000' in n['wsysfs'],
    '5-V-Ausgang: geht nicht an, wenn eine Quelle steckt': re.search(r'^disabled', n['gegen'], re.M) and 'Boost an' not in kern(n['gegen']),
    '5-V-Ausgang: geht nicht an bei 3,4 V von aussen': re.search(r'^disabled', n['schwach'], re.M) and 'Boost an' not in kern(n['schwach']),
    '5-V-Ausgang: an, zaehlt nicht als Quelle, bleibt an': 'Boost an' in kern(n['frei']) and 'Boost aus' not in kern(n['frei']) and re.search(r'enabled\s+0\b', n['frei']) is not None and 'Boost aus' in kern(n['freiaus']),
    '5-V-Ausgang ueberlastet: bleibt aus': 'VBUS output off' in kern(n['ueberlast']) and kern(n['ueberlast']).count('Boost an') == 1,
    '5-V-Ausgang: aus bei 6 V von aussen': 'VBUS output off' in kern(n['hoch60v']) and 'Boost aus' in kern(n['hoch60v']),
    '5-V-Ausgang an: kein Standby': re.search(r'^rc=[1-9]', n['vschlaf'], re.M) is not None and 'Boost aus' not in kern(n['vschlaf']),
    'nach dem 5-V-Ausgang laedt es wieder': laedt(n['wiederladen']),
    'Stand am Anfang aus der Spannung': nah('zruhe', stand(4000)) and abs(w('zruhe', 'charge_full') / 1000 - GANZ) < 5 and w('zruhe', 'cycle_count') == 0,
    '2 A Last: Stand bleibt, Strom stimmt': nah('zlast2', stand(4000)) and nah('zlast4', stand(4000)) and abs(w('zlast2', 'current_now') + 2000000) < 1000 and -2000000 < w('zlast2', 'current_avg') < -800000 and w('zlast2', 'voltage_now') < 3840000,
    'acht Stunden Schlaf mit 50 mA: 400 mAh weniger': nah('zschlaf2', stand(4000) - 40000 / GANZ) and abs(w('zlast4', 'charge_counter') - w('zschlaf2', 'charge_counter') - 400000) < 25000,
    'Neustart: Stand bleibt, Spannung 12 mV daneben': w('zneustart', 'capacity') == w('zschlaf2', 'capacity') and f"stored {w('zschlaf2', 'capacity')}," in g['zneustart'],
    'lange aus, Akku fast leer: Spannung zaehlt': nah('zschublade', stand(3750), 2),
    'Zaehler auf null waehrend des Neustarts: Stand bleibt': w('zohne', 'capacity') == w('zschublade', 'capacity'),
    'Gelerntes zurueckschreiben, Unsinn abgelehnt': w('zgelernt', 'charge_full') == 6500000 and w('zgelernt', 'cycle_count') == int(160000 / GANZ) and '6500000 160000' in g['zgelernt'] and len(re.findall(r'^rc=[1-9]', g['zgelernt'], re.M)) == 3 and w('zgelernt', 'capacity') == w('zohne', 'capacity'),
    '0 Grad: 800 mA Last, Stand bleibt': nah('kruhe2', w('klast2', 'capacity')) and nah('kruhe2', stand(4000), 2),
    'Zaehler antwortet nicht: Stand aus der Spannung, Laden laeuft weiter': nah('astumm2', stand(4000), 2) and w('astumm2', 'current_now') is None and w('astumm2', 'capacity_error_margin') == 15 and laedt(g['astumm2']) and 'coulomb counter unusable' in g['astumm'],
    'Zaehler wieder da': w('agut2', 'current_now') is not None and laedt(g['agut2']) and 'works again' in g['agut'],
    'Zaehler steht still: erkannt, danach neu bei null, Stand bleibt': 'coulomb counter unusable' in g['asteht'] and w('asteht2', 'current_now') is None and nah('aneu2', stand(4000), 3) and w('aneu2', 'current_now') is not None,
    'Zaehler springt um 4 Ah: verworfen': nah('asprung2', stand(4000), 3),
    'Spannung nicht lesbar: kein Stand, danach wie vorher': w('aadc2', 'capacity') is None and nah('aadcgut2', stand(4000), 3),
    'leer unter Last: in Schritten auf 0': w('lvor', 'capacity') >= 3 and w('lleer2', 'capacity') == 0,
    'am Kabel steigt er wieder': w('lkabel2', 'capacity') >= 1,
    'Waerme: Zone des Akkus da, 25 Grad, GPU frei': stufe('w25') == (25, 0) and stufe('w44b') == (44, 0),
    'ab 45 Grad hoechstens die halbe Bremse': stufe('w48')[0] >= 47 and 0 < stufe('w48')[1] <= 5,
    'ab 50 Grad die ganze': stufe('w53')[1] == 9,
    'vorgetaeuschte 61 Grad schalten nicht ab': stufe('w61b') == (59, 9),
    'abgekuehlt: GPU wieder frei': stufe('wab2')[1] == 0,
    'kurz 65 Grad gemessen: schaltet nicht ab': stufe('w62d') == (25, 0),
    '65 Grad im Akku: schaltet nach drei Messungen ab': 'critical temperature reached' in g['waus'],
    '9 V: Schalter ist aus, dann fordert niemand etwas an': re.search(r'^N$', h['aus']['dcp'], re.M) is not None and laedt(h['aus']['auszeige']) and spannung5(h['aus']['auszeige']) and 'Netzteil auf' not in ''.join(h['aus'].values()) and
        not any(int(x, 16) & 8 for x in re.findall(r'schreibt 0x02 = 0x(\S+)', ''.join(kern(x) for x in h['aus'].values()))) and reg(h['aus']['auszeige'])['04'] == '1f' and reg(h['aus']['auszeige'])['00'][1:] == '6',
    '9 V: 2,05 A am Eingang, 3584 mA, nachgeben bei 8,2 V': all(neun(h[g]['hvzeige']) for g in ('waerme', 'weg', 'faellt', 'sprung', 'fuehler', 'adc', 'klebt', 'schlaf', 'weglad', 'stumm')),
    '9 V: laedt waehrend der Anforderung nicht': all(re.search(r'lader-test: laedt nicht\n(?:(?!lader-test: laedt\n)[\s\S])*Netzteil auf 9000(?:(?!lader-test: laedt\n)[\s\S])*Input at 9000', kern(h[g]['dcp']) + '\n' + kern(h[g]['hv'])) for g in ('waerme', 'weg', 'klebt', 'schlaf')),
    '9 V, Gehaeuse 41, 43, 45 Grad: 3200, 2944, 2752 mA, bleibt bei 9 V': all(ma(h['waerme'][x], y) and laedt(h['waerme'][x]) and 'Netzteil auf' not in h['waerme'][x] for x, y in (('g41', '32'), ('g43', '2e'), ('g45', '2b'))),
    '9 V, Gehaeuse 47 Grad: zurueck auf 5 V mit 512 mA': 'Netzteil auf 5000' in h['waerme']['g46'] and laedt(h['waerme']['g46']) and ma(h['waerme']['g46'], '08'),
    '9 V, Akku 7 Grad: 2304 mA, bleibt bei 9 V': ma(h['kuehl']['hkuehl'], '24') and laedt(h['kuehl']['hkuehl']) and 'Netzteil auf' not in h['kuehl']['hkuehl'],
    'Netzteil mit 11 W: nach dem Abschalten 9 V mit 1,4 A und 2368 mA': 'too weak' in ''.join(h['elf'].values()) and elf(h['elf']['elfzeige']),
    'danach ein starkes: wieder 2,05 A und 3584 mA': neun(h['elf']['elfstarkzeige']),
    'Netzteil mit 5 W: nach dem zweiten Abschalten 5 V, kein dritter Versuch': ''.join(h['fuenfw'].values()).count('schaltet bei') == 2 and laedt(h['fuenfw']['fuenfwzeige']) and spannung5(h['fuenfw']['fuenfwzeige']) and 'Netzteil auf 9000' not in h['fuenfw']['fuenfw'],
    'danach mit demselben Netzteil nicht noch einmal': all(spannung5(h['waerme'][x]) and 'Netzteil auf' not in h['waerme'][x] for x in ('g25', 'g25b')) and laedt(h['waerme']['g25b']),
    'neu angesteckt: wieder 9 V': 'Netzteil auf 9000' in h['waerme']['neuda'] + h['waerme']['neu9'] and laedt(h['waerme']['neu9']),
    'Abziehen bei 9 V: Grenzen fuer 5 V, keine Anforderung mehr': zurueck(h['weg']['abzeige']) and 'Halt: no-input' in h['weg']['abzeige'],
    'danach ein Rechner: 500 mA, 512 mA, keine Anforderung': laedt(h['weg']['sdpzeige']) and zurueck(h['weg']['sdpzeige']) and reg(h['weg']['sdpzeige'])['04'] == '08',
    'nach 9 V: 5-V-Ausgang geht ohne Quelle': 'Boost an' in kern(h['weg']['hvboost']),
    'Netzteil faellt auf 5 V: laedt mit 500 mA weiter': laedt(h['faellt']['faelltzeige']) and zurueck(h['faellt']['faelltzeige']) and 'back to 5 V' in h['faellt']['faellt'],
    'Netzteil liefert 12 V: nie geladen, dann 5 V mit 500 mA': 'Netzteil auf 12000' in h['zwoelf']['dcp'] + h['zwoelf']['zwoelf'] and 'Netzteil auf 5000' in h['zwoelf']['dcp'] + h['zwoelf']['zwoelf'] and laedt(h['zwoelf']['zwoelfzeige']) and zurueck(h['zwoelf']['zwoelfzeige']),
    'Netzteil springt von 9 auf 12 V: 5 V mit 500 mA': 'back to 5 V' in h['sprung']['sprung'] and laedt(h['sprung']['sprungzeige']) and zurueck(h['sprung']['sprungzeige']),
    'danach neu angesteckt: 9 V': 'Netzteil auf 9000' in h['sprung']['sprunggas'] + h['sprung']['wieder9'] and laedt(h['sprung']['wieder9']),
    'Netzteil kann nur 5 V: 2 A und 1984 mA wie sonst': 'has no 9 V' in h['fuenf']['dcp'] + h['fuenf']['nur5'] and laedt(h['fuenf']['nur5zeige']) and [reg(h['fuenf']['nur5zeige'])[x] for x in ('04', '0d')] == ['1f', '93'] and reg(h['fuenf']['nur5zeige'])['00'] == '26',
    'Fuehler auf der Platine faellt aus: 5 V mit 512 mA': laedt(h['fuehler']['platinezeige']) and spannung5(h['fuehler']['platinezeige']) and reg(h['fuehler']['platinezeige'])['04'] == '08' and 'Netzteil auf 5000' in h['fuehler']['platineweg'],
    'Fuehler am Akku faellt aus: Stopp und 5 V, danach laedt er mit 5 V': steht(h['adc']['adczeige'], 'no-reading') and 'Netzteil auf 5000' in h['adc']['adcweg'] and laedt(h['adc']['adcdazeige']) and spannung5(h['adc']['adcdazeige']),
    'Netzteil bleibt oben: laedt nicht, bis es abgezogen ist': 'Input stays at' in h['klebt']['klebt'] and 'kein Ladestrom' in h['klebt']['klebtzeige'] and 'Netzteil auf' not in h['klebt']['klebt'] and laedt(h['klebt']['klebtneu']),
    'Standby bei 9 V: vorher zurueck auf 5 V': zuerst(kern(h['schlaf']['hschlaf']), 'Netzteil auf 5000', 'wach nach') and laedt(h['schlaf']['hschlaflog']) and spannung5(h['schlaf']['hschlafzeige']),
    'Treiber bei 9 V entladen: 5 V, gesperrt': 'Netzteil auf 5000' in h['weglad']['hrmmod'] and 'Laden gesperrt' in h['weglad']['hrmmodzeige'] and zurueck(h['weglad']['hrmmodzeige']),
    'I2C faellt bei 9 V aus: Stopp ueber den Pin, danach 5 V mit 500 mA': '/CE = 1' in reihe(h['stumm']['hstumm']) and laedt(h['stumm']['hstummzeige']) and zurueck(h['stumm']['hstummzeige']),
    'kein ALARM': 'ALARM' not in alles + allesh,
    'kein Kernelfehler, keine Verbindung abgerissen': not re.search(r'WARN|BUG|Oops|Call trace|ABGERISSEN', (alles.replace(g['waus'], '') + allesh).replace('WARN|BUG|Oops|Call trace', '')),
}
for k, v in pruef.items(): print(('ok    ' if v else 'FEHLT ') + k)
gut = all(pruef.values())
print('LADETEST', 'BESTANDEN' if gut else 'FEHLGESCHLAGEN'); sys.exit(not gut)
