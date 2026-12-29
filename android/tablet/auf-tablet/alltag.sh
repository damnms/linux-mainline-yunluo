# SPDX-License-Identifier: GPL-2.0-only
# alltag.sh: WLAN und Bluetooth aus und ein, Einstellungen, Drehen, Ton (stumm), Laden, Installation von $1 (Aperture, danach wieder entfernt). Meldet je Punkt gut oder FEHLER
exec 2>/dev/null; s=0; soll() { if [ "$2" = "$3" ]; then echo "gut    $1: $2"; else echo "FEHLER $1: $2 (soll $3)"; s=1; fi; }
bis() { i=0; while [ "$(eval "$1")" != "$2" ] && [ $i -lt ${3:-20} ]; do sleep 1; i=$((i + 1)); done; eval "$1"; }
echo "SELinux $(getenforce)"; T=$(ls /data/tombstones | wc -l); logcat -c
wlan='dumpsys wifi | grep -oE "Supplicant state: [A-Z]+" | head -1 | cut -d" " -f3'
bt='dumpsys bluetooth_manager | sed -n "s/^  State: *//p" | head -1'
svc wifi disable; soll "WLAN aus" "$(bis 'cmd wifi status | head -1' 'Wifi is disabled' 10)" "Wifi is disabled"
svc wifi enable; soll "WLAN verbunden" "$(bis "$wlan" COMPLETED 30)" COMPLETED
# Vor dem Test kann es aus oder an sein, am Ende ist es wieder so
v=$(eval "$bt"); svc bluetooth enable; soll "Bluetooth ein" "$(bis "$bt" ON)" ON
svc bluetooth disable; soll "Bluetooth aus" "$(bis "$bt" OFF)" OFF
svc bluetooth enable; soll "Bluetooth wieder ein" "$(bis "$bt" ON)" ON
[ "$v" = ON ] || svc bluetooth disable
input keyevent 224; wm dismiss-keyguard; sleep 1
for e in SETTINGS WIFI_SETTINGS BLUETOOTH_SETTINGS DISPLAY_SETTINGS SOUND_SETTINGS INTERNAL_STORAGE_SETTINGS APPLICATION_SETTINGS SECURITY_SETTINGS DEVICE_INFO_SETTINGS DATE_SETTINGS LOCALE_SETTINGS; do
	am start -W -a android.settings.$e >/dev/null 2>&1; sleep 0.7
	[ -n "$(dumpsys activity activities | grep -m1 -E 'ResumedActivity.*com.android.settings')" ] || { echo "FEHLER Einstellungen $e"; s=1; }
done
am force-stop com.android.settings
a=$(settings get system accelerometer_rotation); settings put system accelerometer_rotation 0
dreh='dumpsys window displays | grep -oE "mCurrentRotation=[A-Z_0-9]+" | head -1'
settings put system user_rotation 1; soll "Drehen auf 90 Grad" "$(bis "$dreh" mCurrentRotation=ROTATION_90 5)" mCurrentRotation=ROTATION_90
settings put system user_rotation 0; soll "Drehen zurueck" "$(bis "$dreh" mCurrentRotation=ROTATION_0 5)" mCurrentRotation=ROTATION_0
settings put system accelerometer_rotation $a
# Ton: ein vorhandenes Video der Kamera (pruefen.sh video) mit Lautstaerke 0 abspielen, die Soundkarte muss laufen. Bluetooth ist dabei aus, sonst geht der Ton zu einem verbundenen Kopfhoerer
cmd bluetooth_manager disable >/dev/null; bis "$bt" OFF 10 >/dev/null; sleep 1
n=$(content query --uri content://media/external/video/media --projection _id:_data | sed -n 's/.*_id=\([0-9]*\), _data=/\1 /p' | while read i d; do [ ! -s "$d" ] || echo $i; done | tail -1)
am force-stop org.lineageos.glimpse; l=$(cmd media_session volume --stream 3 --get | sed -n 's/.*volume is \([0-9]*\) .*/\1/p'); cmd media_session volume --stream 3 --set 0 >/dev/null
am start -a android.intent.action.VIEW -d content://media/external/video/media/$n -t video/mp4 >/dev/null 2>&1
soll "Ton laeuft" "$(bis 'cat /proc/asound/card0/pcm*p/sub0/status | grep -c RUNNING | sed "s/[1-9]/ja/"' ja 8)" ja
input keyevent 3; [ -z "$l" ] || cmd media_session volume --stream 3 --set $l >/dev/null
[ "$v" != ON ] || cmd bluetooth_manager enable >/dev/null
soll "Laden ueber USB erkannt" "$(dumpsys battery | sed -n 's/.*USB powered: //p')" true
if [ -n "$1" ]; then
	soll "Installation" "$(pm install -r $1 2>&1 | tail -1)" Success; rm -f $1; pm uninstall org.lineageos.aperture >/dev/null
fi
soll "Abstuerze" "$(($(ls /data/tombstones | wc -l) - T)) $(logcat -d -b crash | grep -c FATAL)" "0 0"
input keyevent 223; [ $s = 0 ] && echo BESTANDEN || echo FEHLER
