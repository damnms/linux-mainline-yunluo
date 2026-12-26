#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# android-start.sh RAMDISK ZIEL [intern [SCHALTER...]]: Android-Kernel mit eingebetteter Ramdisk, Vorstufe und Bootconfig bauen (out-android-start),
# daraus ZIEL/boot_b.img. Mit "intern" startet Android vom internen Speicher (android/bootconfig-intern) statt von der microSD.
# Schalter, ohne neuen Android-Bau; das Startbild bleibt Partner des Systems aus demselben Bau:
#   permissive     SELinux nur meldend, als Rueckweg: ohne adb laesst sich ein Verbot beim Start nicht beheben
#   ruhig          beim Starten und Ausschalten keine Kernelmeldungen auf dem Bildschirm. Log und Text nach einem Absturz bleiben
#   encoder        H.264 in Hardware aufnehmen
#   funk-offen     WLAN und Bluetooth mit den offenen Treibern (mt7615e, btmtkuart) statt mit denen von MediaTek.
#                  Das System enthaelt beide, yunluo-funk.sh richtet sich nach dem Geraetebaum im Startbild
#   ohne-widevine  Widevine L3 aus
#   tee            Schluesselspeicher und Gatekeeper im TEE statt der Software-Dienste. Braucht ein leeres /data, zurueck ebenso: intern-schreiben.sh leeren.
#                  Das Tor zum RPMB bleibt fuers Schreiben zu, eine PIN laesst sich so nicht setzen
#   tee-schreiben  wie tee, dazu darf Gatekeeper seine zwei Bloecke im RPMB schreiben. Der RPMB laesst sich nicht zurueckspielen
#   schlaf-a, -c, -d, -e       Stufen des tiefen Schlafs, einzeln: USB im Schlaf aus und Kabel weckt; MCUSYS aus; 26 MHz aus; tiefer Leerlauf.
#                  Stehen als yunluo_sleep.stages in der Befehlszeile, im Betrieb umschaltbar in /sys/module/yunluo_sleep/parameters/stages
#   schlaf-b1, -b2, -b3        unbenutzte Regler, Takte, Domaenen nach dem Start abschalten, schlaf-b ist alles drei. Nur im Startbild
#   alltag         Startbild der Alltagsversion: gehaerteter Kernel (android-alltag.config), ruhig, echte Seriennummer, ohne USB-Konsole.
#                  Nur mit dem System aus ART=user android/bauen.sh, dessen Module zu diesem Kernel gehoeren
#   cfi-melden     mit alltag: der Kernel meldet einen Aufruf mit falschem Typ (CFI) und laeuft weiter, statt anzuhalten. Fuer den ersten Test
#   ohne-vulkan    Vulkan aus, auch wenn es am Tablet eingeschaltet ist: Rueckweg, falls Android damit nicht startet
# LINEAGE=ORDNER: LineageOS-Baum mit clang und mkbootimg, Vorgabe lineage neben dem Projektordner.
# RAMDISK ist ramdisk.img aus dem Android-Bau oder ein Ordner (Test in QEMU).
set -eu
hier=$(cd "$(dirname "$0")" && pwd); wurzel=$(cd "$hier/.." && pwd)
baum=${LINEAGE:-$(cd "$wurzel/.." && pwd)/lineage}; werk=$baum/prebuilts; r=$hier/android-ramdisk
# Dienste und Pakete der Bauart stecken im System, hier passt nur die Ramdisk dazu
alltag=; case " $* " in *" alltag "*) alltag=ja ;; esac
[ -z "$alltag" ] || [ "${3:-}" = intern ] || { echo "alltag gibt es nur mit intern"; exit 1; }
rm -rf "$r"; mkdir -p "$r" "$2"
if [ -d "$1" ]; then cp -a "$1/." "$r/"; else gzip -dc "$1" | (cd "$r" && cpio -idm --quiet --no-absolute-filenames -f 'dev/*'); fi
[ -e "$r/init" ] || { echo "kein /init in der Ramdisk"; exit 1; }
mv "$r/init" "$r/init.android"
# fstab direkt aus dem Geraetebaum: Aenderungen gehen so ohne Android-Bau
[ ! -e "$r/system/etc/fstab.yunluo" ] || cp "$wurzel/android/geraet/init/fstab.yunluo" "$r/system/etc/"
mkdir "$r/rettung"
# Geraetedateien aus Androids Ramdisk: ohne Root legt sie nur der Kernel-Bau an
cat >"$hier/android-knoten.txt" <<'K'
dir /dev 0755 0 0
nod /dev/null 0600 0 0 c 1 3
nod /dev/console 0600 0 0 c 5 1
nod /dev/urandom 0600 0 0 c 1 9
nod /dev/kmsg 0600 0 0 c 1 11
K
cp "$wurzel/android/vorstufe/init" "$r/init"; chmod 755 "$r/init"
cp "$wurzel/android/vorstufe/start" "$wurzel/android/vorstufe/vorlauf" "$wurzel/android/vorstufe/rettung" "$wurzel/android/vorstufe/intern" "$wurzel/android/vorstufe/werksreset" "$wurzel/mini-linux/busybox" "$wurzel/mini-linux/neustart" "$r/rettung/"
for p in kmsglog wechsel rueckfall; do aarch64-linux-gnu-gcc -O2 -static -s -Wall -Wextra -o "$r/rettung/$p" "$wurzel/android/vorstufe/$p.c"; done
chmod 755 "$r"/rettung/*
[ -z "$alltag" ] || : >"$r/rettung/alltag"
bc=$wurzel/android/bootconfig${3:+-$3}
tausch=; tee=; rpmb=; stufen=; cfi=; dtb=mt8781-xiaomi-yunluo; n=0; for a; do
	n=$((n + 1)); [ $n -gt 3 ] || continue
	[ "$bc" = "$hier/bootconfig-schalter" ] || { cp "$bc" "$hier/bootconfig-schalter"; bc=$hier/bootconfig-schalter; }
	case $a in
	# Ohne SELINUX_DEVELOP gibt es kein "nur melden"
	permissive) [ -z "$alltag" ] || { echo "permissive geht im Alltag nicht"; exit 1; }
		sed -i 's/^androidboot.selinux = .*/androidboot.selinux = "permissive"/' "$bc"; grep -q 'selinux = "permissive"' "$bc" ;;
	# Dazu kein blinkender Strich auf dem leeren Bildschirm und keine Eingabezeile von Androids Shell auf /dev/console
	ruhig) tausch="$tausch loglevel=7:loglevel=1"; printf '%s\n' 'kernel.vt.global_cursor_default = 0' 'androidboot.serialconsole = "0"' >>"$bc" ;;
	# Die Seriennummer kommt vom Bootloader. Programme duerfen das Kernel-Log nicht mehr fluten
	alltag) tausch="$tausch loglevel=7:loglevel=1"; sed -i '/^androidboot.serialno = /d; /^kernel.printk.devkmsg = /d' "$bc"; echo 'kernel.vt.global_cursor_default = 0' >>"$bc" ;;
	cfi-melden) [ -n "$alltag" ] || { echo "cfi-melden gibt es nur mit alltag"; exit 1; }; cfi=ja ;;
	encoder) echo 'androidboot.yunluo.encoder = "1"' >>"$bc" ;;
	ohne-widevine) sed -i '/^androidboot.product.hardware.sku = "widevine"$/d' "$bc" ;;
	funk-offen) dtb=mt8781-xiaomi-yunluo-mt76 ;;
	tee) tee=ja ;;
	tee-schreiben) tee=ja; rpmb=ja ;;
	schlaf-[acde]) stufen=$stufen${a#schlaf-} ;;
	schlaf-b1) tausch="$tausch regulator_ignore_unused:" ;;
	schlaf-b2) tausch="$tausch clk_ignore_unused:" ;;
	schlaf-b3) tausch="$tausch pd_ignore_unused:" ;;
	schlaf-b) tausch="$tausch regulator_ignore_unused: clk_ignore_unused: pd_ignore_unused:" ;;
	ohne-vulkan) echo 'androidboot.yunluo.vulkan = "0"' >>"$bc" ;;
	*) echo "unbekannter Schalter: $a"; exit 1 ;;
	esac
