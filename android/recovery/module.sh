# SPDX-License-Identifier: GPL-2.0-only
# module.sh: Treiber fuer das Recovery laden, noch vor dessen init und den SELinux-Regeln. Reihenfolge und Schalter wie yunluo-module.sh,
# aber nur Laden, Bild, Tasten, Touch und USB. Der interne Speicher ist schon da (android/vorstufe/intern).
B=/rettung/busybox; M=/yunluo/module; S=/sys/class
sag() { echo "<3>rettung: Recovery: $*"; }
lade() { m=$1; shift; $B insmod $M/$m.ko "$@" || sag "FEHLT $m"; }
warte() { i=0; while [ ! -e "$1" ] && [ $i -lt 50 ]; do $B sleep 0.1; i=$((i + 1)); done; [ -e "$1" ] || sag "FEHLT $1"; }
if [ -d $M ]; then
	lade i2c-mt65xx
	lade fixed
	# Ladeschutz: der Bootloader laesst das Laden ohne Temperaturaufsicht an
	lade mt6359-auxadc
	lade mt6577_auxadc
	lade bq25890_charger
	$B sleep 0.5
	lade xiaomi-yunluo-battery charge_9v=1
	warte $S/power_supply/yunluo-battery
	echo auto >$S/power_supply/yunluo-battery/charge_behaviour
	lade lvts_thermal
	lade thermal-generic-adc
	lade ktz8866
	warte $S/backlight/ktz8866-backlight
	lade mtk-smi
	lade mtk_iommu
	L="/sys/bus/platform/devices/14003000.smi/power/control /sys/bus/platform/devices/14004000.smi/power/control"
	for l in $L; do echo on >$l; done
	for m in cec drm_display_helper drm_dma_helper phy-mtk-mipi-dsi-drv; do lade $m; done
	lade panel-xiaomi-l83-nt36523 power_off=1
	lade mediatek-drm
	warte $S/graphics/fb0
	for l in $L; do echo auto >$l; done
	# Lauter und die Ein-Taste haengen am PMIC, ihr Treiber ist fest im Kernel
	for m in matrix-keymap mt6779-keypad; do lade $m; done
	for m in usb-storage fsa4480 wusb3801; do lade $m; done
	lade spi-mt65xx
	lade novatek-nt36523
	$B rm -r $M
fi
# Preloader beider Slots lesen, fuer die Pruefung im Installations-ZIP: Es kommt nicht an die Boot-LUNs, der Kernel lehnt Schreibbefehle
# dorthin ab (write_lun). Die beiden Laufwerke gibt es nur waehrend des Lesens. Vor dem Preloader stehen 4096 Bytes Kopf
for l in 0:a 1:b; do
	n=${l%:*}; D=/sys/bus/scsi/devices/0:0:0:$n
	echo "0 0 $n" >$S/scsi_host/host0/scan
	# Das Laufwerk ist erst nach seiner Anmeldung lesbar
	i=0; until d=$($B ls $D/block 2>/dev/null) && [ -n "$d" ] && $B rm -f /dev/pl && $B mknod -m 600 /dev/pl b $($B tr : ' ' <$D/block/$d/dev) && x=$($B head -c 3 /dev/pl 2>/dev/null) && [ -n "$x" ]; do
		[ $i -lt 30 ] || { x=; break; }; $B sleep 0.1; i=$((i + 1))
	done
	if [ "$x" = UFS ]; then $B blockdev --setro /dev/pl; $B dd if=/dev/pl of=/yunluo/preloader_raw_${l#*:} bs=4096 skip=1 2>/dev/null; else sag "Preloader ${l#*:} nicht gelesen"; fi
	$B rm -f /dev/pl; [ ! -e $D ] || echo 1 >$D/delete
done
# Der Name des USB-Controllers haengt von der Reihenfolge der Treiber ab
u=$($B ls $S/udc | $B head -n1); [ -n "$u" ] || sag "kein USB"
printf 'on init\n    setprop sys.usb.controller "%s"\n' "$u" >/system/etc/init/yunluo-usb.rc
exit 0
