#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# neustarts.sh [ANZAHL]: Android neu starten, je Start die Zeit, das Bild (Interrupts der Anzeige je Sekunde), Kernelfehler,
# Waermezonen und wie viele davon keinen Wert liefern, SELinux mit Zahl der Verbote (ohne die von adb-Befehlen) und ob das Kernel-Log auf der Karte bis zum Dienst yunluo-slotgut reicht (fehlt: keine microSD)
schlecht=0
for n in $(seq ${1:-20}); do
	a=$(date +%s); adb reboot
	for i in $(seq 60); do adb devices | grep -q '^yunluo-mainline' || break; sleep 1; done
	[ $i -lt 60 ] || { echo "$n: HAENGT beim Herunterfahren"; exit 1; }
	# dmesg braucht root, "adb root" startet adbd neu
	timeout 120 adb wait-for-device root >/dev/null; sleep 1
	z=$(timeout 180 adb wait-for-device shell 'while [ "$(getprop sys.boot_completed)" != 1 ]; do sleep 0.5; done; t=$(cut -d. -f1 /proc/uptime)
		k() { [ -b /dev/block/mmcblk0p4 ] || { echo fehlt; return; }; dd if=/dev/block/mmcblk0p4 bs=1M skip=$(($(dd if=/dev/block/mmcblk0p4 bs=1M skip=56 count=1 | head -1) % 7 * 8)) count=8 | tr "\0" "\n" | awk "!NF{exit} /init: starting service .yunluo-slotgut/{n++} END{print n+0}"; }
		o() { awk "/\.ovl/{for(i=2;i<=9;i++)s+=\$i;print s}" /proc/interrupts; }; input keyevent 224; sleep 2; a=$(o); sleep 1; b=$(o); input keyevent 223
		echo "Zonen $(ls -d /sys/class/thermal/thermal_zone* | wc -l) ohne Wert $(for t in /sys/class/thermal/thermal_zone*/temp; do cat $t >/dev/null 2>&1 || echo x; done | wc -l) EIO $(dmesg | grep -c "error -EIO") Stufen $(cat /sys/module/yunluo_sleep/parameters/stages) Thermal $(getprop init.svc.vendor.thermal-hal); fertig nach $t s, Bild $((b - a))/s, Log $(dmesg | wc -l) Zeilen, Fehler $(dmesg | grep -cE "vblank wait timed out|SPI transfer timed out|BUG:|Oops|Call trace"), $(getenforce) $(logcat -d -b all | grep "avc: *denied" | grep -vc "scontext=u:r:shell:"), Karte $(k 2>/dev/null)"')
	[ -n "$z" ] || { echo "$n: HAENGT beim Start"; exit 1; }
	echo "$n: $z, gesamt $(($(date +%s) - a)) s"
	[[ $z =~ Enforcing\ 0, ]] || adb shell 'logcat -d -b all | grep "avc: *denied" | grep -v "scontext=u:r:shell:" | sed "s/.*avc: *//" | sort -u | head -20'
	[[ $z =~ ohne\ Wert\ 0\ EIO\ 0\ .*Bild\ [3-9][0-9]/s,\ Log\ [0-9]{3,}\ Zeilen,\ Fehler\ 0,\ Enforcing\ 0,\ Karte\ (1|fehlt)$ ]] || schlecht=$((schlecht + 1))
done
echo "$n Neustarts, $schlecht auffaellig"
