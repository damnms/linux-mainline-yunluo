#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# funkdaten.sh [ORDNER]: WLAN-Kalibrierung und Bluetooth-Adresse dieses Tablets nach /data legen, einmal nach jedem Leeren von
# userdata. Nur fuer das System auf der microSD: Vom internen Speicher liest Android sie bei jedem Start aus nvdata (yunluo-funk.sh).
# Android laeuft, adb root geht. Die Dateien gehoeren zum Geraet und kommen nie in ein Image oder ins Repo.
# ORDNER enthaelt WIFI (2050 Bytes) und BT_Addr (440 Bytes) aus der Partition nvdata, Vorgabe privat/ im Projektordner.
set -euo pipefail
p=${1:-$(cd "$(dirname "$0")/.." && pwd)/privat}; z=/data/vendor/firmware
adb root >/dev/null; sleep 1; adb wait-for-device
adb shell "mkdir -p $z"; adb push "$p/WIFI" "$p/BT_Addr" $z/ >/dev/null
adb shell "chown -R root:system $z; chmod 750 $z; chmod 640 $z/*; ls -l $z | awk 'NR > 1 {print \$5, \$NF}'"
