#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# kopieren.sh: Geraetebaum, Module, Firmware fuer Touch und Funk in den LineageOS-Baum legen (device/xiaomi/yunluo_mainline).
# Dazu Widevine, wenn geraet/schalter.mk es einschaltet: geschlossene Dateien und eine Aenderung in hardware/interfaces.
# Dazu Vulkan, wenn es dort eingeschaltet ist. VULKAN=DATEI: andere Bibliothek
# Nimmt die Module aus bau/out-android-alltag und signiert sie. LINEAGE=ORDNER: anderer Baum, zum Probieren
set -eu
hier=$(cd "$(dirname "$0")" && pwd); aus=out-android-alltag; kern=$hier/../bau/$aus
neben=$(cd "$hier/../.." && pwd); baum=${LINEAGE:-$neben/lineage}; ziel=$baum/device/xiaomi/yunluo_mainline
# Ohne Zeitstempel der Quelle: ninja vergleicht Zeiten und uebersaehe sonst Aenderungen, die aelter als der letzte Bau sind
rsync -rlp --checksum --delete --exclude=/module --exclude=/firmware --exclude=/connsys --exclude=/vorstufe --exclude=/vulkan "$hier/geraet/" "$ziel/"
mkdir -p "$ziel/module" "$ziel/firmware" "$ziel/connsys" "$ziel/vorstufe"; rm -f "$ziel"/module/*.ko
sed "s,^,$kern/," "$kern/modules.order" | sed 's/\.o$/.ko/' | while read -r f; do
	aarch64-linux-gnu-strip --strip-debug -o "$ziel/module/${f##*/}" "$f"
done
# Funktreiber: vorher treiber/bauen.sh out-android-alltag LLVM=1
cp "$hier/../treiber/$aus/module/"*.ko "$ziel/module/"
# Zuletzt signieren: strip entfernt die Signatur. Ohne sie laedt der Kernel nichts
if grep -qx CONFIG_MODULE_SIG=y "$kern/.config"; then
	k=$(sed -n 's/^CONFIG_MODULE_SIG_KEY="\(.*\)"$/\1/p' "$kern/.config")
	for f in "$ziel"/module/*.ko; do "$kern/scripts/sign-file" sha256 "$k" "$k" "$f"; done
fi
# Dienste, die auch die Vorstufe benutzt
for f in slotgut kmsglog; do cmp -s "$hier/vorstufe/$f.c" "$ziel/vorstufe/$f.c" || cp "$hier/vorstufe/$f.c" "$ziel/vorstufe/"; done
cmp -s "$hier/../mini-linux/quelle/connsys.c" "$ziel/connsys/connsys.c" || cp "$hier/../mini-linux/quelle/connsys.c" "$ziel/connsys/"
f=$hier/../wlan/firmware
for f in "$hier"/../touch/firmware/*.bin "$f"/*.bin "$f/WMT_SOC.cfg" "$f/txpowerctrl.cfg" "$hier/../mini-linux/wifi.cfg"; do cp -L "$f" "$ziel/firmware/"; done
# Widevine. Die Dateien kommen vom eigenen Tablet (android/geschlossen-holen.sh) und duerfen in kein Repository
g=$baum/vendor/xiaomi/yunluo_geschlossen/widevine; q=${WIDEVINE:-$neben/yunluo-tee/geschlossen/widevine}
p=$hier/quellen/hardware_interfaces/matrix-7.patch; m=$baum/hardware/interfaces
if grep -qx 'YUNLUO_WIDEVINE := true' "$hier/geraet/schalter.mk"; then
	(cd "$q" && sha256sum --quiet -c SHA256) || { echo "Widevine: Dateien fehlen oder sind veraendert: $q"; exit 1; }
	mkdir -p "$g"; ! git -C "$g" rev-parse --show-toplevel >/dev/null 2>&1 || { echo "Widevine: $g liegt in einem Repository"; exit 1; }
	rsync -rlp --checksum --delete "$q/" "$g/"
	# Der alte Eintrag fuer HIDL-DRM ist auf dieser Stufe verboten. Gilt fuer den ganzen Baum, auch fuer das normale ROM
	git -C "$m" apply -R --check "$p" 2>/dev/null || git -C "$m" apply "$p"
else
	rm -rf "$g"; ! git -C "$m" apply -R --check "$p" 2>/dev/null || git -C "$m" apply -R "$p"
fi
# WLAN ohne HAL: nach dem Hotspot wieder an, Hotspot auch auf 5 GHz und neben dem WLAN. Aendert nur Wege ohne HAL, das normale ROM bleibt gleich.
# audio: ein Mikrofon fuer mehrere Apps zugleich. Gilt fuer den ganzen Baum
# sensors: Schrittzaehler, SX9325 als eigener Sensor, Lichtwert fuer das Display. Gilt fuer den ganzen Baum, wirkt nur mit sensors.conf
# usb, lineage: Zubehoermodus ueber aoad statt ueber den Kernel. Gilt fuer den ganzen Baum, wirkt nur mit ro.usb.userspace.aoa.enabled
# bluetooth: Telefonie ueber Headsets, der Ton geht durch die CPU. Gilt fuer den ganzen Baum, wirkt nur mit den Schaltern in vendor.prop
# hostapd: Hotspot auch auf 40, 48, 153 und 161 mit voller Breite, gilt fuer den ganzen Baum. Es fehlt nur, was nach dem letzten kommt, der rueckwaerts passt
# mesa: meldet GPU-Haenger, sonst sperrt der eingebaute Browser WebGL. Dazu Geometrie- und Tessellations-Shader (OpenGL ES 3.2, AEP)
# updater: meldet auch das erste Update, das die Suche im Hintergrund findet. Gilt fuer den ganzen Baum
for x in audio:hardware/mainline/common sensors:hardware/mainline/common usb:hardware/mainline/common lineage:vendor/lineage bluetooth:hardware/interfaces wifi:packages/modules/Wifi hostapd:external/wpa_supplicant_8 mesa:external/mesa updater:packages/apps/Updater; do
	m=$baum/${x#*:}; fehlt=
	for p in "$hier/quellen/${x%%:*}"/*.patch; do if git -C "$m" apply -R --check "$p" 2>/dev/null; then fehlt=; else fehlt="$fehlt ${p##*/}"; fi; done
	for p in $fehlt; do git -C "$m" apply "$hier/quellen/${x%%:*}/$p" || exit 1; done
