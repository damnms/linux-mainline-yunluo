#!/vendor/bin/sh
# SPDX-License-Identifier: Apache-2.0
# yunluo-entwicklung.sh logcat|usb: Dienste der Entwicklungsversion, siehe init.yunluo.entwicklung.rc

# "logcat": Androids Log auf die Partition der Karte. Beim Start vom internen Speicher steht sie nicht unter by-name.
if [ "$1" = logcat ]; then
	for u in /sys/class/block/*/uevent; do
		grep -qx PARTNAME=logcat $u || continue
		u=${u%/uevent}; exec logcat -b all -v threadtime >/dev/block/${u##*/}
	done
	exit 0
fi

# "usb": Die Konsole der Vorstufe gibt den USB-Anschluss ab, sobald adb bereit ist. Nach 60 s ohne aktives Geraet bekommt sie ihn zurueck.
if [ "$1" = usb ]; then
	C=/config/usb_gadget; U=$(ls /sys/class/udc | head -n1)
	belegt() { [ -n "$(cat $C/*/UDC)" ]; }
	[ -z "$(cat $C/rettung/UDC)" ] || echo >$C/rettung/UDC
	# Androids USB-Dienst versucht es nur einmal; war der Anschluss da noch belegt, hier nachholen
	for i in 1 2 3 4 5; do
		sleep 2; ! belegt || break
		[ -z "$(ls $C/g1/configs/b.1 | grep '^f[0-9]')" ] || echo $U >$C/g1/UDC
	done
	n=0; while sleep 5; do
		if belegt; then n=0; elif [ $((n += 5)) -ge 60 ]; then echo $U >$C/rettung/UDC; n=0; fi
	done
fi
