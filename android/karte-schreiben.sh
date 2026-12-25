#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# karte-schreiben.sh [super|super-ganz|metadata|userdata-leeren]...: Android ueber das USB-Netz auf die microSD schreiben und
# zuruecklesen. Vorgabe: super metadata userdata-leeren. Auf dem Tablet laeuft das Mini-Linux, Karte an ("karte 2").
# Netz am PC: siehe werkzeuge/stroemen.py. Partitionen werden am Namen gefunden, nie an der Nummer.
set -euo pipefail
hier=$(cd "$(dirname "$0")" && pwd); w=$hier/../werkzeuge; neben=$(cd "$hier/../.." && pwd)
bau=${LINEAGE:-$neben/lineage}/out-mainline; bild=$bau/target/product/yunluo_mainline
t=$(mktemp -d "$neben/karte-XXXX"); trap 'rm -rf "$t"' EXIT
# Setzt P. Das Mini-Linux sperrt die ganze Karte, deshalb beide Sperren loesen
teil() { echo "U=\$(grep -lx PARTNAME=$1 /sys/block/mmcblk*/mmcblk*p*/uevent); [ -n \"\$U\" ] || { echo keine Partition $1; exit 1; }; U=\${U%/uevent}; P=/dev/\${U##*/}; D=\${U%/*}; blockdev --setrw /dev/\${D##*/}; blockdev --setrw \$P; [ \$(blockdev --getro \$P) = 0 ] || { echo \$P schreibgeschuetzt; exit 1; }"; }
schreibe() { # NAME ROHDATEI
	gzip -1 -c "$2" >"$t/$1.gz"; soll=$(sha256sum <"$2" | cut -d' ' -f1); n=$(stat -c %s "$2")
	echo "$1: $n Bytes, gepackt $(stat -c %s "$t/$1.gz")"
	"$w/stroemen.py" "$t/$1.gz" "$(teil "$1"); gunzip | dd of=\$P bs=4M conv=fsync || exit 1; echo 3 >/proc/sys/vm/drop_caches; head -c $n \$P | sha256sum" | tee "$t/log"
	grep -q "$soll" "$t/log" && echo "$1: Pruefsumme gleich" || { echo "$1: PRUEFSUMME FALSCH"; exit 1; }
}
stand=$bau/karte-stand.roh
abgleich() {
	"$hier/super-abgleich.py" "$stand" "$t/super.roh" "$t/teil" | tee "$t/log"; soll=$(sed 's/.*sha256 //' "$t/log")
	mv "$stand" "$stand.alt" # bricht das Schreiben ab, folgt beim naechsten Mal alles
	"$w/stroemen.py" "$t/teil.sh" "cat >/run/teil.sh"
	"$w/stroemen.py" "$t/teil.gz" "$(teil super); . /run/teil.sh; gunzip | { schreibe || exit 1; } || exit 1; echo 3 >/proc/sys/vm/drop_caches; lies | sha256sum" | tee "$t/log"
	grep -q "$soll" "$t/log" && echo "super: Pruefsumme gleich" || { echo "super: PRUEFSUMME FALSCH"; exit 1; }
	rm "$stand.alt"
}
for a in ${*:-super metadata userdata-leeren}; do
	case $a in
	super) # beim ersten Mal ganz, danach nur geaenderte Bloecke gegenueber karte-stand.roh
		"$bau/host/linux-x86/bin/simg2img" "$bild/super.img" "$t/super.roh"
		if [ -e "$stand" ]; then abgleich; else schreibe super "$t/super.roh"; fi; mv "$t/super.roh" "$stand" ;;
	super-ganz) rm -f "$stand"; "$0" super ;;
	metadata) truncate -s 64M "$t/m"; /usr/sbin/mke2fs -q -t ext4 -b 4096 -I 512 "$t/m"; schreibe metadata "$t/m" ;;
	# Android formatiert userdata selbst, wenn kein Dateisystem da ist
	userdata-leeren) "$w/stroemen.py" - "$(teil userdata); dd if=/dev/zero of=\$P bs=1M count=64 conv=fsync || exit 1; echo \$P geleert" ;;
	esac
done
