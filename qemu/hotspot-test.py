#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""hotspot-test.py [FALL...]: Hotspot auf wlan1 neben dem verbundenen wlan0, mit dem offenen Treiber mt7615e gegen die nachgebildete Funkeinheit.
neben    beide auf Kanal 36: Klient am Hotspot und WLAN antworten, danach ist wlan1 frei, zweiter Start geht
neben20  dasselbe mit 20 MHz am Hotspot
zwei     WLAN auf Kanal 36, Hotspot auf Kanal 6, so steht es kurz nach einem Kanalwechsel des WLANs
kanaele, kanaele2  jeder Kanal, auf dem ein WLAN ohne Radarpruefung laufen kann
radar    WLAN auf Radarkanal 100, Hotspot auf den Kanaelen, die er selbst waehlt
wechsel  WLAN wechselt vom gemeinsamen Kanal 36 auf 100, der Hotspot bleibt; danach auf 149, der Hotspot startet dort neu
dfs      Hotspot auf einem Radarkanal startet nicht, das WLAN bleibt verbunden
land     Wechsel in ein Land, dessen Grenzen die Firmware nicht nimmt, beendet Hotspot und WLAN
gruppe   Wi-Fi Direct neben dem WLAN geht mit ungenutztem wlan1 wie ohne
standby  zweimal schlafen mit ungenutztem wlan1, ein Ping weckt
wlan1 entsteht mit dem Befehl aus android/geraet/init/yunluo-funk.sh.
HOSTAPD=DATEI: hostapd aus qemu/hostapd-bauen.sh, Vorgabe tmp/hostapd/hostapd. ABBILD=DATEI: QEMU-Kernel mit funk-emu und funk-offen, Vorgabe bau/out-qemu/arch/arm64/boot/Image.
EMU=DATEI: funk-emu.ko mit waehlbarem Kanal, ersetzt das im Abbild. ANZAHL=N: so viele zugleich, je bis 4 GB, Vorgabe 9."""
import os, re, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
P = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); os.makedirs(P + '/logs', exist_ok=True)
ABBILD = os.environ.get('ABBILD', P + '/bau/out-qemu/arch/arm64/boot/Image')
EMU = os.environ.get('EMU')
HOSTAPD = os.environ.get('HOSTAPD', P + '/tmp/hostapd/hostapd')
anlegen = re.search(r'\{ (set -- .*?; iw .*?) 2>/dev/kmsg; \}', open(P + '/android/geraet/init/yunluo-funk.sh').read())[1].replace('; iw ', '; $F iw ')
SCHRITT = r'''
F=/run/funk/start; sag() { echo "hotspot: $*" >/dev/kmsg; }
wlan1() { [ -d /run/funk ] || cp -r /funk /run/; ''' + anlegen + r'''
	sag "wlan1 $(cat /sys/class/net/wlan1/operstate), $(cut -c1-2 /sys/class/net/wlan1/address), gleich wlan0 $(cmp -s /sys/class/net/wlan0/address /sys/class/net/wlan1/address && echo ja || echo nein)"; }
an() {	# KANAL [20]: Vorgaben wie CreateHostapdConfig() in hostapd/aidl, mit android/quellen/hostapd
	h=+; case $1 in 40|48|153|161) h=-;; esac
	b="ht_capab=[HT40$h]\nvht_oper_chwidth=1\nvht_oper_centr_freq_seg0_idx=$(($1 < 149 ? ($1 - 36) / 16 * 16 + 42 : ($1 - 149) / 16 * 16 + 155))"; m=a; v=1
	[ "$2" != 20 ] || b="vht_oper_chwidth=0"; [ $1 -gt 14 ] || { b=; m=g; v=0; }
	printf "interface=wlan1\ndriver=nl80211\nctrl_interface=/run/ap\nssid=hotspot\nhw_mode=$m\nchannel=$1\nieee80211n=1\nieee80211ac=$v\n$b\nwpa=2\nwpa_key_mgmt=WPA-PSK\nrsn_pairwise=CCMP\nwpa_psk=$(printf '5a%.0s' $(seq 32))\n" >/run/ap.conf
	/run/hostapd -B -P /run/ap.pid /run/ap.conf; i=0
	while [ "$(cat /sys/class/net/wlan1/operstate)" != up ] && [ $i -lt ${3:-8} ]; do sleep 1; i=$((i + 1)); done
	ip addr add 10.9.8.1/24 dev wlan1 2>/dev/null; zeig an; }
zeig() { sag "$1: $(for n in wlan0 wlan1; do echo "$n $(cat /sys/class/net/$n/operstate) $($F iw dev $n info | sed -n 's/^.*type //p; s/^.*channel \([0-9]*\) .*width: \([0-9]*\).*/\1 \2/p' | tr '\n' ' ')"; done | tr '\n' ' ')"; }
router() { echo $1 >/sys/module/funk_emu/parameters/wechsel; sleep 4; zeig "router $1"; }
klient() { sleep 6; ping -c 14 -W 5 10.9.8.2 >/run/ping.txt; sag "Klient: $(grep received /run/ping.txt)"; }
daneben() { ping -c 3 -W 3 10.9.9.1 >/run/ping.txt; sag "WLAN daneben: $(grep received /run/ping.txt)"; }
aus() { ! [ -f /run/ap.pid ] || kill "$(cat /run/ap.pid)"; sleep 2; ip addr flush dev wlan1; zeig aus; }
'''
B = 'funk-offen wlan; wlan1; BLEIB=1 funk-offen verbinden; '
FAELLE = {
    'neben': (B + 'an 36; klient; daneben; aus; daneben; an 36; daneben; aus', 'funk-offen trennen aus'),
    'neben20': (B + 'an 36 20; klient; daneben; aus; daneben', 'funk-offen trennen aus'),
    'zwei': (B + 'an 6; klient; daneben; aus; daneben', 'funk-offen trennen aus'),
    'kanaele': (B + 'for k in 40 44 48; do an $k; aus; done; an 165 20; aus; daneben', 'funk-offen trennen aus'),
    'kanaele2': (B + 'for k in 149 153 157 161; do an $k; aus; done; an 13; aus; daneben', 'funk-offen trennen aus'),
    'radar': (B + 'for k in 36 6; do an $k; klient; daneben; aus; daneben; done; for k in 44 149 157; do an $k; daneben; aus; done', 'funk-offen trennen aus'),
    'wechsel': (B + 'an 36; klient; router 100; daneben; ping -c 3 -W 5 10.9.8.2 >/run/ping.txt; sag "Klient danach: $(grep received /run/ping.txt)"; router 149; daneben; aus; an 149; daneben; aus', 'funk-offen trennen aus'),
    'dfs': (B + 'an 52 20; daneben; aus; daneben', 'funk-offen trennen aus'),
    'land': (B + 'an 36; klient; $F iw reg set GL; sleep 12; zeig land; aus', 'funk-offen trennen aus'),
    'gruppe': (B + 'export BLEIB=1 MHZ=2437; funk-offen gruppe; zeig gruppe', 'funk-offen trennen aus'),
    'standby': ('funk-offen wlan; wlan1; STANDBY=1 funk-offen verbinden; zeig standby', 'funk-offen aus'),
}
def lauf(name, nochmal=True):
    log = ''; q = subprocess.Popen(['qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76', '-smp', '4', '-m', '4G',
        '-display', 'none', '-serial', 'pty', '-monitor', 'none', '-no-reboot', '-nic', 'none', '-kernel', ABBILD], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        env = dict(os.environ, PORT=re.search(r'/dev/pts/\d+', q.stdout.readline()).group()); time.sleep(8)
        with tempfile.NamedTemporaryFile('w') as f:
            f.write(SCHRITT + f'export TESTLAUF=1 EMU={"kanal_ap=100" if name == "radar" else ""}\n' + '\n'.join(FAELLE[name]) + '\n'); f.flush()
            for w in ([['senden.py', EMU, '/lib/modules/funk-emu.ko']] if EMU else []) + [['senden.py', f.name, '/run/hotspot.sh'], ['senden.py', HOSTAPD, '/run/hostapd'], ['seriell.py', '150', 'dmesg -n 1; chmod 755 /run/hostapd', 'sh /run/hotspot.sh >/run/aus.txt 2>&1'], ['seriell.py', '20', 'dmesg; tail -n 30 /run/aus.txt']]:
                r = subprocess.run([sys.executable, '-I', f'{P}/werkzeuge/{w[0]}', *w[1:]], env=env, capture_output=True, text=True); log += r.stdout
                if r.returncode: log += '\nABGEBROCHEN ' + r.stderr; break
    finally:
        q.terminate(); q.wait()
    open(f'{P}/logs/qemu-hotspot-{name}.log', 'w').write(log)
    # funk-emu loescht beim Quittieren auch einen Interrupt, der gerade erst kam. Dann fehlt selten die Zusage fuer den Kanal
    if nochmal and 'no time on the channel' in log: print('wiederholt', name, 'Interrupt in der Nachbildung verloren'); return lauf(name, False)
    return log.replace('\r', '')
schlecht = []
def pruef(name, gut, text=''):
    print('ok   ' if gut else 'FEHLT', name, text)
    if not gut: schlecht.append(name)
def liste(log):   # Befehle an die Firmware: Nummer, Nutzlast
    d = {}
    for nr, cid, o, h in re.findall(r'funk-emu: Nutzlast (\d+) (\w\w) (\d+) ([0-9a-f]+)$', log, re.M): d.setdefault((int(nr), cid), {})[int(o)] = h
    return [(c, bytes.fromhex(''.join(x[o] for o in sorted(x)))) for (n, c), x in sorted(d.items())]
faelle = sys.argv[1:] or list(FAELLE)
with ThreadPoolExecutor(int(os.environ.get('ANZAHL', 9))) as t: logs = dict(zip(faelle, t.map(lauf, faelle)))
for n, log in logs.items():
    s = re.findall(r'hotspot: (.*)', log); an = [x for x in s if x.startswith('an:')]; aus = [x for x in s if x.startswith('aus:')]
    pruef(f'{n}: keine Kernelwarnung, alles entladen', not re.search(r'WARNING:|cut here|BUG:|Oops|Call trace|nbalanced|ABGEBROCHEN|AUSSERHALB|OHNE |FALSCH|get quiet|own failed|Modul \S+ bleibt', log) and re.search(r'funk: Domain off.*disabled.*disabled.*disabled', log))
    pruef(f'{n}: wlan1 mit eigener Adresse, WLAN verbunden', any(re.fullmatch(r'wlan1 down, 02, gleich wlan0 nein', x) for x in s) and 'verbinden: up' in log, s[:1])
    if n in ('neben', 'neben20', 'zwei'):
        kanal = '6 20' if n == 'zwei' else '36 20' if n == 'neben20' else '36 80'
        pruef(f'{n}: Hotspot neben dem WLAN', an and all(re.match(rf'an: wlan0 up managed 36 \d+ +wlan1 up AP {kanal}', x) for x in an), an)
        k = [x for x in s if x.startswith('Klient:')]; d = [x for x in s if x.startswith('WLAN daneben:')]
        pruef(f'{n}: Klient und WLAN antworten', len(k) == 1 and d and all(' 0% packet loss' in x for x in k + d), f'{len(k)} und {len(d)} Mal')
        pruef(f'{n}: Handschlag am Hotspot', log.count('Klient: Handschlag 3: stimmt, Gruppenschluessel stimmt') == len(an))
        pruef(f'{n}: danach wlan1 frei, WLAN verbunden', aus and all(re.match(r'aus: wlan0 up managed 36 \d+ +wlan1 down managed', x) for x in aus), aus[-1:])
        # 0x5b ist die Sendegrenze der Station, der Hotspot bekommt bei gen4m keine
        c = [c for c, _ in liste(log)]; pruef(f'{n}: Hotspot auf dem zweiten Netz, ohne eigene Grenze', '5b' in c and '15' in c and '5b' not in c[c.index('15'):] and {d[0] for c, d in liste(log) if c == '15'} == {1})
    if n.startswith('kanaele'):   # auf 36 funkt schon das WLAN, hostapd macht deshalb aus 40 mit 36 die 36 mit 40
        erg = [re.search(r'wlan1 up AP (\d+) (\d+)', x) for x in an]; k = [m and m[1] for m in erg]
        pruef(f'{n}: Hotspot startet auf jedem Kanal, WLAN bleibt verbunden', all(m and m[2] == ('80' if m[1] in '36 44 48 149 153 157 161'.split() else '20') for m in erg) and k == ('36 44 48 165' if n == 'kanaele' else '149 153 157 161 13').split() and all('wlan0 up managed 36' in x for x in an + aus) and ' 0% packet loss' in s[-1], ', '.join(f'{m[1]}: {m[2]} MHz' if m else 'keiner' for m in erg))
    if n == 'radar':
        erg = [re.search(r'wlan0 up managed 100 \d+ +wlan1 up AP (\d+) (\d+)', x) for x in an]; k = [x for x in s if x.startswith('Klient:')]; d = [x for x in s if x.startswith('WLAN daneben:')]
        pruef('radar: Hotspot auf eigenem Kanal, WLAN bleibt auf 100', [m and m.groups() for m in erg] == [('36', '80'), ('6', '20'), ('44', '80'), ('149', '80'), ('157', '80')] and all('wlan0 up managed 100' in x for x in aus), ', '.join(f'{m[1]}: {m[2]} MHz' if m else 'keiner' for m in erg))
        pruef('radar: Klient und WLAN antworten', len(k) == 2 and len(d) == 7 and all(' 0% packet loss' in x for x in k + d), f'{len(k)} und {len(d)} Mal')
    if n == 'wechsel':
        x = [x for x in s if x.startswith('router')]; d = [x for x in s if x.startswith(('WLAN daneben:', 'Klient'))]
        pruef('wechsel: Hotspot bleibt auf 36, startet dann auf 149', len(x) == 2 and re.search(r'wlan0 up managed 100 \d+ +wlan1 up AP 36 80', x[0]) and re.search(r'wlan0 up managed 149 \d+ +wlan1 up AP 36 80', x[1]) and len(an) == 2 and re.search(r'wlan0 up managed 149 \d+ +wlan1 up AP 149 80', an[1]), x)
        pruef('wechsel: Klient und WLAN antworten', len(d) == 5 and all(' 0% packet loss' in x for x in d), d)
    if n == 'dfs': pruef('dfs: kein Hotspot, WLAN bleibt', an and re.search(r'wlan0 up managed 36', an[0]) and 'wlan1 up' not in an[0] and 'Zugangspunkt an,' not in log and any(' 0% packet loss' in x for x in s), an)
    if n == 'land':
        x = [x for x in s if x.startswith('land:')]; w = log[log.rfind('Zugangspunkt aus'):]
        pruef('land: Hotspot lief, beide beendet, danach nichts gesendet', an and 'wlan1 up AP' in an[0] and x and ' up ' not in x[0] and not re.search(r'funk-emu: (Rahmen|Daten) ', w), x)
    if n == 'gruppe': pruef('gruppe: wie ohne wlan1', 'Ping zum Klienten: 14 packets transmitted, 14 packets received' in log and 'Ping daneben: 3 packets transmitted, 3 packets received' in log and any('wlan0 up' in x and 'wlan1 down' in x for x in s), s[-1:])
    if n == 'standby':
        w = log.partition('Ping gross')[2]
        pruef('standby: ein Ping weckt, Verbindung haelt', w.count('Weckruf, Eigentum Firmware') == 2 and w.count('Weckruf beantwortet') == 2 and 'Ping nach Standby: 3 packets transmitted, 3 packets received, 0% packet loss, up' in w and 'abgebrochen' not in w)
        pruef('standby: die Firmware erfaehrt nichts von wlan1', re.search('0a c1 10 58 c1 10 58 0a', ' '.join(c for c, _ in liste(w))) and not any(c == '11' and d[0] == 1 for c, d in liste(w)))
print('GUT' if not schlecht else f'{len(schlecht)} FEHLER'); sys.exit(bool(schlecht))
