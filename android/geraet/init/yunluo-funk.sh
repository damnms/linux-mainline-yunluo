#!/vendor/bin/sh
# SPDX-License-Identifier: Apache-2.0
# WLAN und Bluetooth einschalten: Treiber laden, Firmware in die Funkeinheit, wlan0 und hci0 anlegen.
# Laeuft nach /data: die Kalibrierung dieses Geraets liegt in /data/vendor/firmware (android/funkdaten.sh).
M=/vendor/lib/modules
sag() { echo "yunluo-funk: $*" >/dev/kmsg; }
ende() { sag "ABBRUCH: $*"; exit 1; }
lade() { for m; do [ -d "/sys/module/$(echo "$m" | tr - _)" ] || insmod "$M/$m.ko" 2>/dev/kmsg || ende "Modul $m"; done; }
# Das Startbild waehlt den Treibersatz: nur einer der beiden Knoten ist eingeschaltet (bau/android-start.sh ... funk-offen)
offen() {
	# Fuer Pakete, die nicht die Hardware verschluesselt
	lade ccm libarc4
	lade rfkill mtk-connsys ecc kpp ecdh_generic bluetooth btmtk serial_mctrl_gpio 8250_base 8250 8250_fsl 8250_of hci_uart btmtkuart
	lade mac80211 mt76 mt76-connac-lib mt7615-common mt7615e
	i=0; while [ $i -lt 100 ] && { [ ! -d /sys/class/net/wlan0 ] || [ ! -d /sys/class/bluetooth/hci0 ]; }; do sleep 0.1; i=$((i + 1)); done
}
fertig() {
	for n in net/wlan0 bluetooth/hci0; do [ -d /sys/class/$n ] || ende "${n#*/} fehlt"; done
	sag "fertig: $(ls /sys/class/net | grep -c wlan0) wlan0, $(ls /sys/class/bluetooth | grep -c hci0) hci0"; exit 0
}
schritt() { z=$(connsys "$@"); r=$?; sag "$* ergibt $r: $(echo $z)"; [ $r = 0 ] || ende "connsys $*"; }

for f in "WIFI 2050" "BT_Addr 440"; do
	[ "$(stat -c %s "/data/vendor/firmware/${f% *}" 2>/dev/null)" = "${f#* }" ] || ende "/data/vendor/firmware/${f% *} fehlt"
done
mkdir -p /dev/yunluo-funk && cp /data/vendor/firmware/WIFI /data/vendor/firmware/BT_Addr /dev/yunluo-funk/ || ende "Kopie nach /dev/yunluo-funk"
[ ! -d /sys/bus/platform/devices/18002000.connectivity ] || { offen; fertig; }
lade btif_drv connadp wmt_drv
schritt chip
schritt firmware
lade wmt_chrdev_wifi wlan_drv_gen4m_6789
schritt wlan an
lade ecc kpp ecdh_generic bluetooth hci_mtk_stp
echo 1 >/sys/module/hci_mtk_stp/parameters/enable || ende "hci0"
fertig