done
[ -z "$stufen" ] || echo "kernel.yunluo_sleep.stages = \"$stufen\"" >>"$bc"
if [ -n "$tee" ]; then
	# Das Manifest waehlt die SKU. "none" laesst apexd die Software-Dienste samt ihren Manifesten auslassen
	sed -i 's/^androidboot.product.hardware.sku = "widevine"$/androidboot.product.hardware.sku = "widevinetee"/' "$bc"
	grep -q '^androidboot.product.hardware.sku' "$bc" || echo 'androidboot.product.hardware.sku = "tee"' >>"$bc"
	cat >>"$bc" <<'K'
androidboot.yunluo.tee = "1"
androidboot.vendor.apex.com.android.hardware.keymint = "none"
androidboot.vendor.apex.com.android.hardware.gatekeeper = "none"
kernel.ufshcd_core.rpmb = 1
K
	[ -z "$rpmb" ] || echo 'androidboot.yunluo.rpmb = "1"' >>"$bc"
fi
{ cat "$hier/android.config"
[ -z "${3:-}" ] || grep -hv '^#' "$hier/android-$3.config"
[ -z "$alltag" ] || sed "s,@BAU@,$hier," "$hier/android-alltag.config"
[ -z "$cfi" ] || echo CONFIG_CFI_PERMISSIVE=y
echo "CONFIG_ARM64_EMBEDDED_DTB_FILE=\"arch/arm64/boot/dts/mediatek/$dtb.dtb\""
echo "CONFIG_INITRAMFS_SOURCE=\"$r $hier/android-knoten.txt\""
echo "CONFIG_INITRAMFS_ROOT_UID=$(id -u)"
echo "CONFIG_INITRAMFS_ROOT_GID=$(id -g)"
echo "CONFIG_BOOT_CONFIG_FORCE=y"
echo "CONFIG_BOOT_CONFIG_EMBED=y"
echo "CONFIG_BOOT_CONFIG_EMBED_FILE=\"$bc\""; } >"$hier/android-start.config"
aus=out-android-start${3:+-$3}${alltag:+-alltag}
[ -z "$alltag" ] || "$hier/modulschluessel.sh"
clang=$werk/clang/host/linux-x86/clang-r547379
export PATH="$clang/bin:$PATH" LIBCLANG_PATH="$clang/lib" KBUILD_BUILD_USER=bau KBUILD_BUILD_HOST=yunluo LOCALVERSION=
export LLVM_BAU="LLVM=1 RUSTC=$HOME/.cargo/bin/rustc BINDGEN=$werk/clang-tools/linux-x86/bin/bindgen KRUSTFLAGS=--remap-path-prefix=$HOME/.rustup=/rustup"
"$hier/konfigurieren.sh" "$aus" android-start.config
nice -n 15 make -s -C "$hier/linux" O="$hier/$aus" ARCH=arm64 $LLVM_BAU -j"${JOBS:-20}" Image Image.gz mediatek/$dtb.dtb
export TMPDIR="$wurzel/tmp"; mkdir -p "$TMPDIR"; t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
kern=$hier/$aus/arch/arm64/boot/Image.gz
if [ -n "$tausch" ]; then
	# loglevel aus der Bootconfig kaeme zu spaet, und entfernen kann sie nichts. Die Befehlszeile steht im eingebetteten Geraetebaum:
	# Woerter gleich lang ersetzen, ALT:NEU, ohne NEU durch Leerzeichen
	python3 - "$hier/$aus/arch/arm64/boot/Image" "$t/Image" $tausch <<'P'
