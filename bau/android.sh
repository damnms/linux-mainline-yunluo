#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# android.sh [alltag]: Kernel fuer Android bauen, Ergebnis in out-android oder out-android-alltag. Der Binder-Treiber ist in Rust
# geschrieben, deshalb Clang und bindgen aus dem LineageOS-Baum und rustc mit rust-src aus rustup.
# Clang 20: bindgen 0.72.0 versteht die Ausgabe von Clang 22 nicht vollstaendig.
# LINEAGE=ORDNER: LineageOS-Baum, Vorgabe lineage neben dem Projektordner.
set -eu
hier=$(cd "$(dirname "$0")" && pwd)
export TMPDIR="$hier/../tmp"; mkdir -p "$TMPDIR"   # nie /tmp
werk=${LINEAGE:-$(cd "$hier/../.." && pwd)/lineage}/prebuilts
clang=$werk/clang/host/linux-x86/clang-r547379
export PATH="$clang/bin:$PATH" LIBCLANG_PATH="$clang/lib" KBUILD_BUILD_USER=bau KBUILD_BUILD_HOST=yunluo LOCALVERSION=
export LLVM_BAU="LLVM=1 RUSTC=$HOME/.cargo/bin/rustc BINDGEN=$werk/clang-tools/linux-x86/bin/bindgen KRUSTFLAGS=--remap-path-prefix=$HOME/.rustup=/rustup"
aus=out-android${1:+-$1}
[ "${1:-}" != alltag ] || "$hier/modulschluessel.sh"
"$hier/konfigurieren.sh" "$aus" android.config ${1:+"android-$1.config"}
nice -n 15 make -C "$hier/linux" O="$hier/$aus" ARCH=arm64 $LLVM_BAU -j"${JOBS:-28}" \
	Image Image.gz modules mediatek/mt8781-xiaomi-yunluo.dtb
