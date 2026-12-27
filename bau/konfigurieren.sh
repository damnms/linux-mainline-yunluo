#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# konfigurieren.sh ZIEL [Zusatzfragment...]: Konfiguration erzeugen und gegen die Fragmente pruefen. Das letzte gilt.
set -eu
hier=$(cd "$(dirname "$0")" && pwd); ziel=$hier/$1; shift; mkdir -p "$ziel"
export TMPDIR="$hier/../tmp"; mkdir -p "$TMPDIR"   # nie /tmp
{ cat "$hier/yunluo.config"; echo "CONFIG_INITRAMFS_SOURCE=\"$hier/../mini-linux/initramfs.list\""; for f; do sed "s,@BAU@,$hier," "$hier/$f"; done; } > "$ziel/fragment"
m="make -C $hier/linux O=$ziel ARCH=arm64 ${LLVM_BAU:-CROSS_COMPILE=aarch64-linux-gnu-}"
KCONFIG_ALLCONFIG=$ziel/fragment $m alldefconfig >/dev/null
awk '/^CONFIG_/{split($0,a,"=");w[a[1]]=$0} /^# CONFIG_.* is not set/{w[$2]=$0} END{for(k in w)print w[k]}' "$ziel/fragment" | sort >"$ziel/soll"
schlecht=0
while IFS= read -r z; do
	case $z in
	'#'*)	o=${z#\# }; o=${o%% *}
		if grep -q "^$o=" "$ziel/.config"; then echo "ABWEICHUNG: $o sollte aus sein"; schlecht=1; fi ;;
	*)	if ! grep -qxF "$z" "$ziel/.config"; then echo "ABWEICHUNG: $z fehlt"; schlecht=1; fi ;;
	esac
done <"$ziel/soll"
exit $schlecht
