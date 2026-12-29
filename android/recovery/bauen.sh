#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# bauen.sh VENDOR_BOOT VENDOR STARTBILD...: das Recovery von LineageOS 24 fuer den Mainline-Kernel umpacken und in jedes STARTBILD schreiben.
# VENDOR_BOOT: vendor_boot.img des normalen Release (ota_extractor), darin steckt das Recovery mit dem Schluessel, der ZIPs prueft.
# VENDOR: vendor.img aus demselben Bau wie das Startbild. Daraus kommen die Treiber, sie passen nur zu diesem Kernel, und die Firmware des Touch.
# STARTBILD: boot_b*.img aus bau/android-start.sh, es wird geaendert. Ein altes Recovery darin wird ersetzt.
# LINEAGE=ORDNER: LineageOS-Baum, Vorgabe lineage neben dem Projektordner. ARCHIV=DATEI: das Archiv dort auch ablegen. OHNE_TREIBER=ja: fuer den Test in QEMU.
# Das Recovery steht hinter der Ramdisk an der Stelle der Signatur, und der Kopf des Startbilds nennt es so: Magisk kopiert sie beim Umbau mit.
set -euo pipefail
[ $# -ge 3 ] || { sed -n 3,9p "$0"; exit 1; }
hier=$(cd "$(dirname "$0")" && pwd); W=$(cd "$hier/../.." && pwd); L=${LINEAGE:-$(cd "$W/.." && pwd)/lineage}; vb=$(realpath "$1"); v=$(realpath "$2"); shift 2
export TMPDIR="$W/tmp" PYTHONDONTWRITEBYTECODE=1; mkdir -p "$TMPDIR"; t=$(mktemp -d); trap 'rm -rf "$t"' EXIT; r=$t/r; mkdir "$r"
python3 "$L/system/tools/mkbootimg/unpack_bootimg.py" --boot_img "$vb" --out "$t/vb" >/dev/null
lz4 -dcq "$t/vb/vendor_ramdisk00" | (cd "$r" && cpio -idm --quiet --no-absolute-filenames)
[ -x "$r/system/bin/recovery" ] || { echo "kein Recovery in $vb"; exit 1; }
# Weg: Kernelmodule und erste Stufe des normalen Systems. create_pl_dev legt die Preloader-Partition an den Anfang von sda, das ist hier LUN 2
rm -r "$r/lib" "$r/first_stage_ramdisk" "$r"/system/etc/init/{create_pl_dev,init.recovery.usb}.rc "$r/system/bin/create_pl_dev"
# Der Dienst fuer den Akku startet hier wie im normalen Recovery nicht (kein Eintrag im Manifest) und wuerde es alle 5 s neu versuchen
rm "$r"/system/etc/init/android.hardware.health-service.mediatek-recovery.rc
mkdir -p "$r/yunluo/module" "$r/vendor/firmware"
cp "$hier/module.sh" "$r/yunluo/"; cp "$hier/init.recovery.yunluo.rc" "$r/system/etc/init/"; cp "$hier/recovery.fstab" "$r/system/etc/"
if [ -n "${OHNE_TREIBER:-}" ]; then rmdir "$r/yunluo/module"; else
	hole() { /usr/sbin/debugfs -R "dump $1 $2" "$v" 2>/dev/null; [ -s "$2" ] || { echo "fehlt in $v: $1"; exit 1; }; }
	for m in $(python3 "$W/werkzeuge/modul-reihenfolge.py" liste android/recovery/module.sh); do hole "/lib/modules/$m.ko" "$r/yunluo/module/$m.ko"; done
	for n in 1 2; do hole "/firmware/novatek_nt36523_L83_fw0$n.bin" "$r/vendor/firmware/novatek_nt36523_L83_fw0$n.bin"; done
fi
# Das Paket fuer Updates verlangt dieses Geraet (android/ota/bauen.sh)
sed -i -E 's/^(ro\.product\.[a-z_]+\.device|ro\.lineage\.device)=yunluo$/\1=yunluo_mainline/' "$r/prop.default"
[ "$(grep -c '^ro.product.*device=yunluo_mainline$' "$r/prop.default")" -ge 5 ] && ! grep -q '^ro.product.*device=yunluo$' "$r/prop.default" || { echo "prop.default: Geraet nicht geaendert"; exit 1; }
cat >>"$r/prop.default" <<'P'
ro.recovery.ui.brightness_file=/sys/class/backlight/ktz8866-backlight/brightness
ro.recovery.ui.max_brightness_file=/sys/class/backlight/ktz8866-backlight/max_brightness
P
# Akku und Helligkeit liegen in sysfs woanders als beim normalen Kernel. Die Typen kennen dessen Regeln schon
cat >>"$r/vendor_file_contexts" <<'P'
/sys/devices/platform/battery-supervisor/power_supply(/.*)?	u:object_r:sysfs_batteryinfo:s0
/sys/devices/platform/soc/11017000\.i2c/i2c-5/5-006a/power_supply(/.*)?	u:object_r:sysfs_batteryinfo:s0
/sys/devices/platform/soc/1101a000\.i2c/i2c-6/6-0011/backlight(/.*)?	u:object_r:sysfs_leds:s0
P
# init liest keine Dateien, die andere aendern duerfen
chmod -R go-w "$r/yunluo" "$r/vendor/firmware" "$r/system/etc"; find "$r" -exec touch -h -d @0 {} +
(cd "$r" && find . | LC_ALL=C sort | cpio -o -H newc --owner 0:0 --quiet --reproducible) | nice xz -T4 -6 --check=crc32 >"$t/archiv"
g=$(stat -c %s "$t/archiv"); [ $g -le 32440320 ] || { echo "Recovery zu gross: $g"; exit 1; }
printf 'yunluo-recovery 1 %s %s\n' $g "$(sha256sum <"$t/archiv" | cut -d' ' -f1)" >"$t/kopf"; truncate -s 4096 "$t/kopf"
cat "$t/kopf" "$t/archiv" >"$t/teil"; [ -z "${ARCHIV:-}" ] || cp "$t/teil" "$ARCHIV"
for b; do
	avb() { python3 "$L/external/avb/avbtool.py" "$@"; }
	cp "$b" "$t/b"; avb erase_footer --image "$t/b"
	# Laenge, die der Kopf des Startbilds nennt: Kernel und Ramdisk, je auf 4096 Bytes aufgerundet
	n=$(python3 -I -c 'import struct,sys
b=open(sys.argv[1],"rb").read(48); assert b[:8]==b"ANDROID!" and b[40:44]==b"\4\0\0\0"; k,r=struct.unpack("<II",b[8:16]); print(4096+sum(-(-x//4096)*4096 for x in (k,r)))' "$t/b")
	l=$(stat -c %s "$t/teil"); l=$(((l + 4095) / 4096 * 4096))
	# Platz fuer die groessere Ramdisk von Magisk, das Ende gehoert avbtool
	[ $((n + l)) -le $((62 << 20)) ] || { echo "Startbild mit Recovery zu gross: $((n + l))"; exit 1; }
	truncate -s $n "$t/b"; cat "$t/teil" >>"$t/b"; truncate -s $((n + l)) "$t/b"
	python3 -I -c 'import struct,sys
with open(sys.argv[1],"r+b") as f: f.seek(1580); f.write(struct.pack("<I",int(sys.argv[2])))' "$t/b" $l
	avb add_hash_footer --image "$t/b" --partition_name boot --partition_size 67108864 --algorithm NONE --salt 00
	cp "$t/b" "$b"; echo "$b: Startbild $n, Recovery $g Bytes"
done
