#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# vendor-module.sh QUELLE ZIEL [alltag]: vendor.img mit den Modulen des neuen Kernels, ohne Android-Bau und ohne root.
# Tauscht in einer Kopie von QUELLE die Module aus bau/out-android (oder out-android-alltag) und treiber/, dazu yunluo-module.sh, yunluo-funk.sh, fstab.yunluo, tee.rc, sensors.conf, ucm/, die Firmware des Touchscreens und das Overlay fuers Framework.
# Ergaenzt die Teile fuer Hotspot und Wi-Fi Direct. Braucht LINEAGE fuer aapt2, apksigner und die Datei der Faehigkeit; gebaut wird dort nichts.
# APK_SCHLUESSEL=PFAD ohne Endung (.pk8, .x509.pem): Schluessel fuer die Overlays, ohne ihn der oeffentliche Testschluessel.
# Legt den Ordner an, in dem die offenen Funktreiber ihre Firmware suchen, wenn er fehlt.
# Alles andere bleibt. QUELLE und Kernel gehoeren zur selben Bauart. Danach das Startbild aus bau/android-start.sh nehmen, es gehoert dazu.
# Aufspielen: BILD=ORDNER android/intern-schreiben.sh super, mit system.img, system_ext.img, product.img und dem neuen vendor.img im ORDNER.
set -euo pipefail
export PATH=$PATH:/usr/sbin LC_ALL=C
hier=$(cd "$(dirname "$0")" && pwd); aus=out-android${3:+-$3}; kern=$hier/../bau/$aus
[ $# -ge 2 ] && [ "$1" != "$2" ] || { sed -n 3,9p "$0"; exit 1; }
export TMPDIR="$hier/../tmp"; mkdir -p "$TMPDIR"; t=$(mktemp -d); trap 'rm -rf "$t"' EXIT; mkdir "$t/ko" "$t/zurueck"
case $(debugfs -R 'cat /build.prop' "$1" 2>/dev/null | sed -n 's/^ro.vendor.build.type=//p') in
user) [ "${3:-}" = alltag ] || { echo "QUELLE ist die Alltagsversion, alltag fehlt"; exit 1; } ;;
userdebug) [ "${3:-}" != alltag ] || { echo "QUELLE ist die Entwicklungsversion"; exit 1; } ;;
*) echo "keine Bauart in QUELLE"; exit 1 ;;
esac
# Wie kopieren.sh: ohne Debug-Angaben, danach signiert
sed "s,^,$kern/," "$kern/modules.order" | sed 's/\.o$/.ko/' | while read -r f; do aarch64-linux-gnu-strip --strip-debug -o "$t/ko/${f##*/}" "$f"; done
cp "$hier/../treiber/$aus/module/"*.ko "$t/ko/"
if grep -qx CONFIG_MODULE_SIG=y "$kern/.config"; then
	k=$(sed -n 's/^CONFIG_MODULE_SIG_KEY="\(.*\)"$/\1/p' "$kern/.config")
	for f in "$t"/ko/*.ko; do "$kern/scripts/sign-file" sha256 "$k" "$k" "$f"; done
fi
v=$(strings "$kern/arch/arm64/boot/Image" | sed -n 's/^Linux version \([^ ]*\) .*/\1/p' | head -n 1)
for f in "$t"/ko/*.ko; do [ "$(modinfo -F vermagic "$f" | cut -d' ' -f1)" = "$v" ] || { echo "${f##*/} passt nicht zu $v"; exit 1; }; done
cp "$1" "$2"; chmod u+w "$2"
# Platz fuer groessere Module; die Partition in super waechst mit
resize2fs "$2" $((($(stat -c %s "$2") / 1048576 + 16)))M >/dev/null 2>&1 || { e2fsck -fy "$2" >/dev/null 2>&1 || [ $? -le 1 ]; resize2fs "$2" $((($(stat -c %s "$2") / 1048576 + 16)))M >/dev/null; }
regel() { debugfs -R "ea_get -V $1 security.selinux" "$2" 2>/dev/null; }
printf 'u:object_r:vendor_file:s0\0' >"$t/kontext"
# Einzelne Dateien: Ziel in vendor, Quelle in android/geraet, Rechte, Gruppe, Kontext. tee.rc gibt es nur mit YUNLUO_TEE in schalter.mk
cat >"$t/dateien" <<'D'
/bin/yunluo-module.sh init/yunluo-module.sh 0755 2000 yunluo_start_exec
/bin/yunluo-funk.sh init/yunluo-funk.sh 0755 2000 yunluo_start_exec
/etc/fstab.yunluo init/fstab.yunluo 0644 0 vendor_configs_file
/etc/init/hw/init.yunluo.rc init/init.yunluo.rc 0644 0 vendor_configs_file
/etc/init/yunluo-tee.rc tee/tee.rc 0644 0 vendor_configs_file
/etc/sensors/sensors.conf sensors.conf 0644 0 vendor_configs_file
/etc/alsa/ucm2/conf.d/mt6789-mt6366/mt6789-mt6366.conf ucm/mt6789-mt6366.conf 0644 0 vendor_configs_file
/etc/alsa/ucm2/conf.d/mt6789-mt6366/HiFi.conf ucm/HiFi.conf 0644 0 vendor_configs_file
D
if [ -z "$(regel /etc/init/yunluo-tee.rc "$1" | tr -d '\0')" ]; then echo "ohne TEE: yunluo-tee.rc fehlt in QUELLE"; sed -i '/yunluo-tee.rc/d' "$t/dateien"; fi
[ "$(regel /lib/modules/mtk-smi.ko "$1" | tr -d '\0')" = u:object_r:vendor_file:s0 ] || { echo "SELinux-Kontext in QUELLE anders als erwartet"; exit 1; }
# Overlays ohne Android-Bau, Fassung und SDK wie von Soong. Mit dem oeffentlichen Testschluessel koennte jede App mit
# demselben Paketnamen sie ersetzen, fuer den Alltag deshalb den eigenen Schluessel nehmen
L=${LINEAGE:?LINEAGE=Quellbaum fehlt}; sdk=$L/prebuilts/sdk; mkdir "$t/geraet"
if [ -z "${APK_SCHLUESSEL:-}" ]; then APK_SCHLUESSEL=$L/build/make/target/product/security/testkey; echo "ACHTUNG: Overlays mit dem oeffentlichen Testschluessel unterschrieben, nur fuer Tests. Sonst APK_SCHLUESSEL=PFAD ohne Endung"; fi
# overlay ORDNER_MIT_RES MANIFEST NAME.apk [ZWEITER_ORDNER_MIT_RES]
overlay() {
	zwei=; [ -z "${4:-}" ] || { "$sdk/tools/linux/bin/aapt2" compile --dir "$4/res" -o "$t/$3-2.zip"; zwei=$t/$3-2.zip; }
	"$sdk/tools/linux/bin/aapt2" compile --dir "$1/res" -o "$t/$3.zip"
	"$sdk/tools/linux/bin/aapt2" link --no-resource-deduping --no-resource-removal --version-code 37 --version-name 17 --min-sdk-version 37 --target-sdk-version 37 -I "$sdk/current/public/android.jar" --manifest "$2" -o "$t/$3" ${zwei:+"$zwei"} "$t/$3.zip"
	java --enable-native-access=ALL-UNNAMED -jar "$sdk/tools/linux/lib/apksigner.jar" sign --v4-signing-enabled false --key "$APK_SCHLUESSEL.pk8" --cert "$APK_SCHLUESSEL.x509.pem" --out "$t/geraet/$3" "$t/$3"
}
for o in WifiResOverlay TetheringResOverlay; do overlay "$hier/geraet/overlay/$o" "$hier/geraet/overlay/$o/AndroidManifest.xml" ${o}YunluoMainline.apk; done
# Das Overlay fuer das Framework macht im Android-Bau Soong aus overlay-framework und dem von device/mainline/common, mit diesem Namen und diesem Manifest
fw=framework-res__lineage_yunluo_mainline__auto_generated_rro_vendor.apk
cat >"$t/fw.xml" <<'M'
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="android.auto_generated_rro_vendor__" android:versionCode="1" android:versionName="1.0">
    <application android:hasCode="false" android:extractNativeLibs="true"/>
    <uses-sdk android:minSdkVersion="37" android:targetSdkVersion="37"/>
    <overlay android:targetPackage="android" android:priority="0" android:isStatic="true"/>
