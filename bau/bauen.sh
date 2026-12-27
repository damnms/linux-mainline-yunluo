#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# bauen.sh ZIEL [Zusatzfragment...]: Kernel und Module bauen, Module ins Mini-Linux legen, Kernel neu binden.
# Mit LLVM_BAU="LLVM=1" baut Clang, das braucht qemu-haertung.config
set -eu
hier=$(cd "$(dirname "$0")" && pwd)
export TMPDIR="$hier/../tmp"; mkdir -p "$TMPDIR"   # nie /tmp
export KBUILD_BUILD_USER=bau KBUILD_BUILD_HOST=yunluo LOCALVERSION=
m="nice -n 10 make -C $hier/linux O=$hier/$1 ARCH=arm64 ${LLVM_BAU:-CROSS_COMPILE=aarch64-linux-gnu-} -j${JOBS:-28}"
ko=$hier/$1/module-mini
"$hier/../mini-linux/bauen.sh"
"$hier/konfigurieren.sh" "$@"
$m Image modules mediatek/mt8781-xiaomi-yunluo.dtb
if [ -d "$hier/pruefung" ] && [ "$1" = out-qemu ]; then $m M="$hier/pruefung" modules; fi
rm -rf "$ko"; mkdir "$ko"
# Nur Module dieses Baus; pinctrl-mt6397 gehoert zu keinem Geraet hier.
{ sed "s,^,$hier/$1/," "$hier/$1/modules.order"; [ "$1" != out-qemu ] || ls "$hier"/pruefung/*.o; } |
	sed 's/\.o$/.ko/' | grep -v -e '\.mod\.ko$' -e pinctrl-mt6397 | while read -r f; do
	[ -f "$f" ] && aarch64-linux-gnu-strip --strip-debug -o "$ko/${f##*/}" "$f"
done
"$hier/../treiber/bauen.sh" "$1" ${LLVM_BAU:-} >"$hier/$1/treiber.log" 2>&1 || { tail -n 20 "$hier/$1/treiber.log"; exit 1; }
cp "$hier/../treiber/$1"/module/*.ko "$ko/"
"$hier/../mini-linux/bauen.sh" "$ko"
$m Image Image.gz
ls "$ko"
