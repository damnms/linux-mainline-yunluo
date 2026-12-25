# SPDX-License-Identifier: GPL-2.0-only
# video.sh: 10 s Video aufnehmen, Last und Fehler melden
logcat -c; input keyevent 224; wm dismiss-keyguard; am start -a android.media.action.VIDEO_CAMERA -p org.lineageos.aperture >/dev/null; sleep 4; input keyevent 27; sleep 10; top -b -n 1 -m 8 -o %CPU,CMDLINE | tail -8; input keyevent 27; sleep 3; screencap -p /data/local/tmp/s1.png; ls -l /data/media/0/DCIM/Camera/*.mp4 | tail -1; input keyevent 3; sleep 1; input keyevent 223
logcat -d | grep -E " E | F " | grep -iE "record|codec|c2|muxer|audio|camera" | cut -c30-190 | sort | uniq -c | sort -rn | head -12
ls /proc/$(pidof android.hardware.camera.provider-V1-libcamera-service)/fd | wc -l
