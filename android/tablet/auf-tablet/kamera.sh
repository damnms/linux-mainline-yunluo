# SPDX-License-Identifier: GPL-2.0-only
# kamera.sh: sechsmal ausloesen und Kamera wechseln, Abstuerze und Haenger melden
T=$(ls /data/tombstones | wc -l); H=$(pidof android.hardware.camera.provider-V1-libcamera-service); V=$(ls /data/media/0/DCIM/Camera | wc -l)
logcat -c; settings put system screen_off_timeout 1800000; input keyevent 224; wm dismiss-keyguard; am force-stop org.lineageos.aperture; am start -a android.media.action.STILL_IMAGE_CAMERA -p org.lineageos.aperture >/dev/null; sleep 3
# Mitte des Wechselknopfs, haengt von Lage und Navigationsleiste ab
W=$(uiautomator dump /data/local/tmp/u.xml >/dev/null 2>&1; tr '>' '\n' </data/local/tmp/u.xml | sed -n '/flipCameraButton/s/.*bounds="\[\([0-9]*\),\([0-9]*\)\]\[\([0-9]*\),\([0-9]*\)\]".*/\1 \2 \3 \4/p' | { read a b c d; echo $(((a + c) / 2)) $(((b + d) / 2)); })
for i in 1 2 3 4 5 6; do input keyevent 27; sleep 2; input tap $W; sleep 2; done
echo "HAL vorher $H nachher $(pidof android.hardware.camera.provider-V1-libcamera-service), Abstuerze neu $(($(ls /data/tombstones | wc -l) - T)), Fotos neu $(($(ls /data/media/0/DCIM/Camera | wc -l) - V))"
logcat -d | grep -E "waitUntilDrained|FATAL|Scudo|onGraphError|disconnect: Disconn|CameraService::connect" | cut -c7-150
echo "Dateien offen: $(ls /proc/$(pidof android.hardware.camera.provider-V1-libcamera-service)/fd | wc -l)"
settings put system screen_off_timeout 60000; input keyevent 3; input keyevent 223
