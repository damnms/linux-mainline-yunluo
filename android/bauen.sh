#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# bauen.sh [ZIEL...]: Android fuer die microSD bauen, getrennt vom normalen ROM (OUT_DIR lineage/out-mainline).
# Vorgabe: superimage ramdisk. Braucht mindestens 30 GB Swap. LINEAGE=ORDNER: LineageOS-Baum, Vorgabe lineage neben dem Projektordner.
# ART=user baut die Alltagsversion, Vorgabe ist die Entwicklungsversion (userdebug). Beide teilen sich den Ordner: Der Wechsel loest
# eine Soong-Analyse aus und ueberschreibt die Images. BAUORDNER=NAME nimmt einen eigenen, er braucht rund 100 GB.
awk '/^SwapTotal:/ {exit $2 < 30000000}' /proc/meminfo || { echo "Zu wenig Swap, noetig sind 30 GB"; exit 1; }
hier=$(cd "$(dirname "$0")" && pwd)
export TMPDIR="$hier/../tmp"; mkdir -p "$TMPDIR"   # nie /tmp
export LINEAGE=${LINEAGE:-$(cd "$hier/../.." && pwd)/lineage}
export ART=${ART:-userdebug}
# Stehen in build.prop: Name und Rechner sollen nicht in den Images landen
export BUILD_USERNAME=bau BUILD_HOSTNAME=yunluo-mainline
"$hier/kopieren.sh" $([ "$ART" != user ] || echo alltag) || exit 1
# Muss im Quellbaum liegen: Siso findet seine Einstellungen sonst nicht. Der normale Bau ueberspringt den Ordner (.out-dir).
export OUT_DIR=${BAUORDNER:-out-mainline} ZIELE="${*:-superimage ramdisk}"
exec systemd-run --user --scope -p MemoryHigh=17G -p MemoryMax=19G nice -n 10 bash -c '
	cd "$LINEAGE" && source build/envsetup.sh >/dev/null && breakfast yunluo_mainline $ART >/dev/null 2>&1
	[ "$TARGET_PRODUCT-$TARGET_BUILD_VARIANT" = "lineage_yunluo_mainline-$ART" ] || { echo "lunch gescheitert"; exit 1; }
	m $ZIELE -j${JOBS:-16}'
