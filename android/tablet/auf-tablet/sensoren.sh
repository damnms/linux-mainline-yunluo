# SPDX-License-Identifier: GPL-2.0-only
# sensoren.sh: Sensorliste, 5 s Lagesensor ueber die Bildschirmdrehung, Betrag, Abtastrate, Drehung, Helligkeit
alt=$(settings get system accelerometer_rotation); settings put system accelerometer_rotation 1
input keyevent WAKEUP; wm dismiss-keyguard; sleep 3
echo "== Liste"; dumpsys sensorservice | grep -E "^0x0000|^Total" | cut -c1-110
g=$(grep -l bma4xx /sys/bus/iio/devices/iio:device*/name); g=${g%/name}; l=$(grep -l bu27030 /sys/bus/iio/devices/iio:device*/name); l=${l%/name}
n() { awk '/mt-eint.*bma4xx/{for(i=2;i<=9;i++) s+=$i} END{print s+0}' /proc/interrupts; }
a=$(n); sleep 5; b=$(n); echo "== Lagesensor: $(((b - a) / 5)) Abtastungen/s, eingestellt $(cat $g/in_accel_sampling_frequency) Hz"
dumpsys sensorservice | grep -A50 "^bma4xx Accelerometer: last" | grep wall= | tail -5 | sed 's/.*) //; s/,//g' |
	awk '{printf "x %s y %s z %s Betrag %.2f m/s2\n",$1,$2,$3,sqrt($1*$1+$2*$2+$3*$3)}'
echo "== Drehung $(dumpsys window | grep -oE "mCurrentRotation=[A-Z_0-9]+|mRotation=[0-9]" | head -1), Licht $(cat $l/in_illuminance_input) lx"
settings put system accelerometer_rotation $alt; input keyevent 223
