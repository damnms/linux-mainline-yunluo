# SPDX-License-Identifier: GPL-2.0-only
# spiel.sh ID SEK: Video in der Galerie abspielen, Bildschirm auf Minimum, Codec und Verluste melden
M=$(settings get system screen_brightness_mode); B=$(settings get system screen_brightness)
# 1 ohne Automatik ist der Rest eines abgebrochenen Laufs
[ "$M$B" != 01 ] || { M=1; B=102; }
hell() { settings put system screen_brightness $B; settings put system screen_brightness_mode $M; }; trap hell EXIT; trap 'exit 1' HUP INT TERM PIPE
settings put system screen_brightness_mode 0; settings put system screen_brightness 1
am force-stop org.lineageos.glimpse; input keyevent 224; sleep 1; wm dismiss-keyguard; sleep 1; logcat -c
i0=$(awk '/video-codec/{for(i=2;i<=9;i++)s+=$i}END{print s+0}' /proc/interrupts)
am start -a android.intent.action.VIEW -d content://media/external/video/media/$1 -t video/mp4 >/dev/null 2>&1; sleep $2
screencap -p /data/local/tmp/s.png; top -b -n1 -m 8 -q | head -8 | cut -c1-110; sleep 2
echo "Decoder-Interrupts: $(( $(awk '/video-codec/{for(i=2;i<=9;i++)s+=$i}END{print s+0}' /proc/interrupts) - i0 ))"
logcat -d | grep -iE "c2.ffmpeg|FFMPEG|HWACCEL|fallbackTo|Playback error|dropped|v4l2" | grep -vE "unknown component|createInterface|CCodecConfig|updater| at " | cut -c1-190 | tail -${3:-25}
dmesg | grep -E "vdec|iommu.*fault" | tail -3
input keyevent 3; input keyevent 223
