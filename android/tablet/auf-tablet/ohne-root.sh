# SPDX-License-Identifier: GPL-2.0-only
# ohne-root.sh: Pruefung der Alltagsversion als normale adb-Shell, nur lesend, rund 20 s. Aufruf ueber pruefen.sh ohne-root
# Die Seriennummer wird nie gezeigt, nur ob sie da ist. Kernelmeldungen sieht die Shell hier nicht, die stehen im kernellog (log-holen.py)
s=0; soll() { if [ "$2" = "$3" ]; then echo "gut    $1: $2"; else echo "FEHLER $1: $2 (soll $3)"; s=1; fi; }
ja() { n=$1; shift; if "$@" >/dev/null 2>&1; then echo "gut    $n"; else echo "FEHLER $n"; s=1; fi; }
nein() { n=$1; shift; if "$@" >/dev/null 2>&1; then echo "FEHLER $n"; s=1; else echo "gut    $n"; fi; }
D=$(mktemp -d /data/local/tmp/p.XXXXXX); trap 'rm -rf $D' EXIT; logcat -d >$D/log 2>/dev/null
echo "Kernel $(uname -r), Android $(getprop ro.build.version.release), laeuft seit $(cut -d. -f1 /proc/uptime) s"
echo "== Zugaenge"
soll "Bauart" "$(getprop ro.build.type)" userdebug
soll "ro.debuggable, ro.secure, ro.adb.secure" "$(getprop ro.debuggable)$(getprop ro.secure)$(getprop ro.adb.secure)" 011
soll "Benutzer der Shell" "$(id -u)" 2000
soll "SELinux" "$(getenforce)" Enforcing
nein "SELinux laesst sich nicht abschalten" setenforce 0
nein "kein Wechsel zu root" su 0 id
nein "Kernel-Log fuer die Shell zu" dmesg
nein "kein debugfs" grep -qw debugfs /proc/filesystems
nein "kein /dev/mem" ls /dev/mem
soll "Dienste mit offenen Zugaengen" "$(getprop | grep -cE 'init.svc.yunluo-(logcat|usb|adbroot)')" 0
nein "Kernel laedt keine Testhilfen" grep -qE '^yunluo_wecker ' /proc/modules
for p in v4l2-ctl media-ctl h264_request_test; do nein "kein $p" which $p; done
echo "== Eigenschaften"
n=$(getprop ro.serialno); ja "Seriennummer vom Bootloader" [ ${#n} -ge 8 -a "$n" != yunluo-mainline ]
soll "Start fertig" "$(getprop sys.boot_completed)" 1
case $(getprop ro.boot.slot_suffix) in _[ab]) echo "gut    Slot vom Bootloader: $(getprop ro.boot.slot_suffix)" ;; *) echo "FEHLER Slot unbekannt"; s=1 ;; esac
# Den Zustand von Diensten des Herstellers sieht die Shell der Alltagsversion nicht, den laufenden Dienst schon
soll "Dienst fuer Updates" "$(getprop init.svc.update_engine)" running
ja "Dienst fuer den Slot" sh -c 'service check android.hardware.boot.IBootControl/default | grep -q ": found"'
soll "Daten verschluesselt" "$(getprop ro.crypto.state) $(getprop ro.crypto.type)" "encrypted file"
soll "Metadaten verschluesselt (/data auf dem Device Mapper)" "$(grep -qE '^/dev/block/(dm-[0-9]+|mapper/userdata) /data f2fs ' /proc/self/mounts && echo ja)" ja
soll "Fehlstartzaehler zurueckgesetzt (yunluo-slotgut lief)" "$(getprop init.svc.yunluo-slotgut)" stopped
echo "== Hardware"
soll "Kameras" "$(dumpsys media.camera | sed -n 's/^Number of camera devices: //p')" 2
soll "Videodecoder c2.ffmpeg" "$(dumpsys media.player | grep -oE 'Decoder "c2.ffmpeg.(h264|hevc|vp9)' | sort -u | wc -l)" 3
soll "Automatische Helligkeit" "$(dumpsys display 2>&1 | grep -o 'mAutoBrightnessAvailable= *[a-z]*' | sed 's/.*= *//' | sort -u)" true
soll "Beschleunigung und Licht" "$(dumpsys sensorservice | grep -oE 'android.sensor.(accelerometer|light)\(' | sort -u | wc -l)" 2
soll "Bild 1200x2000" "$(wm size | sed -n 's/^Physical size: //p')" 1200x2000
ja "GPU mit Mesa" sh -c 'dumpsys SurfaceFlinger | grep -qE "^GLES: .*Mali"'
ja "Tonkarte" ls /dev/snd/pcmC0D0p
ja "Touch" sh -c 'dumpsys input | grep -qi nt36523'
ja "WLAN eingeschaltet" sh -c 'cmd wifi status | grep -q "Wifi is enabled"'
ja "WLAN mit Netz" sh -c 'cmd wifi status | grep -q "Wifi is connected"'
ja "Bluetooth" sh -c 'dumpsys bluetooth_manager | grep -qE "^ *State: +ON"'
soll "Akku vorhanden" "$(dumpsys battery | sed -n 's/^ *present: //p')" true
dumpsys battery | grep -E 'level|status|temperature' | tr -s ' \n' ' '; echo
echo "== Fehler seit dem Start"
# Verbote der adb-Shell selbst zaehlen nicht
grep 'avc: *denied' $D/log | grep -v 'scontext=u:r:shell:s0' | sed 's/.*avc: *//; s/pid=[0-9]* //; s/ino=[0-9]* //' | sort | uniq -c | sort -rn | head -n 15 >$D/avc
soll "SELinux-Verbote" "$(wc -l <$D/avc)" 0; cat $D/avc
grep -E 'Fatal signal|FATAL EXCEPTION|ANR in ' $D/log | sort -u >$D/abst
soll "Abstuerze" "$(wc -l <$D/abst)" 0; cut -c1-200 $D/abst | head -n 8
getprop | grep 'init.svc\.' | grep -E 'restarting' | sed 's/^/FEHLER Dienst startet staendig neu: /' | tee $D/neu; [ ! -s $D/neu ] || s=1
[ $s = 0 ] && echo BESTANDEN || echo FEHLER
