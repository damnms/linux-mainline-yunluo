#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# bauen.sh [MODULORDNER]: Programme und initramfs-Liste bauen (ohne root).
set -eu
cd "$(dirname "$0")"
export TMPDIR="$PWD/../tmp"; mkdir -p "$TMPDIR"   # nie /tmp
kopf=../bau/out/kopf/include
[ -d "$kopf" ] || make -s -C ../bau/linux O="$PWD/../bau/out" ARCH=arm64 headers_install INSTALL_HDR_PATH="$PWD/../bau/out/kopf"
cc() { aarch64-linux-gnu-gcc -O2 -static -Wall -Wextra "$@"; }
cc -o neustart quelle/neustart.c
cc -o finger quelle/finger.c
cc -I"$kopf" -o gpu-test quelle/gpu-test.c
cc -I"$kopf" -o bild-test quelle/bild-test.c
cc -o connsys quelle/connsys.c
aarch64-linux-gnu-strip neustart finger gpu-test bild-test connsys
# Das Land steht vor der ersten Suche fest: im NVRAM steht CN, Android setzt das der Einstellungen. LAND=XX: Laendercode, Vorgabe CH.
{ cat ../wlan/firmware/wifi.cfg; printf '\nCountry %s\n' "${LAND:-CH}"; } >wifi.cfg
q=$PWD
{
cat <<L
dir /dev 755 0 0
dir /proc 755 0 0
dir /sys 755 0 0
dir /bin 755 0 0
dir /etc 755 0 0
dir /lib 755 0 0
dir /lib/modules 755 0 0
dir /lib/firmware 755 0 0
dir /root 700 0 0
dir /run 755 0 0
dir /tmp 1777 0 0
nod /dev/console 600 0 0 c 5 1
nod /dev/null 666 0 0 c 1 3
file /init $q/quelle/init 755 0 0
file /bin/busybox $q/busybox 755 0 0
slink /bin/sh busybox 777 0 0
L
for p in neustart finger gpu-test bild-test connsys; do echo "file /bin/$p $q/$p 755 0 0"; done
for p in status bleib intern grafik takt touch-start speicher karte akku laden licht bild strom schlaf aus absturz empfange wlan dhcp-wlan bluetooth; do echo "file /bin/$p $q/quelle/$p 755 0 0"; done
# Dieselbe Vorstufe wie vor Android: LUN 2 einbinden, fremde Partitionen sperren
echo "dir /rettung 755 0 0"; echo "slink /rettung/busybox /bin/busybox 777 0 0"; echo "file /rettung/intern $(readlink -f ../android/vorstufe/intern) 755 0 0"
if [ -n "${1:-}" ]; then
	for m in "$1"/*.ko; do echo "file /lib/modules/${m##*/} $m 644 0 0"; done
	for f in ../touch/firmware/*.bin; do echo "file /lib/firmware/${f##*/} $(readlink -f "$f") 644 0 0"; done
	# BT_FW.cfg und die unveraenderte wifi.cfg bleiben draussen
	for f in ../wlan/firmware/*.bin ../wlan/firmware/WMT_SOC.cfg ../wlan/firmware/txpowerctrl.cfg wifi.cfg; do
		echo "file /lib/firmware/${f##*/} $(readlink -f "$f") 644 0 0"
	done
fi
} >initramfs.list