done
# Schluesselspeicher im TEE, ebenso vom eigenen Tablet
g=$baum/vendor/xiaomi/yunluo_geschlossen/tee; q=${TEE:-$neben/yunluo-tee/geschlossen/tee}
if grep -qx 'YUNLUO_TEE := true' "$hier/geraet/schalter.mk"; then
	(cd "$q" && sha256sum --quiet -c SHA256) || { echo "TEE: Dateien fehlen oder sind veraendert: $q"; exit 1; }
	for f in isee isee-rpmb; do [ -f "$ziel/module/$f.ko" ] || { echo "TEE: Modul fehlt: $f.ko, vorher treiber/bauen.sh $aus LLVM=1"; exit 1; }; done
	mkdir -p "$g"; ! git -C "$g" rev-parse --show-toplevel >/dev/null 2>&1 || { echo "TEE: $g liegt in einem Repository"; exit 1; }
	rsync -rlp --checksum --delete "$q/" "$g/"
else
	rm -rf "$g"
fi
# Vulkan. Ohne Schalter kein Ordner: Soong braeuchte sonst die Bibliothek
if grep -qx 'YUNLUO_VULKAN := true' "$hier/geraet/schalter.mk"; then
	v=${VULKAN:-$neben/yunluo-vulkan/ausgabe/vulkan.panfrost.so}
	[ -f "$v" ] || { echo "Vulkan: Bibliothek fehlt: $v"; exit 1; }
	# Nur Geaendertes ersetzen, eine neue Zeit an Android.bp loest eine Soong-Analyse aus
	rsync -rp --checksum --delete --exclude=/vulkan.panfrost.so --exclude=/mesa "$hier/vulkan/" "$ziel/vulkan/"
	rsync -Lp --checksum "$v" "$ziel/vulkan/vulkan.panfrost.so"
else
	rm -rf "$ziel/vulkan"
fi
ls "$ziel/module" | wc -l
