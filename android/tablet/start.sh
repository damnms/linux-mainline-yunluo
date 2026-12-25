#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# start.sh BOOTIMAGE (Pfad ab Projektordner): aus Mini-Linux oder Android ins Bootloader-Menue, Image schreiben, starten, warten
cd "$(dirname "$0")/../.."
if adb devices | grep -qP '\tdevice$'; then adb reboot bootloader; else timeout 20 python3 werkzeuge/stroemen.py - 'karte aus; sync; (sleep 2; neustart bootloader) &' | tail -1; fi
for i in $(seq 40); do fastboot devices | grep -q fastboot && break; sleep 1; done
fastboot flash boot_b "$1" 2>&1 | tail -1 && fastboot set_active b 2>&1 | tail -1 && fastboot reboot 2>&1 | tail -1
for i in $(seq 60); do adb devices | grep -qP '\tdevice$' && break; sleep 1; done
adb shell 'for i in $(seq 40); do [ "$(getprop sys.boot_completed)" = 1 ] && break; sleep 1; done; echo gestartet=$(getprop sys.boot_completed); uptime; input keyevent 223; df -h /data | tail -1; getprop ro.boot.slot_suffix'
