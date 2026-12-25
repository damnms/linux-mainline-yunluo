#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""funk-test.py: die echten ConnSys-Treiber gegen nachgebildete Register (bau/pruefung/connsys-test.c), vier Faelle:
gut    Stufe 1 und 2 von `wlan`: Regler, Chip und Funkteil erkennen, danach alles wieder aus
fremd  Funkteil MT6635 statt MT6631: Abbruch, keine Suche ueber die Pins und Regler des MT6635, alles aus
stumm  Stufe 3 ohne antwortende Firmware: der Treiber gibt nach zehn Versuchen auf, alles aus
module WLAN- und Bluetooth-Module laden, ohne ein Register zu schreiben; wifi.cfg
       kommt im Treiber vollstaendig an (cfg-test); das Paket funk.tar.gz laeuft
Alle Faelle: nur erlaubte Register und PMIC-Register, keine Kernelwarnung."""
import os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
os.chdir(os.path.dirname(os.path.abspath(__file__)))
# Bereiche, die ConnSys schreiben darf
REG = [(0x10001080, 0x100010d7), (0x100012a0, 0x100012af), (0x10001380, 0x1000138b), (0x10001c14, 0x10001c17),
    (0x10005460, 0x10005463), (0x10005470, 0x10005473), (0x11ea0010, 0x11ea0013), (0x10006000, 0x10006003),
    (0x10006304, 0x10006307), (0x10007018, 0x1000701b), (0x1024c014, 0x1024c017), (0x1100c000, 0x1100cfff),
    (0x10217b00, 0x10217bff), (0x18000000, 0x18ffffff)]
PMIC = {0x1c58, 0x1c5a, 0x1c60, 0x1d1c, 0x1d1e, 0x1d24, 0x1d88, 0x1d8a, 0x1d8c, 0x1d8e, 0x1d90}
def lauf(name, schritte):
    q = subprocess.Popen(['qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76', '-smp', '8', '-m', '4G',
        '-display', 'none', '-serial', 'pty', '-monitor', 'none', '-no-reboot', '-nic', 'none',
        '-kernel', '../bau/out-qemu/arch/arm64/boot/Image'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    log = ''
    try:
        env = dict(os.environ, PORT=re.search(r'/dev/pts/\d+', q.stdout.readline()).group()); time.sleep(8)
        if name == 'module':
            r = subprocess.run([sys.executable, '-I', '../werkzeuge/senden.py', '../funk/funk.tar.gz', '/run/funk.tar.gz'], env=env, capture_output=True, text=True); log += r.stdout + r.stderr
        for b in schritte:
            r = subprocess.run([sys.executable, '-I', '../werkzeuge/seriell.py', *b], env=env, capture_output=True, text=True)
            log += r.stdout
            if r.returncode: log += '\nABGEBROCHEN ' + r.stderr; break
    finally:
        q.terminate(); q.wait()
    open(f'../logs/qemu-funk-{name}.log', 'w').write(log)
    return log
A = ['export TESTLAUF=1', 'dmesg -n 1']
AUS = 'echo ENDE; wlan zustand'
LOG = ['20', 'dmesg | grep -v "BTIF\\|: 0x10217b"']
FAELLE = {
    'gut': [['30', *A, 'wlan 2 >/dev/null; echo rc $?', AUS], LOG],
    'fremd': [['30', *A, 'insmod /lib/modules/connsys-test.ko adie=0x6635', 'wlan 2 >/dev/null; echo rc $?', AUS], LOG],
    'stumm': [['58', *A, 'wlan 3 >/run/wlan.log; echo rc $?', AUS], ['20', 'grep -v "BTIF\\|: 0x10217b" /run/wlan.log']],
    'module': [['50', *A, 'wlan 2 >/dev/null; echo rc $?', 'dmesg | grep -c conn-test',
        'cd /lib/modules; for m in rfkill cfg80211 wmt_chrdev_wifi wlan_drv_gen4m_6789 ecc kpp ecdh_generic crc16 libaes bluetooth hci_mtk_stp; do [ -d /sys/module/$m ] || insmod $m.ko || echo FEHLER $m; done; cd /',
        'dmesg | grep -c conn-test',
        'a() { echo 0x$(awk -v n=$1 \'$3 == n {print $1; exit}\' /proc/kallsyms); }; insmod /lib/modules/cfg-test.ko init=$(a wlanCfgInit) get=$(a wlanCfgGet)',
        'grep -c "^wlan_drv_gen4m_6789\\|^hci_mtk_stp" /proc/modules', AUS,
        'tar xzf /run/funk.tar.gz -C /run; for p in "iw --version" "wpa_supplicant -v" "wpa_cli -v" "iperf3 --version" "btmgmt --version"; do echo "WERKZEUG $(/run/funk/start $p 2>&1 | head -n1)"; done'], LOG],
}
schlecht = []
def pruef(name, gut, text=''):
    print('ok   ' if gut else 'FEHLT', name, text)
    if not gut: schlecht.append(name)
with ThreadPoolExecutor(4) as t: logs = dict(zip(FAELLE, t.map(lambda k: lauf(k, FAELLE[k]), FAELLE)))
for n, log in logs.items():
    log = log.replace('\r', '')
    reg = [(int(a, 16), int(w, 16)) for a, w in re.findall(r'conn-test: (0x\w+): (0x\w+)', log)]
    ab2 = log[log.find('wlan: Stufe 2'):]
    pmic = {int(a, 16) for a in re.findall(r'pmic-test: (0x\w+):', ab2)}
    fremd = sorted({hex(a) for a, _ in reg if not any(u <= a <= o for u, o in REG)} | {'pmic ' + hex(a) for a in pmic - PMIC})
    pruef(f'{n}: nur erlaubte Register', reg and pmic and not fremd, f'{len(reg)} Schreibzugriffe auf {len({a for a, _ in reg})} Register, {len(pmic)} PMIC-Register {fremd or ""}')
    ende = log[log.rfind('\nENDE\n'):][:300]
    pruef(f'{n}: am Ende alles aus', re.search(r'Domain conn: off', ende) and len(re.findall(r'vcn\d+: \d+ disabled', ende)) == 3)
    pruef(f'{n}: letzter Domain-Schreibzugriff ist aus', [w for a, w in reg if a == 0x10006304][-1:] == [0x12])
    pruef(f'{n}: keine Kernelwarnung', not re.search(r'WARNING:|BUG:|Oops|Call trace|Unbalanced|unbalanced|ABGEBROCHEN', log))
rc = {n: re.search(r'\nrc (\d+)', l.replace('\r', '')) for n, l in logs.items()}
rc = {n: m and m[1] for n, m in rc.items()}
pruef('gut: Chip 0x6789 und Funkteil 0x6631 erkannt', rc['gut'] == '0' and 'Funkteil 0x6631' in logs['gut'])
an = [int(w, 16) for w in re.findall(r'conn-test: 0x10006304: (0x\w+)', logs['gut'])]
pruef('gut: Domain einmal an und aus', an == [0x4, 0xc, 0xd, 0xf, 0x1f, 0x1e, 0x16, 0x12])
pruef('fremd: abgebrochen', rc['fremd'] == '1' and 'ABBRUCH: Chip nicht erkannt' in logs['fremd'])
pruef('stumm: abgebrochen', rc['stumm'] == '1' and 'ABBRUCH: Firmware laeuft nicht' in logs['stumm'])
m = re.findall(r'\n(\d+)\n', logs['module'].replace('\r', '').replace('\n', '\n\n'))
pruef('module: Laden schreibt kein Register', len(m) >= 3 and m[0] == m[1] and m[2] == '2', str(m[:3]))
pruef('module: WLAN-Treiber nimmt sein Geraet an', re.search(r'mtk_axi_probe\(\) done, ret: 0\b', logs['module']) and 'probe with driver wlan failed' not in logs['module'])
e = re.search(r'cfg-test: (\d+) Eintraege, (\d+) falsch', logs['module'])
pruef('module: wifi.cfg kommt vollstaendig an', e and int(e[1]) > 15 and e[2] == '0' and 'cfg-test: Land CH\n' in logs['module'].replace('\r', ''), e and e[0])
w = re.findall(r'\nWERKZEUG (.*)', logs['module'].replace('\r', ''))
pruef('module: Werkzeuge starten', len(w) == 5 and not any(re.search('not found|error|No such', z) for z in w), str(w))
print('GUT' if not schlecht else f'{len(schlecht)} FEHLER'); sys.exit(bool(schlecht))
