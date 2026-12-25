# SPDX-License-Identifier: GPL-2.0-only
# aufnahme.sh back|front SEK: Video in 1080p aufnehmen, CPU-Last, Takt und hoechste Temperatur melden
F=${1:-back} s=${2:-32}; A=org.lineageos.aperture; P=/data/data/$A/shared_prefs/${A}_preferences.xml; f=/data/local/tmp/f.txt
input keyevent 224; wm dismiss-keyguard; settings put system screen_off_timeout 1800000; am force-stop $A
sed -i "s/\(last_camera_facing\">\)[a-z]*/\1$F/" $P; am start -a android.media.action.VIDEO_CAMERA -p $A >/dev/null; sleep 4
input keyevent 27; sleep 2; dumpsys media.camera | grep "      Dims"
last() { set -- $(head -1 /proc/stat); echo $(($2+$3+$4+$5+$6+$7+$8)) $(($5+$6)); }
a=$(last); i=0; while [ $i -lt $s ]; do sleep 1; i=$((i+1)); echo "$(cat /sys/devices/system/cpu/cpufreq/policy[06]/scaling_cur_freq | tr '\n' ' ') $(cat /sys/class/thermal/thermal_zone*/temp 2>/dev/null | sort -n | tail -1)"; done >$f; b=$(last)
input keyevent 27; sleep 2; echo "$a $b" | awk '{printf "%s: CPU %.0f %% von 8 Kernen, ","'$F'",100-100*($4-$2)/($3-$1)}'
awk '{a+=$1;b+=$2;if($3>m)m=$3}END{printf "Takt %d/%d MHz, hoechstens %.1f Grad\n",a/NR/1000,b/NR/1000,m/1000}' $f
input keyevent 3; settings put system screen_off_timeout 60000; input keyevent 223
