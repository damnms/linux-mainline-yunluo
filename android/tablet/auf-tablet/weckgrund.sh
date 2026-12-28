# SPDX-License-Identifier: GPL-2.0-only
# weckgrund.sh [WECKER RUNDEN SEKUNDEN]: Bleibt Android ohne Kabel im Schlaf, und was weckt es? Vorgabe 20 9 600. Laeuft als root auf dem Tablet:
#   adb push weckgrund.sh /data/local/tmp/; adb shell "setsid nohup sh /data/local/tmp/weckgrund.sh </dev/null >/dev/null 2>&1 &"
# Danach das Kabel abziehen. Erst RUNDEN Mal ein Wecker nach WECKER Sekunden: Danach muss Android jedes Mal von selbst wieder einschlafen.
# Dann SEKUNDEN ohne Wecker, oder bis das Kabel wieder steckt. Ergebnis: /data/local/tmp/weckgrund.txt
# Den Weckgrund nennt der Kernel nur im Startbild mit "schlaf-melden" (bau/android-start.sh)
c=${1:-20}; n=${2:-9}; l=${3:-600}; O=/data/local/tmp; exec >$O/weckgrund.txt 2>&1; cd $O
C=/sys/class/power_supply/bq25890-charger-0; B=/sys/class/power_supply/yunluo-battery; S=/sys/power/suspend_stats/success; A=/sys/class/rtc/rtc0/wakealarm
quellen() { for w in /sys/class/wakeup/*; do echo "$(cat $w/name) aktiv=$(cat $w/active_count) ms=$(cat $w/total_time_ms)"; done | grep -v 'aktiv=0' | sort; }
# CLOCK_MONOTONIC steht im Schlaf, /proc/uptime laeuft weiter
mono() { awk '/^now at/{printf "%.1f", $3/1e9; exit}' /proc/timer_list; }
up() { cut -d' ' -f1 /proc/uptime; }
ab() { a=$(up); m=$(mono); q=$(cat $B/charge_now); s0=$(cat $S); quellen >weck1; cat /proc/interrupts >irq1; }
bis() { awk -v n="$1" -v a=$a -v e=$(up) -v m=$m -v w=$(mono) -v q=$q -v r=$(cat $B/charge_now) -v s=$(($(cat $S) - s0)) 'BEGIN{t=e-a; printf "== %s: %.0f s, %d-mal geschlafen, wach %.1f s (%.0f %%), %.1f mA\n", n, t, s, w-m, 100*(w-m)/t, (q-r)/1000*3600/t}'; }
kabel() { [ "$(cat $C/online)" = 1 ]; }
echo mess >/sys/power/wake_lock; i=0; while kabel && [ $i -lt 1800 ]; do sleep 1; i=$((i + 1)); done; kabel && { echo "Kabel nicht abgezogen"; echo FERTIG; exit 1; }
sleep 5; input keyevent 223; sleep 12; [ ! -e /sys/power/pm_debug_messages ] || echo 1 >/sys/power/pm_debug_messages
ab; echo mess >/sys/power/wake_unlock; i=1
# Beim Stellen wach bleiben: Android schlaeft sonst ein, bevor der Wecker gestellt ist
while [ $i -le $n ] && ! kabel; do
	z=$(cat $S); w0=$(mono); echo mess >/sys/power/wake_lock; echo 0 >$A; echo +$c >$A; ziel=$(cat $A); echo mess >/sys/power/wake_unlock; while [ "$(cat /sys/class/rtc/rtc0/since_epoch)" -lt "$ziel" ] && ! kabel; do sleep 0.2; done
	echo "Wecker $i: $(($(cat $S) - z))-mal geschlafen, wach $(awk -v a=$w0 -v b=$(mono) 'BEGIN{printf "%.1f", b-a}') s von $c, geweckt $(cat /sys/power/pm_wakeup_irq 2>/dev/null)"; i=$((i + 1)); done
bis "Wecker"; echo 0 >$A; ab; z=$(cat $S)
while ! kabel; do sleep 0.5; e=$(up); j=$(cat $S); [ $j = $z ] || { z=$j; echo "$e: geweckt $(cat /sys/power/pm_wakeup_irq 2>/dev/null)"; }; [ ${e%.*} -lt $((${a%.*} + l)) ] || break; done
bis "Ohne Wecker"; quellen >weck2; cat /proc/interrupts >irq2; echo "== Weckquellen"; diff weck1 weck2 | grep '^[+-]'; echo "== Interrupts mit Weckfunktion"; diff irq1 irq2 | grep '^+.*eint' | cut -c1-150; kabel && echo "Kabel wieder da"; echo FERTIG
