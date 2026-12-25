#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""strom-test.py: Bias-Regler des ktz8866 in QEMU mit simuliertem Chip und simulierten Pins.
Geprueft: nur mit Licht aus, Reihenfolge wie Xiaomi, Spannungen nur nach HWEN low geschrieben,
Bias bleibt aus, wenn der Chip die Spannungen nicht annimmt. "ALARM" meldet die Attrappe, sobald
ein Bias-Ausgang mit falscher Spannung an ist."""
import os, re, subprocess, sys, time
os.chdir(os.path.dirname(os.path.abspath(__file__)))
q = subprocess.Popen(['qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76', '-smp', '8', '-m', '4G',
    '-display', 'none', '-serial', 'pty', '-monitor', 'none', '-no-reboot', '-nic', 'none',
    '-kernel', '../bau/out-qemu/arch/arm64/boot/Image'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
def marke(n): return f'echo "MARKE {n}" >/dev/kmsg'
H = '/sys/module/ktz8866/parameters/hwen_off'
an, aus = 'echo enabled >$Z; echo "rc $? $(cat $Z)"', 'echo disabled >$Z; echo "rc $? $(cat $Z)"'
schritte = [
    ['60', 'export TESTLAUF=1', 'dmesg -n 1', 'licht', 'insmod /lib/modules/userspace-consumer.ko; sleep 1',
     'Z=$(find /sys/devices/platform/bias-test -name state); echo "START $(cat $Z)"'],
    ['40', marke('licht_an'), aus, marke('stufe1'), 'licht aus', aus, an],
    ['40', marke('stufe2'), f'echo 1 >{H}', aus, 'i2cget -f -y 0 0x11 0x09 || echo STUMM', marke('dunkel'),
     'echo 1000 >/sys/class/backlight/ktz8866-backlight/brightness', marke('wieder'), an, 'licht setze 1100'],
    ['40', marke('kaputt'), 'licht aus', aus, 'echo 1 >/sys/module/i2c_ktz8866_test/parameters/kaputt', marke('versuch'), an, marke('ende')],
    ['30', 'dmesg | grep -E "MARKE|ktz-test|ktz8866|bias|WARNING|BUG|Oops|Internal error"'],
]
rc = True
try:
    env = dict(os.environ, PORT=re.search(r'/dev/pts/\d+', q.stdout.readline()).group()); time.sleep(12)
    log = ''
    for b in schritte:
        r = subprocess.run([sys.executable, '-I', '../werkzeuge/seriell.py', *b], env=env, capture_output=True, text=True)
        log += r.stdout; rc &= r.returncode == 0
finally:
    q.terminate(); q.wait()
open('../logs/qemu-strom.log', 'w').write(log)
kern = log.split('dmesg | grep -E')[-1]
teil = {t.split('\n', 1)[0].strip().split('"')[0]: re.findall(r'schreibt 0x([0-9a-f]{2}) = 0x([0-9a-f]{2})|Pin (\d+) = (\d)', t)
        for t in kern.split('MARKE ')[1:]}
folge = {k: ' '.join((f'{a}={b}' if a else f'P{c}={d}') for a, b, c, d in v) for k, v in teil.items()}
for k, v in folge.items(): print(f'      {k}: {v}')
conf = '02=70 03=85 15=ac 09=98 0c=26 0d=20 0e=20 08=0f'
pruef = {
    'Laden: Bias bleibt an, nichts geschrieben ausser Licht': 'START enabled' in log and not re.search(r'schreibt 0x(09|0c|0d|0e|15|02)|Pin (150|151|12) = 0', kern.split('MARKE ')[0]),
    'mit Licht an abgelehnt': folge.get('licht_an') == '',
    'Stufe 1: aus und an wie Xiaomi, keine Spannung geschrieben': folge.get('stufe1', '').endswith('09=9c 09=98 09=18 09=98 09=9c 09=9e') and not re.search(r'0[cde]=|P\d', folge.get('stufe1', '')),
    'Stufe 2: erst Bias aus, dann Pins low, HWEN zuletzt': folge.get('stufe2') == '09=9c 09=98 09=18 P150=0 P151=0 P12=0',
    'Chip stumm, Helligkeit schreibt nichts': 'STUMM' in log and folge.get('dunkel') == '',
    'Stufe 2: HWEN, Tabelle wie Xiaomi, dann Bias': folge.get('wieder', '').startswith(f'P12=1 P150=1 P151=1 {conf} 09=98 09=9c 09=9e'),
    'Licht danach wieder an (0x03=0xcd, 0x08=0x4f)': '03=cd' in folge.get('wieder', '') and '08=4f' in folge.get('wieder', ''),
    'falsche Spannung: Bias bleibt aus, HWEN low': re.search(r'09=9[ce]', folge.get('versuch', 'x09=9c')) is None and folge['versuch'].endswith('P12=0') and 'LCD bias stays off' in kern,
    'nie ein ALARM': 'ALARM' not in kern,
    'kein Oops/BUG/WARNING': re.search(r'^\[[ 0-9.]+\].*(WARNING:|BUG:|Oops:|Internal error)', kern, re.M) is None,
}
for k, v in pruef.items(): print(('ok    ' if v else 'FEHLT ') + k)
gut = rc and all(pruef.values())
print('STROMTEST', 'BESTANDEN' if gut else 'FEHLGESCHLAGEN'); sys.exit(not gut)
