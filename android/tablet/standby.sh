#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# standby.sh NAME [STUFEN|-] [-w] [KURZ LANG PAARE]: Standby-Strom messen, Ergebnis logs/standby-NAME.txt. Akku ueber 50 %, Kabel darf stecken.
# STUFEN: Buchstaben aus acde fuer yunluo_sleep.stages, gelten bis zum Neustart; "" schaltet alle aus, - laesst sie, wie sie sind.
# -w: Watchdog laeuft im Schlaf weiter, hoechstens 20 s Schlaf. Fuer den ersten Versuch jeder Stufe: standby.sh c-probe c -w 10 20
# BAU=ordner: Kernelbau mit den Modulen des laufenden Systems, Vorgabe bau/out-android-alltag
set -e; cd "$(dirname "$0")/../.."; name=${1:?NAME fehlt}; stufen=${2--}; shift; [ $# = 0 ] || shift
bau=$PWD/${BAU:-bau/out-android-alltag}; O=/data/local/tmp; S=/sys/module/yunluo_sleep/parameters/stages
clang=${LINEAGE:-$(cd .. && pwd)/lineage}/prebuilts/clang/host/linux-x86/clang-r547379/bin; mkdir -p bau/out-standby logs
# Der Kernel sucht die Quelle ueber den Symlink, die Ausgabe liegt in bau/out-standby
PATH=$clang:$PATH make -s -C bau/linux O="$bau" ARCH=arm64 LLVM=1 M="$PWD/android/tablet/schlaf" MO="$PWD/bau/out-standby" modules >logs/standby-bau.log 2>&1 || { tail logs/standby-bau.log; exit 1; }
k=$(sed -n 's/^CONFIG_MODULE_SIG_KEY="\(.*\)"$/\1/p' "$bau/.config"); [ -z "$k" ] || for f in bau/out-standby/*.ko; do "$bau/scripts/sign-file" sha256 "$k" "$k" "$f"; done
[ -z "$NURBAU" ] || exit 0
adb root >/dev/null; sleep 2; adb wait-for-device
s=$(adb shell cut -d. -f1 /proc/uptime); [ "$s" -ge 90 ] || sleep $((90 - s))   # vorher lehnt die Firmware tiefe Zustaende ab
adb push bau/out-standby/schlafmess.ko android/tablet/auf-tablet/standby.sh $O/ >/dev/null
adb shell "rmmod schlafmess 2>/dev/null; rm -f $O/schlafmess*.txt"
[ "$stufen" = - ] || adb shell "echo '$stufen' >$S" || { echo "Stufen '$stufen' abgelehnt"; adb shell dmesg | grep yunluo-sleep | tail -3; exit 1; }
timeout 10 adb shell "setsid nohup sh $O/standby.sh $* </dev/null >/dev/null 2>&1 &" || true
r="$*"; set -- ${r#-w}; w=$(((${1:-15} + ${2:-60} + 30) * ${3:-1} / 5 + 24))
b=$(date +%s); for i in $(seq $w); do sleep 5; timeout 10 adb shell "grep -qx FERTIG $O/schlafmess.txt" 2>/dev/null && break; done
timeout 20 adb pull $O/schlafmess.txt "logs/standby-$name.txt" >/dev/null || { echo "keine Antwort seit $(($(date +%s) - b)) s: haengt oder neu gestartet"; exit 1; }
grep -qx FERTIG "logs/standby-$name.txt" || { echo "Messung nicht zu Ende"; exit 1; }
grep '^== Stufen' "logs/standby-$name.txt"; python3 android/tablet/schlaf/auswerten.py "logs/standby-$name.txt"
