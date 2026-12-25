#!/vendor/bin/sh
# SPDX-License-Identifier: Apache-2.0
# Treiber in fester Reihenfolge laden, wie licht, laden, bild 4, grafik und touch-start im Mini-Linux.
M=/vendor/lib/modules
sag() { echo "yunluo-module: $*" >/dev/kmsg; }
# In der Alltagsversion nur Fehler melden
if [ "$(getprop ro.build.type)" = user ]; then info() { :; }; else info() { sag "$@"; }; fi
lade() { m=$1; shift; insmod $M/$m.ko "$@" 2>/dev/kmsg || sag "FEHLT $m"; }
warte() { i=0; while [ ! -e "$1" ] && [ $i -lt 50 ]; do sleep 0.1; i=$((i + 1)); done; [ -e "$1" ] || sag "FEHLT $1"; }

# "kernellog": Kernel-Log nach /data, wenn die Vorstufe keine Karte mit der Partition kernellog gefunden hat
if [ "$1" = kernellog ]; then
	! grep -qsx PARTNAME=kernellog /sys/class/block/mmcblk*/uevent || exit 0
	exec /vendor/bin/yunluo-kmsglog /data/vendor/kernellog/log datei
fi

# "akku": gelernte Kapazitaet und geladene Menge nach dem Start zurueckgeben und bei Aenderung sichern
if [ "$1" = akku ]; then
	L=/sys/class/power_supply/yunluo-battery/learned; D=/data/vendor/akku/learned
	[ ! -s $D ] || cat $D >$L || sag "Akku: $(cat $D) abgelehnt"
	while alt=$(cat $D 2>/dev/null); sleep 1800; do
		neu=$(cat $L) && [ -n "$neu" ] && [ "$neu" != "$alt" ] || continue
		echo "$neu" >$D.neu && sync $D.neu && mv $D.neu $D
	done
fi

lade i2c-mt65xx
lade fixed

# Zuerst der Ladeschutz: der Bootloader laesst das Laden ohne Temperaturaufsicht an
lade mt6359-auxadc
# Fuehler auf der Platine: ohne diesen Treiber wartet der Akku-Waechter, und es laedt nichts
lade mt6577_auxadc
lade bq25890_charger
sleep 0.5
lade xiaomi-yunluo-battery charge_9v=1
A=/sys/class/power_supply/yunluo-battery
warte $A
echo auto >$A/charge_behaviour
info "Laden bis $(cat $A/charge_control_end_threshold) %, $(cat $A/charge_behaviour)"

# Temperatursensoren: ohne sie bremst nichts CPU und GPU
lade lvts_thermal
lade thermal-generic-adc

lade ktz8866
B=/sys/class/backlight/ktz8866-backlight
warte $B
# Lichtdienst und hwcomposer laufen als system und regeln die Helligkeit
for f in brightness bl_power; do chown system:system $B/$f; chmod 0664 $B/$f; done
lade mtk-smi
lade mtk_iommu
# larb0 und larb1 wach halten, bis mediatek-drm das Bild uebernimmt, sonst Zeichensalat
L="/sys/bus/platform/devices/14003000.smi/power/control /sys/bus/platform/devices/14004000.smi/power/control"
for l in $L; do echo on >$l; done
for m in cec drm_display_helper drm_dma_helper phy-mtk-mipi-dsi-drv; do lade $m; done
# power_off: Panel im Standby stromlos
lade panel-xiaomi-l83-nt36523 power_off=1
lade mediatek-drm
warte /sys/class/graphics/fb0
for l in $L; do echo auto >$l; done

