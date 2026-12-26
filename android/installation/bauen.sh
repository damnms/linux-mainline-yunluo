#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# bauen.sh PAKET STARTBILD RELEASE ZIEL.zip: Installations-ZIP fuers Recovery von LineageOS 24 mit dem Kernel von MediaTek.
# PAKET: Ordner mit system.img, system_ext.img, product.img, vendor.img. STARTBILD: boot_b.img aus android-start.sh mit "tee-schreiben", sonst kommt niemand an die alten Daten.
# RELEASE: Ordner mit den Abbildern des alten Release (ota_extractor): Dessen Firmware prueft das ZIP am Tablet.
# LINEAGE=Quellbaum mit signapk. SCHLUESSEL=PFAD ohne Endung (.pk8, .x509.pem): derselbe wie beim alten Release, sonst fragt dessen Recovery nach. ALT, STAND: Texte fuer den Bildschirm.
set -euo pipefail
[ $# = 4 ] || { sed -n 3,7p "$0"; exit 1; }
hier=$(cd "$(dirname "$0")" && pwd); p=$(realpath "$1"); b=$(realpath "$2"); r=$(realpath "$3"); z=$(realpath -m "$4"); L=${LINEAGE:?LINEAGE fehlt}; k=${SCHLUESSEL:?SCHLUESSEL fehlt}
export TMPDIR="$hier/../../tmp"; mkdir -p "$TMPDIR"; t=$(mktemp -d); trap 'rm -rf "$t"' EXIT; mkdir -p "$t/z/yunluo" "$t/z/META-INF/com/google/android"
aarch64-linux-gnu-gcc -O2 -Wall -Wextra -Werror -static -s -o "$t/z/yunluo/helfer" "$hier/helfer.c"
cp "$hier/update-binary" "$t/z/META-INF/com/google/android/"; echo "# siehe update-binary" >"$t/z/META-INF/com/google/android/updater-script"
g=; for n in system system_ext product vendor; do ln "$p/$n.img" "$t/z/$n.img" 2>/dev/null || cp "$p/$n.img" "$t/z/$n.img"; g="$g $n=$(stat -L -c %s "$p/$n.img")"; echo "$n $(sha256sum <"$p/$n.img" | cut -d' ' -f1)" >>"$t/z/yunluo/summen"; done
cp "$b" "$t/z/boot.img"; echo "boot $(sha256sum <"$b" | cut -d' ' -f1)" >>"$t/z/yunluo/summen"
for n in lk tee gz scp sspm spmfw mcupm dpm pi_img dtbo; do echo "$n $(stat -c %s "$r/$n.img") $(sha256sum <"$r/$n.img" | cut -d' ' -f1)"; done >"$t/z/yunluo/firmware"
cat >"$t/z/yunluo/stand" <<S
STAND="${STAND:?STAND fehlt}"
ALT="${ALT:?ALT fehlt}"
PANELS="l83_36_02_0a:0x36 l83_44_02_0b:0x44 l83_44_02_0c:0x44"
GROESSEN="${g# }"
BOOT=$(stat -L -c %s "$b")
KOPIEN="vendor_boot vbmeta vbmeta_system vbmeta_vendor"
S
# signapk aus dem Bau von android/bauen.sh, sonst aus dem des normalen ROM
h=$L/out-mainline/host/linux-x86; [ -e "$h/framework/signapk.jar" ] || h=$L/out/host/linux-x86
rm -f "$t/roh.zip" "$z"; (cd "$t/z" && find . -type f | sed 's,^\./,,' | sort | zip -q -X -1 "$t/roh.zip" -@)
java -Xmx4096m -Djava.library.path="$h/lib64" -jar "$h/framework/signapk.jar" -w "$k.x509.pem" "$k.pk8" "$t/roh.zip" "$z"
unzip -tq "$z"; (cd "${z%/*}" && sha256sum "${z##*/}" >"${z##*/}.sha256sum"); ls -la "$z"
