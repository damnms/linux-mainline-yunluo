#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# mini.sh: aus Android ins Mini-Linux, bleib, dunkel, interner Speicher an
cd "$(dirname "$0")/../.."
adb devices | grep -qP '\tdevice$' && { adb shell sync; adb reboot bootloader; }
for i in $(seq 40); do fastboot devices | grep -q fastboot && break; sleep 1; done
fastboot flash boot_b images/boot_b-test.img 2>&1 | tail -1 && fastboot set_active b 2>&1 | tail -1 && fastboot reboot 2>&1 | tail -1
# Das Netzprofil ist nur im Speicher und nach einem Neustart des PCs weg
nmcli -g NAME con show | grep -qx redmi-usb || nmcli con add save no type ethernet ifname enx020000004202 con-name redmi-usb ipv4.method manual \
	ipv4.addresses 172.16.42.2/24 ipv4.never-default yes ipv6.method disabled autoconnect no >/dev/null
netz() { for i in $(seq 30); do sleep 2; nmcli con up redmi-usb >/dev/null 2>&1 && break; done; sleep 2; }
netz
# "laden an" laesst den Lader die Quelle erkennen, dabei faellt USB fuer rund 3 s weg. Die Befehle laufen deshalb ohne Verbindung weiter
timeout 20 python3 werkzeuge/stroemen.py - '(bleib; laden 2; laden an; licht; licht aus | tail -1 >/tmp/mini.txt; karte 2 | tail -1 >>/tmp/mini.txt; intern | tail -1 >>/tmp/mini.txt; echo fertig >>/tmp/mini.txt) >/dev/null 2>&1 &' >/dev/null
sleep 8; netz
timeout 90 python3 werkzeuge/stroemen.py - 'for i in $(seq 80); do grep -q fertig /tmp/mini.txt 2>/dev/null && break; sleep 1; done; cat /tmp/mini.txt; grep -q fertig /tmp/mini.txt'
