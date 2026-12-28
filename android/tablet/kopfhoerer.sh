#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# kopfhoerer.sh ohne: Test ohne Adapter, 1 min: Treiber, Umschalten von Hand und zurueck, Android schaltet bei gemeldeten Kopfhoerern um. Kabel stecken lassen.
#    Nach einem Neustart des Tablets gehoert das Testmodul zum Kernel in bau/out-android-alltag, dieser Kernel muss laufen
# kopfhoerer.sh start [SEKUNDEN]: mit Adapter, Vorgabe 120 s. Danach das Kabel ziehen und den Adapter stecken.
# kopfhoerer.sh holen: Kabel wieder stecken, holt das Ergebnis nach logs/kopfhoerer-DATUM.txt. "ohne" macht das selbst.
# Ohne "holen" startet das Tablet 4 min nach dem Ende neu, das stellt den Anschluss sicher auf USB. Braucht "Root-Debugging" in den Entwickleroptionen.
# Das Skript spielt nichts ab. Vor eigener Musik nach dem Einstecken die Lautstaerke auf die leiseste Stufe stellen, Android merkt sie sich fuer
# Kopfhoerer getrennt. Erst danach die Kopfhoerer aufsetzen.
set -e; cd "$(dirname "$0")/../.."; O=/data/local/tmp
los() { adb push android/tablet/auf-tablet/kopfhoerer.sh $O/ >/dev/null; adb shell "rm -f $O/kopfhoerer.txt"; timeout 10 adb shell "setsid nohup sh $O/kopfhoerer.sh $* </dev/null >/dev/null 2>&1 &" || true; }
da() { adb root >/dev/null; sleep 2; timeout 60 adb wait-for-device; }
holen() { for i in $(seq 30); do timeout 10 adb shell "grep -qx FERTIG $O/kopfhoerer.txt" && break; sleep 5; done
	adb shell "rm -f $O/kopfhoerer.lauf"; mkdir -p logs; f=logs/kopfhoerer-$(date +%Y%m%d-%H%M%S).txt
	adb pull $O/kopfhoerer.txt "$f" >/dev/null; cat "$f"; grep -qx FERTIG "$f" || { echo "Test nicht zu Ende"; exit 1; }; }
case ${1:-} in
ohne)	m=bau/out-kopfhoerer; clang=${LINEAGE:-$PWD/../lineage}/prebuilts/clang/host/linux-x86/clang-r547379/bin
	PATH=$clang:$PATH make -s -C bau/linux O="$PWD/bau/out-android-alltag" ARCH=arm64 LLVM=1 M="$PWD/android/tablet/kopfhoerer" MO="$PWD/$m" modules >&2; k=$(sed -n 's/^CONFIG_MODULE_SIG_KEY="\(.*\)"$/\1/p' "bau/out-android-alltag/.config"); "bau/out-android-alltag/scripts/sign-file" sha256 "$k" "$k" $m/kopfhoerertest.ko
	da; adb push $m/kopfhoerertest.ko $O/ >/dev/null; los ohne; sleep 60; timeout 60 adb wait-for-device; holen ;;
start)	s=${2:-120}; da; los mit "$s"; sleep 8; adb shell "cat $O/kopfhoerer.txt"
	echo "Laeuft $s s. Jetzt Kabel ziehen, Adapter mit Kopfhoerern stecken. Bis $(date -d "now + $((s + 180)) seconds" +%H:%M:%S) Kabel stecken und: $0 holen" ;;
holen)	da; holen ;;
*)	sed -n 3,9p "$0"; exit 1 ;;
esac