lade gpu-sched
lade panfrost
warte /dev/dri/renderD128
# Videodecoder (H.264, HEVC, VP9), braucht mtk-smi und mtk_iommu
for m in videobuf2-common videobuf2-v4l2 videobuf2-memops videobuf2-dma-contig videobuf2-dma-sg v4l2-mem2mem v4l2-h264 v4l2-vp9 mtk-vdec-mt6789; do lade $m; done
# Kameras: Fokusmotor und Sensoren zuerst, dann der Empfaenger
for m in v4l2-cci dw9714 gc08a3 hi846 mt6789-camif; do lade $m; done
# Videoencoder (H.264). Nach Decoder und Kameras, damit deren Nummern bleiben; der Codec-Dienst sucht einmal beim Start in /dev/video0 bis 9
lade mtk-venc-mt6789
# Lautstaerke leiser, Huellenschalter
for m in matrix-keymap mt6779-keypad gpio_keys; do lade $m; done
# USB-Host: erst die Treiber fuer Geraete, dann der Umschalter fuer Kopfhoerer und der USB-C-Chip, der beide schaltet
for m in usb-storage snd-hwdep snd-usbmidi-lib snd-usb-audio fsa4480 wusb3801; do lade $m; done
# Vor dem Systemdienst: er fragt nl80211 nur einmal beim Start ab
lade rfkill
# Offene Funktreiber (yunluo-funk.sh) senden nur in einem Land, dessen Grenzen sie kennen. Es steht dort, wo auch MediaTeks Treiber es liest
land=; [ ! -d /sys/bus/platform/devices/18002000.connectivity ] || land=$(sed -n 's/^Country \([A-Z][A-Z]\).*/\1/p' /vendor/firmware/wifi.cfg)
lade cfg80211 ${land:+ieee80211_regdom=$land}
lade spi-mt65xx
lade novatek-nt36523
# Antippen zum Aufwecken schaltet der Power-HAL, er laeuft als system
f=/sys/devices/platform/soc/1100a000.spi/spi_master/spi0/spi0.0/power/wakeup
[ ! -e $f ] || chown system:system $f
# Lagesensor und Lichtsensor; der Sensor-HAL wartet auf beide (sensors.conf)
for m in kfifo_buf industrialio-triggered-buffer bma4xx rohm-bu27030; do lade $m; done
# Naeherungssensor an den Antennen. Der Treiber haelt ihn im Schlaf, bis jemand einen Wert liest; der Sensor-HAL laesst ihn aus
for m in sx_common sx9324; do lade $m; done
# Durch das Deckglas kommt nur ein kleiner Teil des Lichts. Faktor geschaetzt
for n in /sys/bus/iio/devices/iio:device*/in_illuminance_calibscale; do echo 6500 >$n; done
# TEE (Schluesselspeicher), nur mit Schalter "tee" im Startbild. Das Tor zum RPMB liest nur. Mit "tee-schreiben" oeffnet es
# die zwei Bloecke von Gatekeeper, gemessen am Tablet. Der Bootloader aendert keinen Datenblock, die uebrigen bleiben zu
if [ "$(getprop ro.boot.yunluo.tee)" = 1 ]; then
	w=; [ "$(getprop ro.boot.yunluo.rpmb)" != 1 ] || w="allow_write=1 write_first=14011 write_last=14012"
	lade isee-rpmb $w; lade isee
fi
# Der Thermal-Dienst stuerzt ab, wenn eine Zone aus seiner Datei fehlt, und Android wartet beim Start auf ihn.
# Er bekommt deshalb eine Fassung ohne die fehlenden Zonen; init.yunluo.rc nennt ihm den Ort
waerme() {
	[ -d /dev/yunluo-waerme ] || return # aeltere init.yunluo.rc, ihr Dienst liest /vendor/etc
	E=/vendor/etc/thermal_info_config.json; [ -s $E ] || return
	l=$(sed -n 's/.*{"Name": "\([^"]*\)".*/\1/p' $E); i=0
	while t=" $(echo $(cat /sys/class/thermal/thermal_zone*/type)) "; set --
		for n in $l; do case $t in *" $n "*) ;; *) set -- "$@" $n ;; esac; done
		[ $# -gt 0 ] && [ $i -lt 10 ]; do sleep 0.1; i=$((i + 1)); done
	[ $# = 0 ] || sag "FEHLT Waermezonen: $*"
	s=; for n; do s="$s/{\"Name\": \"$n\"/d;"; done
	sed "$s" $E | tr -d '\n' | sed 's/, *\]/ ]/g' >/dev/yunluo-waerme/config.json; chmod 0644 /dev/yunluo-waerme/config.json
}
waerme
# Ton: fest im Kernel, die Karte entsteht nach I2C und Festregler. Der Audio-HAL sucht sie nur beim Start
warte /dev/snd/controlC0
info "fertig, dri: $(ls /dev/dri | tr '\n' ' '), Ton: $(cat /proc/asound/cards | head -1)"
