#!/system/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# Auf dem Tablet, gestartet von kopfhoerer.sh auf dem PC, Ergebnis kopfhoerer.txt. Laeuft ohne adb weiter: D+ und D- gehen in beiden Tests zeitweise an die
# Kopfhoerer.   ohne: Umschalten und Melden mit dem Testmodul, ohne Adapter.   mit SEKUNDEN: so lange mitschreiben, was ein Adapter ausloest
D=/data/local/tmp; art=$1; dauer=${2:-120}; [ "$art" = mit ] || dauer=60; M=/vendor/lib/modules; C=/sys/class/typec/port0
exec >$D/kopfhoerer.txt 2>&1
sag() { echo "$(cut -d' ' -f1 /proc/uptime) $*"; }
grep -q ' /sys/kernel/debug ' /proc/mounts || { mount -t debugfs none /sys/kernel/debug && eingehaengt=1; }
insmod $M/i2c-dev.ko && i2cdev=1; sleep 1; B=$(ls -d /sys/bus/i2c/devices/*-0042 | sed 's,.*/\([0-9]*\)-0042,\1,' | head -n 1); I=/proc/bus/input/devices; X=/sys/module/kopfhoerertest/parameters
# Kennung (88 ET7480, f1 DIO4480, 49 baugleich zum ET7480), Schalter, Auswahl, Zustand (06, 07), Erkennung (12), Stecker (17: 1 nichts, 2 ohne, 4 und 8 mit Mikrofon)
register() { [ -z "$B" ] || echo "Umschalter: $(for r in 00 04 05 06 07 12 17; do echo "$r=$(i2cget -f -y $B 0x42 0x$r)"; done | tr '\n' ' ')"; }
# Vom Ton nur die Arten der Ausgaenge, keine Namen oder Adressen von Geraeten
ton() { echo "Ausgang: $(dumpsys media.audio_flinger 2>/dev/null | grep -i 'Output devices' | grep -o 'AUDIO_DEVICE_OUT_[A-Z_]*' | sort -u | tr '\n' ' ')"
	echo "Android: $(dumpsys audio | grep -A1 'Connected devices:' | grep -oE 'type:0x[0-9a-f]+ \(head[a-z]*\)' | sort -u | tr '\n' ' ')"
	tinymix2 -D 0 contents | grep -E 'HPL Mux|HPR Mux|LOL Mux|RCV Mux|Headphone Volume|Headphone Jack|Headset Mic Jack' | tr '\t' ' ' | tr -s ' ' | cut -d' ' -f4- | sed 's/^/  /'; }
lage() { echo "Gegenstelle: $(cat $C-partner/accessory_mode 2>/dev/null || echo keine), Rolle: $(cat $C/data_role), USB: $(cat /sys/class/udc/*/state), Netz: $(cat /sys/class/power_supply/bq25890-charger-0/online)"; register; ton; }
# Faellt etwas aus, bringt ein Neustart den Anschluss sicher auf USB. "holen" loescht die Datei und hebt das auf, ein neuer Test auch
lauf=$$; echo $lauf >$D/kopfhoerer.lauf
(sleep $((dauer + 240)); [ "$(cat $D/kopfhoerer.lauf)" != $lauf ] || reboot) >/dev/null 2>&1 &
sag "== Start, $(uname -r), $art"
echo 'module snd_soc_mt6358_accdet +p; module fsa4480 +p' >/proc/dynamic_debug/control
lsmod | grep -E '^(fsa4480|wusb3801|sx9324)' | cut -d' ' -f1; ls -d /sys/bus/i2c/drivers/fsa4480/*-0042 /sys/bus/platform/drivers/mt6358-accdet/*accdet* /sys/bus/i2c/drivers/sx9324/*-0028
# Der Sensor misst an den Antennen: die Werte steigen, wenn eine Hand naeher kommt
P=$(grep -lx sx9324 /sys/bus/iio/devices/*/name 2>/dev/null); P=${P%/name}
[ -z "$P" ] || for i in 1 2 3; do echo "Naeherungssensor: $(cat $P/in_proximity[0-2]_raw | tr '\n' ' ')"; done
j=$(grep -A5 'Headset Jack' $I | sed -n 's/.*\(event[0-9]*\).*/\1/p'); echo "Buchse: ${j:-fehlt}"
T=$D/kopfhoerer-tasten.bin; : >$T; tasten=; if [ -n "$j" ]; then cat /dev/input/$j >$T & tasten=$!; fi
sag "== Vorher"; lage
if [ "$art" = ohne ]; then
	rmmod kopfhoerertest 2>/dev/null; insmod $D/kopfhoerertest.ko || { echo "FEHLT Testmodul"; echo FERTIG; exit 1; }
	sag "== Kopfhoerer gemeldet, Anschluss bleibt auf USB"; echo 10 >$X/buchse; sleep 5; lage; sleep 7; sag "== Kopfhoerer wieder weg"; lage
	sag "== Headset gemeldet"; echo 1 >$X/mikrofon; echo 6 >$X/buchse; sleep 3; lage; sleep 5
	sag "== Anschluss auf Ton"; echo 12 >$X/umschalten; for i in 1 3 4; do sleep $i; register; done; lage; sleep 6; sag "== Von selbst zurueck auf USB"; lage; rmmod kopfhoerertest
else
	alt=; ende=$(($(cut -d. -f1 /proc/uptime) + dauer))
	while [ "$(cut -d. -f1 /proc/uptime)" -lt $ende ]; do neu=$(lage); [ "$neu" = "$alt" ] || { sag "== Aenderung"; echo "$neu"; alt=$neu; }; sleep 2; done
	# Ohne wusb3801 stellt fsa4480 auf USB; danach erkennt der Chip neu, was steckt
	sag "== Zurueck auf USB"; rmmod wusb3801; sleep 1; register; insmod $M/wusb3801.ko; sleep 2; lage
fi
[ -z "$tasten" ] || kill $tasten
echo 'module snd_soc_mt6358_accdet -p; module fsa4480 -p' >/proc/dynamic_debug/control
# Ein Ereignis hat 24 Byte: Zeit (16), Art, Nummer, Wert. Tasten: 164 Hoerer, 115 lauter, 114 leiser. Schalter: 2 Kopfhoerer, 4 Mikrofon
sag "== Tasten und Schalter"; od -An -v -tu2 -w24 $T | awk '$9 == 1 {print "Taste", $10, $11} $9 == 5 {print "Schalter", $10, $11}'; rm -f $T
sag "== Kernel"; dmesg | grep -E 'fsa4480|accdet|wusb3801|sx9324|kopfhoerertest|musb|Kernel panic|WARNING:|BUG:' | tail -n 200
[ -z "$eingehaengt" ] || umount /sys/kernel/debug
[ -z "$i2cdev" ] || rmmod i2c_dev
echo FERTIG
