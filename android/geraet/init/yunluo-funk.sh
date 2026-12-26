#!/vendor/bin/sh
# SPDX-License-Identifier: Apache-2.0
# WLAN und Bluetooth einschalten: Treiber laden, Firmware in die Funkeinheit, wlan0 und hci0 anlegen.
# yunluo-funk.sh kopieren: vorher WLAN-Kalibrierung und Bluetooth-Adresse dieses Geraets nach /dev/yunluo-funk legen, darauf zeigt
# /vendor/firmware. Der Kernel darf sie sonst nirgends lesen. Sie stehen in nvdata, das init dafuer kurz nur lesend einbindet:
# So ueberstehen sie einen Werksreset. Ohne internen Speicher liegen sie in /data/vendor/firmware (android/funkdaten.sh).
M=/vendor/lib/modules
sag() { echo "<${stufe:-6}>yunluo-funk: $*" >/dev/kmsg; }
ende() { stufe=3; sag "ABBRUCH: $*"; exit 1; }
lade() { for m; do [ -d "/sys/module/$(echo "$m" | tr - _)" ] || insmod "$M/$m.ko" 2>/dev/kmsg || ende "Modul $m"; done; }
# Das Startbild waehlt den Treibersatz: nur einer der beiden Knoten ist eingeschaltet (bau/android-start.sh ... funk-offen)
offen() {
	# Fuer Pakete, die nicht die Hardware verschluesselt
	lade ccm libarc4
	lade rfkill mtk-connsys ecc kpp ecdh_generic bluetooth btmtk serial_mctrl_gpio 8250_base 8250 8250_fsl 8250_of hci_uart btmtkuart
	lade mac80211 mt76 mt76-connac-lib mt7615-common mt7615e
	i=0; while [ $i -lt 100 ] && { [ ! -d /sys/class/net/wlan0 ] || [ ! -d /sys/class/bluetooth/hci0 ]; }; do sleep 0.1; i=$((i + 1)); done
	# Zweite Schnittstelle fuer den Hotspot neben dem WLAN. Die Adressen des Treibers braucht Wi-Fi Direct, deshalb bei jedem Start eine zufaellige
	[ -d /sys/class/net/wlan1 ] || { set -- $(od -An -N5 -tx1 /dev/urandom); iw "phy#$(cat /sys/class/net/wlan0/phy80211/index)" interface add wlan1 type station addr "02:$1:$2:$3:$4:$5" 2>/dev/kmsg; }
	if [ -d /sys/class/net/wlan1 ]; then setprop vendor.yunluo.hotspot wlan1; else sag "wlan1 fehlt, der Hotspot trennt das WLAN"; fi
}
fertig() {
	for n in net/wlan0 bluetooth/hci0; do [ -d /sys/class/$n ] || ende "${n#*/} fehlt"; done
	sag "fertig: $(ls /sys/class/net | grep -c wlan0) wlan0, $(ls /sys/class/bluetooth | grep -c hci0) hci0"; exit 0
}
schritt() { z=$(connsys "$@"); r=$?; sag "$* ergibt $r: $(echo $z)"; [ $r = 0 ] || ende "connsys $*"; }

Z=/dev/yunluo-funk
da() { [ "$(stat -c %s "$1/WIFI" 2>/dev/null) $(stat -c %s "$1/BT_Addr" 2>/dev/null)" = "2050 440" ]; }
hole() { da "$1" && cp "$1/WIFI" "$1/BT_Addr" $Z/ && da $Z; }
if [ "$1" = kopieren ]; then hole /mnt/vendor/nvdata/APCFG/APRDEB || sag "keine Funkdaten in nvdata"; exit 0; fi
da $Z || hole /data/vendor/firmware || ende "Kalibrierung und Bluetooth-Adresse fehlen"
[ ! -d /sys/bus/platform/devices/18002000.connectivity ] || { offen; fertig; }
lade btif_drv connadp wmt_drv
schritt chip
schritt firmware
lade wmt_chrdev_wifi wlan_drv_gen4m_6789
schritt wlan an
lade ecc kpp ecdh_generic bluetooth hci_mtk_stp
echo 1 >/sys/module/hci_mtk_stp/parameters/enable || ende "hci0"
fertig
