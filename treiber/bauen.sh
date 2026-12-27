#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# bauen.sh ZIEL: ConnSys-Treiber (WLAN, Bluetooth) als Module gegen bau/ZIEL bauen, Ergebnis in ZIEL/module.
# treiber/connsys ist die Quelle des Advan X1 (GPL, MediaTek) mit den Patches aus treiber/patches, siehe holen.sh.
set -eu
hier=$(cd "$(dirname "$0")" && pwd); aus=$hier/${1:?Ziel, zum Beispiel out}
export TMPDIR="$hier/../tmp"; mkdir -p "$TMPDIR"   # nie /tmp
export KBUILD_BUILD_USER=bau KBUILD_BUILD_HOST=yunluo LOCALVERSION=
rm -rf "$aus"; mkdir -p "$aus/module"
# Ohne pfad stuenden die Ordner dieses PCs in den Modulen
pfad=-ffile-prefix-map=$(cd "$hier/../bau/linux" && pwd -P)/=
[ "$1" = out-qemu ] || set -- "$@" KCFLAGS="$pfad"
[ "$1" != out-qemu ] || set -- "$@" KCFLAGS="$pfad -include $hier/pruefung.h" KBUILD_EXTRA_SYMBOLS="$hier/../bau/pruefung/Module.symvers"
ziel=$1; shift
nice -n 10 make -C "$hier/../bau/linux" O="$hier/../bau/$ziel" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- \
	-j"${JOBS:-28}" M="$hier/connsys" MO="$aus/obj" "$@" modules
# TEE (isee, Xiaomis GPL-Treiber) und das Tor zum RPMB. In QEMU gibt es beides nicht
[ "$ziel" = out-qemu ] || for t in isee isee-rpmb; do
	nice -n 10 make -C "$hier/../bau/linux" O="$hier/../bau/$ziel" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- \
		-j"${JOBS:-28}" M="$hier/$t" MO="$aus/obj-$t" "$@" modules
done
find "$aus"/obj* -name '*.ko' | while read -r f; do
	aarch64-linux-gnu-strip --strip-debug -o "$aus/module/${f##*/}" "$f"
done
ls -l "$aus/module"
