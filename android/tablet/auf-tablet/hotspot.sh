# SPDX-License-Identifier: GPL-2.0-only
# hotspot.sh: Hotspot neben dem verbundenen WLAN, rund 2 Minuten. Name und Passwort nur fuer diesen Test, die Einstellungen bleiben. Zeigt keine Namen und Adressen
s=0; soll() { if [ "$2" = "$3" ]; then echo "gut    $1: $2"; else echo "FEHLER $1: $2 (soll $3)"; s=1; fi; }
art() { iw dev $1 info 2>/dev/null | sed -n 's/^.*type //p'; }
kanal() { iw dev $1 info 2>/dev/null | sed -n 's/^.*channel \([0-9]*\) .*/\1/p'; }
wlan() { iw dev wlan0 link | grep -q '^Connected' && echo verbunden || echo getrennt; }
seit() { iw dev wlan0 station dump | sed -n 's/^.*connected time:[^0-9]*\([0-9]*\).*/\1/p'; }
gegen() { g=$(ip route show table wlan0 | sed -n 's/^default via \([0-9.]*\).*/\1/p' | head -1); for p in 53 80 443; do nc -z -w 3 "$g" $p >/dev/null 2>&1 && { echo erreichbar; return; }; done; echo stumm; }
bis() { i=0; while [ "$(eval "$1")" != "$2" ] && [ $i -lt $3 ]; do sleep 1; i=$((i + 1)); done; }
an() { cmd wifi start-softap yunluo-pruefung wpa2 "$(od -An -N8 -tx1 /dev/urandom | tr -d ' \n')" -b $1 >/dev/null 2>&1; bis 'art wlan1' AP 15; }
aus() { cmd wifi stop-softap >/dev/null 2>&1; bis 'art wlan1' managed 15; }
# Radarkanal: Der Hotspot nimmt einen eigenen Kanal aus der Liste in WifiResOverlay, sonst den des WLANs
radar() { [ "$1" -ge 52 ] && [ "$1" -le 144 ]; }
passt() { k=$(kanal wlan0); h=$(kanal wlan1); radar "$k" || { [ "$h" = "$k" ] && echo ja || echo nein; return; }; case "$1 $h" in "5 36"|"5 44"|"5 149"|"5 157"|"2 6") echo ja;; *) echo nein;; esac; }
a=$(date +%s); soll "Eigenschaft" "$(getprop wifi.concurrent.interface)" wlan1; soll "wlan1 bereit" "$(art wlan1)" managed
soll "WLAN" "$(wlan)" verbunden; k=$(kanal wlan0); echo "       WLAN auf Kanal $k"; [ $s = 0 ] || { echo FEHLER; exit 1; }
for b in 5 2; do
	an $b; soll "Hotspot, gewaehlt $b GHz" "$(art wlan1)" AP; soll "Kanal $(kanal wlan1) neben WLAN auf $(kanal wlan0)" "$(passt $b)" ja
	for i in 1 2 3; do sleep 4; soll "WLAN daneben, $((i * 4)) s" "$(wlan), Router $(gegen)" "verbunden, Router erreichbar"; done
	soll "Hotspot laeuft noch" "$(art wlan1) $(cat /sys/class/net/wlan1/operstate)" "AP up"
	soll "Adresse am Hotspot" "$(ip -4 addr show wlan1 | grep -c inet)" 1
	aus; soll "wlan1 wieder frei" "$(art wlan1) $(cat /sys/class/net/wlan1/operstate)" "managed down"
done
[ "$(seit)" -ge $(($(date +%s) - a - 5)) ] && soll "WLAN ohne Unterbrechung" ja ja || soll "WLAN ohne Unterbrechung" nein ja
# Zuerst der Hotspot, dann das WLAN: Er zieht auf dessen Kanal um. Auf einem Radarkanal bleibt er, wo er ist
svc wifi disable; sleep 3; an 2; soll "Hotspot ohne WLAN" "$(art wlan1)" AP; echo "       Hotspot auf Kanal $(kanal wlan1)"
svc wifi enable; bis wlan verbunden 40; bis 'passt 2' ja 30; bis gegen erreichbar 15; soll "Hotspot auf $(kanal wlan1) neben WLAN auf $(kanal wlan0)" "$(art wlan1) $(passt 2), WLAN $(wlan), Router $(gegen)" "AP ja, WLAN verbunden, Router erreichbar"
aus; sleep 2; soll "WLAN bleibt nach dem Hotspot" "$(wlan)" verbunden
soll "SELinux-Meldungen von yunluo-funk.sh und iw" "$(dmesg | grep -c 'avc: *denied.*yunluo_start')" 0
soll "Kernelfehler" "$(dmesg | grep -cE 'BUG:|Oops|Call trace|cut here')" 0
input keyevent 223; [ $s = 0 ] && echo BESTANDEN || echo FEHLER
