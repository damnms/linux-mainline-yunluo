#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# intern-schreiben.sh [sichern|misc|super|metadata|daten|leeren]...: Android auf den internen Speicher legen. Auf dem Tablet laeuft das Mini-Linux,
# interner Speicher an ("intern"), fuer "daten" auch die Karte ("karte 2"). Vorgabe: sichern super metadata daten.
# Slot A bleibt in super liegen: seine Tabelle und seine Partitionen aendern sich nicht (werkzeuge/super-slot-b.py).
# "daten" kopiert userdata der microSD auf den internen Speicher, damit sind die Daten des bisherigen Systems auf Slot A weg.
# "misc" sichert misc jedes Mal neu und prueft, dass der Zaehler der Fehlstarts dort nichts ueberdeckt. Vor der ersten Vorstufe, die dort zaehlt.
# "leeren" loescht alle Daten von Android samt ihrem Schluessel in metadata: Es legt /data beim naechsten Start neu und verschluesselt an (metadata_encryption in fstab.yunluo). Am Tablet macht das "Alle Daten loeschen" in den Einstellungen (android/vorstufe/werksreset).
# Noetig beim Wechsel von einem System ohne diese Verschluesselung, sonst schreibt Android das ganze /data beim ersten Start um. Ebenso bei jedem Wechsel
# zwischen Startbildern mit und ohne "tee".
# LINEAGE=ORDNER: LineageOS-Baum, ABLAGE=ORDNER: Sicherungen, Vorgabe lineage und yunluo-intern-sicherung neben dem Projektordner.
set -euo pipefail
hier=$(cd "$(dirname "$0")" && pwd); w=$hier/../werkzeuge; neben=$(cd "$hier/../.." && pwd); ablage=${ABLAGE:-$neben/yunluo-intern-sicherung}
bau=${LINEAGE:-$neben/lineage}/out-mainline; bild=${BILD:-$bau/target/product/yunluo_mainline}
t=$(mktemp -d "$neben/intern-XXXX"); trap 'rm -rf "$t"' EXIT
# Setzt P: Partition NAME am Laufwerk ART (sd: LUN 2 des UFS, mmcblk: microSD)
teil() { echo "U=\$(grep -lx PARTNAME=$2 /sys/block/$1*/$1*/uevent); [ -n \"\$U\" ] || { echo keine Partition $2; exit 1; }; U=\${U%/uevent}; P=/dev/\${U##*/}; "; }
offen() { echo "[ \$(blockdev --getro \$P) = 0 ] || { echo \$P schreibgeschuetzt; exit 1; }; "; }
hole() { # NAME ZIEL [BYTES]: Partition lesen, Pruefsumme am Tablet und hier
	"$w/stroemen.py" - "$(teil sd "$1") head -c ${3:-999999999999} \$P >/tmp/h; sha256sum </tmp/h; gzip -1 </tmp/h | base64" >"$t/h"
	python3 - "$t/h" "$2" <<'P'
import base64, gzip, hashlib, re, sys
z = open(sys.argv[1]).read().split('\n'); s = z[0].split()[0]
d = gzip.decompress(base64.b64decode(''.join(x for x in z[1:] if re.fullmatch(r'[A-Za-z0-9+/=]+', x))))
if hashlib.sha256(d).hexdigest() != s: sys.exit(f'{sys.argv[2]}: PRUEFSUMME FALSCH')
open(sys.argv[2], 'wb').write(d); print(f'{sys.argv[2]}: {len(d)} Bytes, Pruefsumme gleich')
P
}
schreibe() { # NAME DATEI SEKTOR (je 512 Bytes) PARTITION: nur geaenderte Stuecke zu 4 MiB uebertragen, danach alles pruefen
	n=$(stat -c %s "$2"); [ $((n % 4096)) = 0 ] && [ $(($3 % 2048)) = 0 ] || { echo "$1: nicht ausgerichtet"; exit 1; }
	m=$(((n + 1048575) / 1048576)); soll=$(sha256sum <"$2" | cut -d' ' -f1)
	"$w/stroemen.py" - "$(teil sd "$4")i=0; while [ \$i -lt $m ]; do echo H \$i \$(dd if=\$P bs=1M skip=\$(($3 / 2048 + i)) count=4 2>/dev/null | md5sum); i=\$((i + 4)); done" >"$t/da"
	python3 - "$t/da" "$2" "$t/$1.gz" $m >"$t/liste" <<'P'
import gzip, hashlib, re, sys
da = {int(a): b for a, b in re.findall(r'H (\d+) ([0-9a-f]{32})', open(sys.argv[1]).read())}; m = int(sys.argv[4]); M = 1 << 20
with open(sys.argv[2], 'rb') as q, gzip.open(sys.argv[3], 'wb', 1) as z:
    for i in range(0, m, 4):
        n = min(4, m - i); d = q.read(n * M).ljust(n * M, b'\0')
        if hashlib.md5(d).hexdigest() != da.get(i): z.write(d); print(f'{i}:{n}')
P
	echo "$1: $(wc -l <"$t/liste") von $(((m + 3) / 4)) Stuecken geaendert"
	"$w/stroemen.py" "$t/$1.gz" "$(teil sd "$4")$(offen)gunzip | for x in $(tr "\n" " " <"$t/liste"); do dd of=\$P bs=1M seek=\$(($3 / 2048 + \${x%:*})) count=\${x#*:} conv=notrunc iflag=fullblock 2>/dev/null || echo FEHLER \$x; done; sync; echo 3 >/proc/sys/vm/drop_caches; dd if=\$P bs=4096 skip=$(($3 / 8)) count=$((n / 4096)) 2>/dev/null | sha256sum" | tee "$t/log"
	grep -q "$soll" "$t/log" && echo "$1: Pruefsumme gleich" || { echo "$1: PRUEFSUMME FALSCH"; exit 1; }
}
for a in ${*:-sichern super metadata daten}; do
	case $a in
	sichern) mkdir -p "$ablage"
		[ ! -e "$ablage/super-kopf.img" ] || { echo "Sicherung liegt schon in $ablage"; continue; }
		hole metadata "$ablage/metadata.img"; hole misc "$ablage/misc.img"; hole super "$ablage/super-kopf.img" 1048576 ;;
	misc) mkdir -p "$ablage"; z=$ablage/misc-$(date +%Y%m%d-%H%M%S).img; hole misc "$z"; "$w/misc-pruefen.py" "$z" ;;
	super) # Laeuft auf Slot A noch ein Update zusammen, stehen seine Partitionen nicht dort, wo die Tabelle sagt
		[ -s "$ablage/metadata.img" ] || { echo "Erst sichern"; exit 1; }
		n=$(/usr/sbin/debugfs -R 'ls -p /ota/snapshots' "$ablage/metadata.img" 2>/dev/null | grep -cE '^/[1-9]' || true)
		[ "$n" -le 2 ] || { echo "Slot A hat offene Snapshots, erst dort starten und warten"; exit 1; }
		hole super "$t/kopf" 1048576
		"$w/super-slot-b.py" "$t/kopf" "$t/neu" $(for p in system system_ext product vendor; do echo "$p=$(stat -L -c %s "$bild/$p.img")"; done) | tee "$t/lage"
		while read -r p sektor anzahl; do
			case $p in '#'*) continue ;; esac
			cp "$bild/$p.img" "$t/$p.roh"; truncate -s $((anzahl * 512)) "$t/$p.roh"; schreibe "$p" "$t/$p.roh" "$sektor" super; rm "$t/$p.roh"
		done <"$t/lage"
		schreibe tabelle "$t/neu" 0 super ;;
	metadata) truncate -s 32M "$t/m"; /usr/sbin/mke2fs -q -t ext4 -b 4096 -I 512 "$t/m"; schreibe metadata "$t/m" 0 metadata ;;
	leeren) # stroemen.py packt den Befehl in sh -c '...', innen deshalb nur doppelte Anfuehrungszeichen
		# Zuerst der Schluessel von /data: Nach einem Wechsel zwischen Software und TEE kann ihn niemand mehr oeffnen, und Android bleibt beim Start stehen
		"$w/stroemen.py" - "$(teil sd metadata)$(offen)for m in crc16 mbcache jbd2 ext4; do [ -d /sys/module/\$m ] || insmod /lib/modules/\$m.ko; done; mkdir -p /tmp/md; mount -t ext4 \$P /tmp/md || exit 1; rm -rf /tmp/md/vold/metadata_encryption; sync; [ ! -e /tmp/md/vold/metadata_encryption ] && echo SCHLUESSEL-WEG; umount /tmp/md && echo AUSGEHAENGT" | tee "$t/log"
		grep -q "^SCHLUESSEL-WEG" "$t/log" && grep -q "^AUSGEHAENGT" "$t/log" || { echo "Schluessel in metadata nicht geloescht"; exit 1; }
		# Android legt /data neu an, wenn im ersten Block nur Nullen stehen
		"$w/stroemen.py" - "$(teil sd userdata)$(offen)dd if=/dev/zero of=\$P bs=1M count=16 conv=fsync 2>/dev/null; echo 3 >/proc/sys/vm/drop_caches; [ \$(head -c 16777216 \$P | tr -d \"\\000\" | wc -c) = 0 ] && echo USERDATA-LEER" | tee "$t/log"
		grep -q "^USERDATA-LEER" "$t/log" || { echo "userdata nicht geleert"; exit 1; } ;;
	daten) # Nur belegte Segmente kopieren, vergroessern (das Dateisystem ist so gross wie die Partition der Karte), Dateien vergleichen
		"$hier/f2fs/bauen.sh" "$t/fsck"; gzip -c "$t/fsck" >"$t/fsck.gz"
		"$w/stroemen.py" "$t/fsck.gz" "$(teil mmcblk userdata) K=\$P; $(teil sd userdata) I=\$P; $(offen) $(cat <<'T'