</manifest>
M
overlay "$hier/geraet/overlay-framework/frameworks/base/core/res" "$t/fw.xml" $fw "$L/device/mainline/common/overlays/overlay/frameworks/base/core/res"
cp "$L/frameworks/native/data/etc/android.hardware.wifi.direct.xml" "$hier/geraet/p2p_supplicant_overlay.conf" "$hier/geraet/media_profiles_V1_0.xml" "$t/geraet/"
cp -r "$hier/geraet/init" "$hier/geraet/tee" "$hier/geraet/ucm" "$hier/geraet/sensors.conf" "$t/geraet/"
# Eigenschaften fuer Wi-Fi Direct und Bluetooth aus vendor.prop anhaengen, wenn sie fehlen
debugfs -R 'cat /build.prop' "$1" 2>/dev/null >"$t/geraet/build.prop"
for e in wifi.direct.interface bluetooth.device.class_of_device; do
	grep -q "^$e=" "$t/geraet/build.prop" || grep "^$e=" "$hier/geraet/vendor.prop" >>"$t/geraet/build.prop"
done
# Firmware des Touchscreens, je nach Display eine andere
for f in "$hier"/../touch/firmware/*.bin; do cp "$f" "$t/geraet/"; echo "/firmware/${f##*/} ${f##*/} 0644 0 vendor_firmware_file" >>"$t/dateien"; done
cat >>"$t/dateien" <<'D'
/build.prop build.prop 0600 0 vendor_file
/etc/media_profiles_V1_0.xml media_profiles_V1_0.xml 0644 0 vendor_configs_file
/etc/permissions/android.hardware.wifi.direct.xml android.hardware.wifi.direct.xml 0644 0 vendor_configs_file
/etc/wifi/p2p_supplicant_overlay.conf p2p_supplicant_overlay.conf 0644 0 vendor_configs_file
/overlay/WifiResOverlayYunluoMainline.apk WifiResOverlayYunluoMainline.apk 0644 0 vendor_overlay_file
/overlay/TetheringResOverlayYunluoMainline.apk TetheringResOverlayYunluoMainline.apk 0644 0 vendor_overlay_file
/overlay/framework-res__lineage_yunluo_mainline__auto_generated_rro_vendor.apk framework-res__lineage_yunluo_mainline__auto_generated_rro_vendor.apk 0644 0 vendor_overlay_file
D
while read -r z q m g k; do
	# Eine neue Datei bekommt den Kontext ihrer Nachbarn
	if [ -z "$(regel $z "$1" | tr -d '\0')" ]; then echo "neu: $z"; printf "u:object_r:$k:s0\\0" >"$t/kontext-$k"; [ "$(regel ${z%/*} "$1" | tr -d '\0')" = u:object_r:$k:s0 ] || { echo "${z%/*}: SELinux-Kontext in QUELLE anders als erwartet"; exit 1; }; continue; fi
	[ "$(regel $z "$1" | tr -d '\0')" = u:object_r:$k:s0 ] || { echo "$z: SELinux-Kontext in QUELLE anders als erwartet"; exit 1; }; printf "u:object_r:$k:s0\\0" >"$t/kontext-$k"
done <"$t/dateien"
debugfs -R 'ls -p /lib/modules' "$1" 2>/dev/null | cut -d/ -f6 | grep '\.ko$' | sort >"$t/alt"
# Ohne die Vorlage geht WLAN nach dem Leeren von /data nicht an, ein aelteres System hat sie nicht
debugfs -R 'ls -p /etc/wifi' "$1" 2>/dev/null | cut -d/ -f6 | grep -qx wpa_supplicant.conf || { echo "wpa_supplicant.conf fehlt in QUELLE, System neu bauen"; exit 1; }
(cd "$t/ko" && ls) | sort >"$t/neu"; { diff "$t/alt" "$t/neu" || [ $? = 1 ]; } | sed -n 's/^< /entfaellt: /p; s/^> /neu: /p'
{
while read -r m; do echo "rm /lib/modules/$m"; done <"$t/alt"
echo "cd /lib/modules"
while read -r m; do echo "write $t/ko/$m $m"; echo "sif $m mode 0100644"; echo "sif $m uid 0"; echo "sif $m gid 0"; echo "ea_set -f $t/kontext $m security.selinux"; done <"$t/neu"
while read -r z q m g k; do
	n=${z##*/}; d=${z%/*}; echo "cd ${d:-/}"; [ -z "$(regel $z "$1" | tr -d '\0')" ] || echo "rm $n"; echo "write $t/geraet/$q $n"; echo "sif $n mode 010$m"; echo "sif $n uid 0"; echo "sif $n gid $g"; echo "ea_set -f $t/kontext-$k $n security.selinux"
done <"$t/dateien"
# firmware/mediatek/mt6789 zeigt auf firmware, dort liegen dieselben Dateien fuer beide Treibersaetze
if [ -z "$(regel /firmware/mediatek/mt6789 "$1" | tr -d '\0')" ]; then
	printf 'u:object_r:vendor_firmware_file:s0\0' >"$t/kontext-firmware"
	echo "cd /firmware"; echo "mkdir mediatek"; echo "sif mediatek mode 040755"; echo "sif mediatek uid 0"; echo "sif mediatek gid 2000"; echo "ea_set -f $t/kontext-firmware mediatek security.selinux"
	echo "cd mediatek"; echo "symlink mt6789 /vendor/firmware"; echo "ea_set -f $t/kontext-firmware mt6789 security.selinux"
fi
} >"$t/befehle"
debugfs -w -f "$t/befehle" "$2" >"$t/log" 2>&1; ! grep -iE 'no space|could not|not found|error|failed|unknown' "$t/log" || exit 1
# Freie Zaehler richtigstellen, dann muss das Dateisystem ohne Fehler sein
e2fsck -fy "$2" >"$t/fsck" 2>&1 || [ $? -le 1 ]; e2fsck -fn "$2" >"$t/fsck" 2>&1 || { cat "$t/fsck"; exit 1; }
# Alles zuruecklesen: Inhalt, Rechte, Kontext. modules.dep und die anderen Listen bleiben alt, yunluo-module.sh braucht sie nicht
debugfs -R "rdump /lib/modules $t/zurueck" "$2" >/dev/null 2>&1; diff -r -x "modules.*" "$t/ko" "$t/zurueck/modules"
while read -r m; do debugfs -R "stat /lib/modules/$m" "$2" 2>/dev/null | tr -s ' \n' ' ' | grep -q 'Mode: 0644 .*User: 0 Group: 0 .*security.selinux (26) = "u:object_r:vendor_file:s0' || { echo "$m: Rechte oder Kontext falsch"; exit 1; }; done <"$t/neu"
while read -r z q m g k; do
	debugfs -R "cat $z" "$2" 2>/dev/null | cmp - "$t/geraet/$q"; [ "$(regel $z "$2" | tr -d '\0')" = u:object_r:$k:s0 ] &&
		debugfs -R "stat $z" "$2" 2>/dev/null | tr -s ' \n' ' ' | grep -q "Mode: $m .*User: 0 Group: $g " || { echo "$z: Rechte oder Kontext falsch"; exit 1; }
done <"$t/dateien"
for z in /firmware/mediatek /firmware/mediatek/mt6789; do [ "$(regel $z "$2" | tr -d '\0')" = u:object_r:vendor_firmware_file:s0 ] || { echo "$z: Kontext falsch"; exit 1; }; done
debugfs -R 'stat /firmware/mediatek/mt6789' "$2" 2>/dev/null | grep -q 'link dest: "/vendor/firmware"' || { echo "firmware/mediatek/mt6789 falsch"; exit 1; }
echo "$2: $(wc -l <"$t/neu") Module fuer $v, $(($(stat -c %s "$2") / 1048576)) MiB"
