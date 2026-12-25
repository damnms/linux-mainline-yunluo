#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# Baut die Testimages fuer Slot B. Schreibt nur in diesen Ordner.
set -eu
cd "$(dirname "$0")"
B=$(cd .. && pwd)
L=${LINEAGE:-$(cd ../.. && pwd)/lineage}
MB=$L/system/tools/mkbootimg/mkbootimg.py
AVB=$L/external/avb/avbtool.py
export PYTHONDONTWRITEBYTECODE=1 SOURCE_DATE_EPOCH=0
export TMPDIR="$PWD/../tmp"; mkdir -p "$TMPDIR"; t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
mkdir "$t/r"; echo "Das Mini-Linux steckt im Kernel." >"$t/r/LIESMICH"; touch -d @0 "$t/r/LIESMICH" "$t/r"
(cd "$t/r" && find . | sort | cpio -o -H newc --owner 0:0 --reproducible --quiet | gzip -n9) >"$t/leer.cpio.gz"

python3 "$MB" --header_version 4 --os_version 17.0.0 --os_patch_level 2026-12 \
	--kernel "$B/bau/out/arch/arm64/boot/Image.gz" --ramdisk "$t/leer.cpio.gz" -o boot_b-test.img
# vendor_boot bleibt am Tablet das Original. Das Testimage dafuer entsteht nur, wenn dessen Geraetebaum da ist
teile=boot
if [ -s "$B/original/vendor_boot-dtb.img" ]; then teile="boot vendor_boot"
	python3 "$MB" --header_version 4 --pagesize 4096 --base 0x40000000 \
		--kernel_offset 0x0 --ramdisk_offset 0x26f00000 --tags_offset 0x7c80000 --dtb_offset 0x7c80000 \
		--vendor_cmdline 'bootopt=64S3,32N2,64N2' --dtb "$B/original/vendor_boot-dtb.img" \
		--vendor_ramdisk "$t/leer.cpio.gz" --vendor_boot vendor_boot_b-test.img
fi
for p in $teile; do
	python3 "$AVB" add_hash_footer --image ${p}_b-test.img --partition_name $p \
		--partition_size 67108864 --algorithm NONE --salt 00
done
sha256sum ./*_b-test.img >SHA256SUMS
