#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# bauen.sh ZIEL: fsck.f2fs statisch fuer das Tablet, aus external/f2fs-tools im Android-Baum mit den Patches hier.
# Als resize.f2fs aufgerufen vergroessert es, als dump.f2fs liest es Dateien aus.
set -eu
hier=$(cd "$(dirname "$0")" && pwd); export TMPDIR="$hier/../../tmp"; mkdir -p "$TMPDIR"; q=$(mktemp -d); trap 'rm -rf "$q"' EXIT
cp -r "${LINEAGE:-$(cd "$hier/../../.." && pwd)/lineage}"/external/f2fs-tools/. "$q"; cd "$q"
for p in "$hier"/*.patch; do patch -s -p1 <"$p"; done
aarch64-linux-gnu-gcc -O2 -static -s -w -D_GNU_SOURCE -D_FILE_OFFSET_BITS=64 -D_LARGEFILE64_SOURCE \
	-DF2FS_MAJOR_VERSION=1 -DF2FS_MINOR_VERSION=16 '-DF2FS_TOOLS_DATE="2023-04-11"' '-DF2FS_TOOLS_VERSION="1.16.0"' \
	-DWITH_BLKDISCARD -DWITH_RESIZE -DWITH_DUMP -DHAVE_CONFIG_H -I"$hier" -Iinclude -Ifsck -Ilib \
	fsck/dict.c fsck/dir.c fsck/dump.c fsck/main.c fsck/mkquota.c fsck/mount.c fsck/node.c fsck/quotaio.c fsck/quotaio_tree.c \
	fsck/quotaio_v2.c fsck/segment.c fsck/xattr.c fsck/defrag.c fsck/fsck.c fsck/resize.c fsck/compress.c fsck/sload.c fsck/inject.c \
	lib/libf2fs.c lib/libf2fs_io.c lib/libf2fs_zoned.c lib/nls_utf8.c -lpthread -lm -o "$1"