import sys
b = open(sys.argv[1], 'rb').read(); i = b.index(b'console=tty0 loglevel='); j = b.index(b'\0', i); z = b[i:j] + b' '
assert b.count(b'console=tty0 loglevel=') == 1, 'Befehlszeile im Kernel nicht eindeutig'
for w in dict.fromkeys(sys.argv[3:]):
    alt, neu = (x.encode() for x in w.split(':')); alt = b' ' + alt + b' '
    assert z.count(alt) == 1, f'{w} steht nicht in der Befehlszeile'
    z = z.replace(alt, b' ' + neu.ljust(len(alt) - 2) + b' ')
z = z[:-1]; assert len(z) == j - i
print('Befehlszeile:', ' '.join(z.decode().split())); open(sys.argv[2], 'wb').write(b[:i] + z + b[j:])
P
	gzip -n9 "$t/Image"; kern=$t/Image.gz
fi
mkdir "$t/r"; (cd "$t/r" && echo . | cpio -o -H newc --owner 0:0 --quiet | gzip -n9) >"$t/leer.gz"
export PYTHONDONTWRITEBYTECODE=1
python3 $baum/system/tools/mkbootimg/mkbootimg.py --header_version 4 --os_version 17.0.0 --os_patch_level 2026-12 \
	--kernel "$kern" --ramdisk "$t/leer.gz" -o "$2/boot_b.img"
python3 $baum/external/avb/avbtool.py add_hash_footer --image "$2/boot_b.img" --partition_name boot --partition_size 67108864 --algorithm NONE --salt 00
ls -la "$2/boot_b.img"
