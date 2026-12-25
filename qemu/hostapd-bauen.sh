#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# hostapd-bauen.sh ORDNER: hostapd aus dem Android-Baum statisch fuer arm64 bauen, fuer hotspot-test.py. Nur WPA2, der Baum bleibt unveraendert.
# LINEAGE=ORDNER: LineageOS-Baum, Vorgabe lineage neben dem Projektordner.
set -eu
hier=$(cd "$(dirname "$0")" && pwd); baum=${LINEAGE:-$hier/../../lineage}/external; mkdir -p "$1"; o=$(cd "$1" && pwd); k=aarch64-linux-gnu-
rsync -a --exclude=.git "$baum/wpa_supplicant_8" "$baum/libnl" "$o/"; chmod -R u+w "$o"; cd "$o"
for f in libnl/lib/*.c libnl/lib/fib_lookup/lookup.c libnl/lib/fib_lookup/request.c libnl/lib/genl/ctrl.c libnl/lib/genl/family.c libnl/lib/genl/genl.c libnl/lib/genl/mngt.c; do echo "$f"; done |
	xargs -P 12 -I{} ${k}gcc -O1 -w -D_GNU_SOURCE -DSYSCONFDIR='"/etc"' -D_NL_SYSCONFDIR_LIBNL='"/etc/libnl"' -Ilibnl/include -Ilibnl -c {} -o {}.o
rm -f libnl-3.a; ${k}ar rcs libnl-3.a $(find libnl/lib -name '*.c.o'); cp libnl-3.a libnl-genl-3.a
# Die Android-Bibliotheken fuer Treiberbefehle, ohne Funktion
for n in wpa_driver_nl80211_driver_cmd wpa_driver_set_p2p_noa wpa_driver_get_p2p_noa wpa_driver_set_p2p_ps wpa_driver_set_ap_wps_p2p_ie; do echo "int $n() { return 0; }"; done >ersatz.c
echo 'const char brcm_vendor_ops[256], intel_vendor_ops[256];' >>ersatz.c; ${k}gcc -w -c ersatz.c -o ersatz.o
for x in DRIVER_NL80211 LIBNL32 INTERNAL_LIBTOMMATH IEEE80211N IEEE80211AC IEEE80211W CTRL_IFACE NO_RADIUS NO_VLAN; do echo "CONFIG_$x=y"; done >wpa_supplicant_8/hostapd/.config
cat >>wpa_supplicant_8/hostapd/.config <<E2
CONFIG_TLS=internal
CFLAGS += -O1 -w -Wno-implicit-function-declaration -I$o/libnl/include
LDFLAGS += -static -L$o
LIBS += $o/ersatz.o
E2
PKG_CONFIG=false make -C wpa_supplicant_8/hostapd CC=${k}gcc -j12 hostapd >bau.log 2>&1 || { grep -E 'error|undefined' bau.log | head; exit 1; }
${k}strip -o hostapd wpa_supplicant_8/hostapd/hostapd; ls -l "$o/hostapd"