rm -rf /run/f2fs; mkdir /run/f2fs; cd /run/f2fs; gunzip >fsck.f2fs; chmod 755 fsck.f2fs; ln -sf fsck.f2fs dump.f2fs; ln -sf fsck.f2fs resize.f2fs; export F2FS_PRUEFEN=1
./dump.f2fs -f -d 1 -s 0~-1 $K >sit.log 2>&1; H=$(awk "/^main_blkaddr/{print \$(NF-0)+0; exit}" sit.log | tr -d "]")
[ "$H" -gt 0 ] && [ $((H % 512)) = 0 ] || { echo main_blkaddr unklar: $H; exit 1; }
awk -v h=$((H / 512)) "NR==1{a=0;l=h} /^segno:/{gsub(/segno:|vblocks:/,\" \"); if (\$2>0) { if (\$1+h==a+l) l++; else {print a,l; a=\$1+h; l=1} }} END{print a,l}" dump_sit >stuecke
awk "{s+=\$2} END{print s*2, \"MiB in\", NR, \"Stuecken\"}" stuecke
while read a l; do dd if=$K of=$I bs=2M skip=$a seek=$a count=$l conv=notrunc 2>/dev/null || { echo FEHLER bei Segment $a; exit 1; }; done <stuecke
sync; echo 3 >/proc/sys/vm/drop_caches
./dump.f2fs -f -r $K | grep "^I " >karte.liste & ./resize.f2fs -F $I >resize.log 2>&1 || { tail -5 resize.log; exit 1; }
sync; echo 3 >/proc/sys/vm/drop_caches
./dump.f2fs -f -r $I | grep "^I " >intern.liste & ./fsck.f2fs -f $I >fsck.log 2>&1 || { grep -e Fail -e ASSERT fsck.log; echo DATEISYSTEM FEHLERHAFT; exit 1; }; wait
[ $(wc -l <karte.liste) -gt 100 ] && cmp karte.liste intern.liste && ! grep -v " 0$" intern.liste && echo Dateisystem in Ordnung, $(wc -l <intern.liste) Dateien gleich || { diff karte.liste intern.liste | head; echo DATEN VERSCHIEDEN; exit 1; }
T
)" ;;
	esac
done
