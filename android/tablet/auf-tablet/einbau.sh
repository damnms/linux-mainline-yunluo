# SPDX-License-Identifier: GPL-2.0-only
# einbau.sh: Stand des geflashten Systems, ohne eingeblendete Dateien: Module, Codecs, Kamera, Zufall, Schlafzustaende, Lichtsensor
s=0; soll() { if [ "$2" = "$3" ]; then echo "gut    $1: $2"; else echo "FEHLER $1: $2 (soll $3)"; s=1; fi; }
echo "Kernel $(uname -v), Slot $(getprop ro.boot.slot_suffix), SELinux $(getenforce)"
soll "Einblendungen" "$(grep -c '/local/schnell/' /proc/self/mountinfo)" 0
soll "/data/local.prop" "$([ -e /data/local.prop ] && echo da || echo fehlt)" fehlt
soll "qemu.hw.mainkeys" "$(getprop qemu.hw.mainkeys)" 0
soll "Fehlende Module beim Start" "$(dmesg | grep -c 'yunluo-module: FEHLT')" 0
for m in $(sed -n 's/^lade \([a-z0-9_-]*\).*/\1/p; s/^for m in \(.*\); do lade .*/\1/p' /vendor/bin/yunluo-module.sh | tr - _); do grep -q "^$m " /proc/modules || { soll "Modul $m" fehlt geladen; }; done
soll "Kamera-Abstimmung" "$(ls /apex/com.android.hardware.camera.libcamera/etc/libcamera/ipa/simple/ | grep -cE '^(gc08a3|hi846).yaml$')" 2
soll "Kameras" "$(dumpsys media.camera | sed -n 's/^Number of camera devices: //p')" 2
soll "Videodecoder c2.ffmpeg" "$(dumpsys media.player | grep -oE 'Decoder "c2.ffmpeg.(h264|hevc|vp9)' | sort -u | wc -l)" 3
soll "Videoencoder c2.v4l2.avc" "$(dumpsys media.player | grep -c 'Encoder "c2.v4l2.avc.encoder"')" "$([ "$(getprop ro.vendor.v4l2_codec2.encoder.supported.h264)" = true ] && echo 1 || echo 0)"
soll "Videoencoder c2.v4l2.hevc" "$(dumpsys media.player | grep -c 'Encoder "c2.v4l2.hevc.encoder"')" "$([ "$(getprop ro.vendor.v4l2_codec2.encoder.supported.hevc)" = true ] && echo 1 || echo 0)"
soll "Widevine" "$(getprop init.svc.vendor.drm-widevine-hal-1-4)" "$(case $(getprop ro.boot.product.hardware.sku) in widevine*) ;; *) false ;; esac && [ -e /vendor/lib64/libwvhidl.so ] && echo running)"
soll "VP9 bis 4096x4096" "$(dumpsys media.player | sed -n '/Decoder "c2.ffmpeg.vp9/,/^Media type/p' | grep -c '2x2-4096x4096')" 1
soll "Zufallsgenerator" "$(cat /sys/class/misc/hw_random/rng_current) $([ -L /dev/hw_random ] && echo Symlink || echo Geraet)" "rng Geraet"
soll "prng_seeder" "$(getprop init.svc.prng_seeder)" running
soll "CPU-Schlafzustaende" "$(cat /sys/devices/system/cpu/cpu0/cpuidle/state*/name | tr '\n' ' ')" "WFI cpu-off-l cluster-off-l cluster-mcusys cluster-mem cluster-pll cluster-bus cluster-suspend "
echo "       CPU 0 clusteroff: $(cat /sys/devices/system/cpu/cpu0/cpuidle/state2/usage)-mal, abgelehnt $(cat /sys/devices/system/cpu/cpu0/cpuidle/state2/rejected)"
soll "Automatische Helligkeit" "$(dumpsys display 2>&1 | grep -o 'mAutoBrightnessAvailable= *[a-z]*' | sed 's/.*= *//' | sort -u)" true
soll "Faktor Lichtsensor" "$(cat /sys/bus/iio/devices/iio:device*/in_illuminance_calibscale | cut -d. -f1)" 6500
soll "Hotspot neben dem WLAN" "$(getprop wifi.concurrent.interface)" "$([ -d /sys/module/mt7615e ] && echo wlan1)"
soll "Kernel-Log nach /data" "$(getprop init.svc.yunluo-kernellog)" running
soll "Leerlauf-Zaehler des WLAN" "$(iptables -t raw -S idletimer_raw_PREROUTING | grep -c 'IDLETIMER.*send_nl_msg')" 1
soll "Kernelfehler" "$(dmesg | grep -cE 'BUG:|Oops|Call trace|cut here')" 0
[ $s = 0 ] && echo BESTANDEN || echo FEHLER
