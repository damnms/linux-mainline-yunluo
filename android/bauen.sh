#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# bauen.sh [ZIEL...]: Android bauen, getrennt vom normalen ROM (OUT_DIR lineage/out-mainline).
# Vorgabe: superimage ramdisk. Braucht mindestens 30 GB Swap. LINEAGE=ORDNER: LineageOS-Baum, Vorgabe lineage neben dem Projektordner.
# Es gibt eine Fassung: userdebug wie das normale ROM, ohne offene Zugaenge. Root ueber adb gibt es nur mit dem Schalter in den Entwickleroptionen.
# BAUORDNER=NAME nimmt einen eigenen Ordner, er braucht rund 100 GB.
awk '/^SwapTotal:/ {exit $2 < 30000000}' /proc/meminfo || { echo "Zu wenig Swap, noetig sind 30 GB"; exit 1; }
hier=$(cd "$(dirname "$0")" && pwd)
export TMPDIR="$hier/../tmp"; mkdir -p "$TMPDIR"   # nie /tmp
export LINEAGE=${LINEAGE:-$(cd "$hier/../.." && pwd)/lineage}
# Stehen in build.prop: Name und Rechner sollen nicht in den Images landen
export BUILD_USERNAME=bau BUILD_HOSTNAME=yunluo-mainline
"$hier/quellen/holen.sh" && "$hier/kopieren.sh" || exit 1
# Muss im Quellbaum liegen: Siso findet seine Einstellungen sonst nicht. Der normale Bau ueberspringt den Ordner (.out-dir).
export OUT_DIR=${BAUORDNER:-out-mainline} ZIELE="${*:-superimage ramdisk}"
exec systemd-run --user --scope -p MemoryHigh=17G -p MemoryMax=19G nice -n 10 bash -c '
	cd "$LINEAGE" && source build/envsetup.sh >/dev/null && breakfast yunluo_mainline userdebug >/dev/null 2>&1
	[ "$TARGET_PRODUCT-$TARGET_BUILD_VARIANT" = "lineage_yunluo_mainline-userdebug" ] || { echo "lunch gescheitert"; exit 1; }
	m $ZIELE -j${JOBS:-16}'
