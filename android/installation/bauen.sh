#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# bauen.sh PAKET STARTBILD RELEASE ZIEL.zip: Installations-ZIP fuer adb sideload im Recovery von LineageOS 24 oder in dem dieses Systems (android/recovery). Geht von jedem System aus:
# Es bringt die Firmware mit und schreibt den Slot, der nicht laeuft. Daten aelterer Bauten dieses ROM bleiben, andere muessen vorher geloescht sein.
# Ist nach dem Loeschen in super zu wenig Platz fuer zwei Systeme, nimmt es das alte heraus.
# PAKET: Ordner mit system.img, system_ext.img, product.img, vendor.img. STARTBILD: boot_b.img aus android-start.sh mit "tee-schreiben", sonst kommt niemand an die alten Daten.
# RELEASE: Ordner mit den Abbildern des normalen Release (ota_extractor). Daraus kommen Firmware, vendor_boot und vbmeta.
# LINEAGE=Quellbaum nach android/bauen.sh, wie fuer ota/bauen.sh. SCHLUESSEL=PFAD ohne Endung (.pk8, .x509.pem): derselbe wie beim Recovery, sonst lehnt es das System ab.
# STAND: Text fuer den Bildschirm. Bei einer Neuinstallation bekommt danach auch der andere Slot diese Firmware, ota/bauen.sh packt keine ein.
set -euo pipefail
[ $# = 4 ] || { sed -n 3,9p "$0"; exit 1; }
hier=$(cd "$(dirname "$0")" && pwd); p=$(realpath "$1"); b=$(realpath "$2"); r=$(realpath "$3"); z=$(realpath -m "$4"); L=${LINEAGE:?LINEAGE fehlt}; k=${SCHLUESSEL:?SCHLUESSEL fehlt}
export TMPDIR="$hier/../../tmp"; mkdir -p "$TMPDIR"; t=$(mktemp -d); trap 'rm -rf "$t"' EXIT; mkdir -p "$t/z/yunluo" "$t/z/META-INF/com/google/android" "$t/f"
# Alles, was der Bootloader aus dem gewaehlten Slot nimmt
firmware="preloader_raw lk tee gz scp sspm spmfw mcupm dpm pi_img dtbo logo vendor_boot vbmeta vbmeta_system vbmeta_vendor"
for n in $firmware; do ln -s "$r/$n.img" "$t/f/$n.img"; [ -s "$t/f/$n.img" ] || { echo "fehlt: $r/$n.img"; exit 1; }; done
DAZU=$t/f "$hier/../ota/bauen.sh" "$p" "$b" "$t/ota.zip"; unzip -q "$t/ota.zip" payload.bin payload_properties.txt -d "$t/z"; rm "$t/ota.zip"
aarch64-linux-gnu-gcc -O2 -Wall -Wextra -Werror -static -s -o "$t/z/yunluo/helfer" "$hier/helfer.c"
cp "$hier/update-binary" "$t/z/META-INF/com/google/android/"; echo "# siehe update-binary" >"$t/z/META-INF/com/google/android/updater-script"
# Platz in super: jede Partition beginnt auf einem vollen MiB
platz=0; for n in system system_ext product vendor; do platz=$((platz + ($(stat -Lc %s "$p/$n.img") / 1048576 + 2) * 1048576)); done
cat >"$t/z/yunluo/stand" <<S
STAND="${STAND:?STAND fehlt}"
FIRMWARE="$firmware"
PRELOADER="$(stat -Lc %s "$r/preloader_raw.img"):$(sha256sum <"$r/preloader_raw.img" | cut -d' ' -f1)"
PANELS="l83_36_02_0a:0x36 l83_44_02_0b:0x44 l83_44_02_0c:0x44"
PLATZ=$platz
EIGEN="Xiaomi/lineage_yunluo/yunluo:17/[^:]*:[a-z]*/release-keys"
S
h=$L/out-mainline/host/linux-x86
rm -f "$t/roh.zip" "$z"; (cd "$t/z" && find . -type f | sed 's,^\./,,' | sort | zip -q -X -0 "$t/roh.zip" -@); rm "$t/z/payload.bin"
java -Xmx4096m -Djava.library.path="$h/lib64" -jar "$h/framework/signapk.jar" -w "$k.x509.pem" "$k.pk8" "$t/roh.zip" "$z"
unzip -tq "$z"; (cd "${z%/*}" && sha256sum "${z##*/}" >"${z##*/}.sha256sum"); ls -la "$z"
