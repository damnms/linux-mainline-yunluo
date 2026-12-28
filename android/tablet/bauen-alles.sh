#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# bauen-alles.sh: Kernel, Funktreiber, Android und die Startbilder bauen fuer den internen Speicher: images/android-6-alltag, dazu
# -cfi-melden fuer den ersten Start (der Kernel meldet einen falschen Aufruf, statt anzuhalten) und -mediatek mit den Funktreibern von MediaTek.
# Alle mit H.264 in Hardware und den Standby-Stufen A bis D (S). E bleibt aus, sie spart nichts Messbares. Sie passen nur zum System aus demselben Bau.
set -e; cd "$(dirname "$0")/../.."; export LINEAGE=${LINEAGE:-$(cd .. && pwd)/lineage} JOBS=${JOBS:-24}
R=$LINEAGE/out-mainline/target/product/yunluo_mainline/ramdisk.img; W=$LINEAGE/prebuilts/clang/host/linux-x86/clang-r547379
M="schlaf-a schlaf-b schlaf-c schlaf-d"; S="$M funk-offen"
s() { bau/android-start.sh $R "images/$1" intern encoder ${*:2}; }
bau/android.sh; PATH=$W/bin:$PATH treiber/bauen.sh out-android-alltag LLVM=1 >/dev/null; android/bauen.sh
s android-6-alltag-cfi-melden cfi-melden $S; s android-6-alltag-mediatek $M; s android-6-alltag $S; echo FERTIG
