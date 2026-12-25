#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# bauen-alles.sh [alltag]: Android und die Startbilder bauen fuer den internen Speicher: images/android-6-intern,
# images/android-6-intern-permissiv (SELinux nur meldend, Rueckweg) und images/android-6-intern-ruhig (kein Text auf dem
# Bildschirm beim Starten und Ausschalten). WLAN und Bluetooth laufen mit den offenen Treibern, mit denen von MediaTek nur in images/android-6-intern-mediatek. Der Rueckweg startet ohne Standby-Stufen, die anderen mit A bis D (S). E bleibt aus, sie spart nichts Messbares. Alle mit H.264 in Hardware. Sie passen nur zum System aus demselben Bau
# alltag: die Alltagsversion (Bauart user, gehaerteter Kernel) nach images/android-6-alltag, dazu -cfi-melden fuer den ersten Start und -mediatek, alle mit S.
# Baut vorher ihren Kernel und die Funktreiber. Ueberschreibt das System der Entwicklungsversion, siehe android/bauen.sh
set -e; cd "$(dirname "$0")/../.."; export LINEAGE=${LINEAGE:-$(cd .. && pwd)/lineage}
R=$LINEAGE/out-mainline/target/product/yunluo_mainline/ramdisk.img
M="schlaf-a schlaf-b schlaf-c schlaf-d"; S="$M funk-offen"
s() { bau/android-start.sh $R "images/$1" intern encoder ${*:2}; }
if [ "${1:-}" = alltag ]; then
	W=$LINEAGE/prebuilts/clang/host/linux-x86/clang-r547379
	JOBS=${JOBS:-24} bau/android.sh alltag; JOBS=${JOBS:-24} PATH=$W/bin:$PATH treiber/bauen.sh out-android-alltag LLVM=1 >/dev/null; ART=user android/bauen.sh; export JOBS=${JOBS:-24}
	s android-6-alltag-cfi-melden alltag cfi-melden $S; s android-6-alltag-mediatek alltag $M; s android-6-alltag alltag $S; echo FERTIG; exit
fi
android/bauen.sh; export JOBS=${JOBS:-24}
s android-6-intern-permissiv permissive funk-offen; s android-6-intern-ruhig ruhig $S; s android-6-intern-mediatek $M; s android-6-intern $S; echo FERTIG
