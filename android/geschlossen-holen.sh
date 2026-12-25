#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# geschlossen-holen.sh [ZIEL]: geschlossene Dateien fuer TEE und Widevine aus dem Android-System des eigenen Tablets holen.
# QUELLE=ORDNER: vendor-Partition des eigenen Tablets, entpackt; Vorgabe ist der vendor-Baum im LineageOS-Baum neben dem Projektordner.
# Die Dateien duerfen nicht weitergegeben werden. ZIEL liegt ausserhalb jedes Repositorys, Vorgabe ist der Ordner, den kopieren.sh erwartet.
set -euo pipefail
neben=$(cd "$(dirname "$0")/../.." && pwd)
quelle=${QUELLE:-${LINEAGE:-$neben/lineage}/vendor/xiaomi/yunluo/proprietary/vendor}
ziel=${1:-$neben/yunluo-tee/geschlossen}
mkdir -p "$ziel"
if git -C "$ziel" rev-parse --show-toplevel >/dev/null 2>&1; then echo "Ziel liegt in einem Repository: $ziel" >&2; exit 1; fi
hole() { # hole TEIL DATEI...
	local teil=$1 f; shift
	for f; do
		install -D -m "$(case $f in bin/*) echo 755;; *) echo 644;; esac)" "$quelle/$f" "$ziel/$teil/$f"
	done
	(cd "$ziel/$teil" && find . -type f ! -name SHA256 -print0 | sort -z | xargs -0 sha256sum >SHA256)
	echo "$teil: $(find "$ziel/$teil" -type f ! -name SHA256 | wc -l) Dateien, $(du -sh "$ziel/$teil" | cut -f1)"
}
# Nicht dabei: kmsetkey, drmkeyinstall, libwvkeybox (schreiben Schluessel) und liboemcrypto (L1)
mapfile -t ta < <(cd "$quelle" && find thh -type f | sort)
hole tee bin/teei_daemon bin/hw/android.hardware.security.keymint@1.0-service.beanpod \
	lib64/libteei_daemon_vfs.so lib64/libTEECommon.so lib64/libimsg_log.so lib64/hw/gatekeeper.beanpod.so "${ta[@]}"
hole widevine bin/hw/android.hardware.drm@1.4-service.widevine lib64/libwvhidl.so lib64/mediadrm/libwvdrmengine.so
