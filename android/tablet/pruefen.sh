#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# pruefen.sh einbau | gesamt | sensoren | kamera | video | aufnahme back|front [SEK] | schlaf [SEK] | anzeige [ANZAHL] | spiel MEDIA-ID [SEK] | bildrate [REGLER...] | alltag | hotspot | ohne-root: Tests auf dem laufenden Android, Skripte in auf-tablet/.
# kamera und video legen Dateien in DCIM/Camera ab. aufnahme misst Bildrate und Luecken am PC und loescht ihr Video. Am Ende ist der Bildschirm dunkel.
# Einmal am Bildschirm adb erlauben. Alle ausser ohne-root brauchen "Root-Debugging" in den Entwickleroptionen, bei ohne-root muss es aus sein.
set -e; h=$(cd "$(dirname "$0")" && pwd)/auf-tablet; export TMPDIR="$h/../../../tmp"; mkdir -p "$TMPDIR"; a=$1; shift; [ -e "$h/$a.sh" ] || { sed -n 3,5p "$0"; exit 1; }
if [ $a = ohne-root ]; then
	case $(adb get-state 2>&1) in *unauthorized*) echo "adb am Bildschirm des Tablets erlauben"; exit 1 ;; device) ;; *) echo "kein adb: Entwickleroptionen, USB-Debugging"; exit 1 ;; esac
	# Ohne "Root-Debugging", so wie ab Werk, bleibt es die normale Shell. adbd startet nach der Absage neu
	timeout 5 adb root >/dev/null 2>&1 || true; sleep 6; timeout 20 adb wait-for-device; u=$(timeout 10 adb shell id -u | tr -d '\r')
	[ "$u" = 2000 ] && echo "gut    adb root gibt kein root" || echo "FEHLER adb root: Benutzer ${u:-unbekannt}"
	lsusb -d 1d6b:0104 >/dev/null && echo "FEHLER USB-Konsole der Vorstufe ist da" || echo "gut    keine USB-Konsole"
	adb shell sh <"$h/$a.sh"; exit
fi
adb root >/dev/null; sleep 2; adb wait-for-device; adb push "$h/$a.sh" /data/local/tmp/ >/dev/null
if [ $a = aufnahme ]; then
	neu() { adb shell 'ls -t /data/media/0/DCIM/Camera/*.mp4 2>/dev/null | head -1' | tr -d '\r'; }; w=$(neu)
	adb shell sh /data/local/tmp/$a.sh "$@"; v=$(neu); [ -n "$v" ] && [ "$v" != "$w" ] || { echo "FEHLER: kein neues Video, die Kamera liefert nichts"; exit 1; }
	t=$(mktemp --suffix=.mp4); trap 'rm -f $t' EXIT
	adb pull "$v" $t >/dev/null; adb shell rm "$v"
	ffprobe -v error -show_entries stream=codec_name,width,height,duration -of csv=p=0 $t
	ffprobe -v error -select_streams v -show_entries packet=pts_time -of csv=p=0 $t | tr -d , | sort -n | awk 'NR==1{a=$1} NR>1{d=$1-l;if(d>m)m=d} {l=$1} END{printf "%d Bilder, %.2f Bilder/s, groesste Luecke %.0f ms\n",NR,(NR-1)/(l-a),m*1000}'
	ffmpeg -v error -i $t -f null - 2>&1 | grep -v "non monotonically" || echo "Decodieren fehlerfrei"; exit
fi
if [ $a = alltag ]; then
	# Aperture ist gross genug fuer dexopt. Danach USB auf Dateiuebertragung: eine Datei mit 20 MB muss heil ankommen und adb wiederkommen
	p=$(mktemp -d); trap 'rm -rf "$p"' EXIT; adb pull "$(adb shell pm path org.lineageos.aperture | head -1 | cut -d: -f2 | tr -d '\r')" $p/a.apk >/dev/null
	adb push $p/a.apk /data/local/tmp/probe.apk >/dev/null; adb shell sh /data/local/tmp/$a.sh /data/local/tmp/probe.apk
	head -c 20000000 /dev/urandom >$p/mtp-probe.bin; adb shell 'input keyevent 224; wm dismiss-keyguard'
	timeout 10 adb shell svc usb setFunctions mtp || true; sleep 6; timeout 20 adb wait-for-device
	u=$(timeout 20 gio mount -li | grep -o 'mtp://[^ ]*' | head -1) || true; timeout 30 gio mount "$u" || true; o=$(timeout 20 gio list "$u" | head -1) || true; [ -n "$o" ] || echo "USB: kein Speicher, Tablet gesperrt?"
	timeout 60 gio copy $p/mtp-probe.bin "$u$o/Download/mtp-probe.bin" || true; timeout 20 gio mount -u "$u" >/dev/null || true
	# Beim Aushaengen setzt der PC den Anschluss zurueck, adb ist kurz weg
	sleep 3; timeout 20 adb wait-for-device
	s=$(adb shell 'sha256sum </sdcard/Download/mtp-probe.bin; rm -f /sdcard/Download/mtp-probe.bin; input keyevent 223' | cut -c1-64)
	[ "$s" = "$(sha256sum <$p/mtp-probe.bin | cut -c1-64)" ] && echo "USB: Datei ueber MTP heil angekommen" || echo "USB: MTP FEHLER"
	timeout 10 adb shell svc usb setFunctions || true; sleep 5; timeout 20 adb wait-for-device; adb shell 'echo "SELinux $(getenforce)"'; exit
fi
if [ $a != schlaf ]; then adb shell sh /data/local/tmp/$a.sh "$@"; exit; fi
s=${1:-45}; t=$(mktemp); trap 'rm -f $t' EXIT
timeout 10 adb shell 'for l in $(cat /sys/power/wake_lock); do echo $l >/sys/power/wake_unlock; done; setsid nohup sh /data/local/tmp/schlaf.sh '$s' </dev/null >/dev/null 2>&1 &' || true
sleep $((s + 5)); for i in $(seq 60); do [ "$(timeout 3 adb get-state 2>/dev/null)" = device ] && break; sleep 0.5; done
b=$(timeout 10 adb shell cat /data/local/tmp/schlaf.txt); echo "$b"; timeout 10 adb shell cat /data/local/tmp/schlaf-dmesg.txt >$t
# Mit CPU-Schlafzustaenden steht im Schlaf auch die Uhr des Kernel-Logs, diese Zeit kommt dazu
awk -F'[][]' -v u="$(echo "$b" | sed -n 's/^Uhr angehalten \([0-9]*\) ms.*/\1/p')" -v d="$(echo "$b" | sed -n 's/^Uhr angehalten.* in \([0-9]*\) s$/\1/p')" '/PM: suspend entry/{t=$2} /PM: suspend exit/{s+=$2-t; n++} END{printf "Schlaf %.1f von %d s in %d Mal\n",s+u/1000,d,n}' $t
