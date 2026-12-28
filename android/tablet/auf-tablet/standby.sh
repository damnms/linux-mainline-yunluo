# SPDX-License-Identifier: GPL-2.0-only
# standby.sh [-w] [KURZ LANG PAARE]: Standby-Strom am Tablet, mit dem Grund fuer einen hohen Wert. Vorgabe 15 60 1. Aufruf vom PC: ../standby.sh
# -w: Der Watchdog laeuft im Schlaf weiter und startet ein haengendes Tablet nach 31 s neu, deshalb hoechstens 20 s Schlaf
# Ein Paar sind zwei Schlafphasen verschiedener Laenge. Ihre Differenz enthaelt weder Einschlafen noch Aufwachen.
# Das Kabel darf stecken: USB ist dafuer keine Weckquelle, der Lader ohne Eingang. Ob Android ohne Kabel von selbst schlafen bleibt, sagt das nicht, dafuer gibt es weckgrund.sh
# Laeuft als root auf dem Tablet, Ergebnis: /data/local/tmp/schlafmess.txt
w=; [ "$1" != -w ] || { w=1; shift; }
k=${1:-15}; l=${2:-60}; n=${3:-1}; [ -z "$w" ] || [ $l -le 20 ] || { echo 'mit -w hoechstens 20 s'; exit 1; }
W=/sys/module/mtk_wdt/parameters/im_schlaf_an; Y=/sys/module/yunluo_sleep/parameters/stages
o=/data/local/tmp/schlafmess; exec >$o.txt 2>&1
P=/sys/module/schlafmess/parameters; S=/sys/power/suspend_stats; R=/sys/class/rtc/rtc0
C=/sys/class/power_supply/bq25890-charger-0; B=/sys/class/power_supply/yunluo-battery; D=/data/local/tmp/dbg
U=$(echo /sys/devices/platform/soc/11200000.usb/musb-hdrc.*.auto/power/wakeup)
[ -d $P ] || insmod /data/local/tmp/schlafmess.ko || { echo ABBRUCH: Modul; echo FERTIG; exit 1; }
u0=$(cat $U 2>/dev/null); b0=$(sed 's/.*\[\(.*\)\].*/\1/' $B/charge_behaviour)
ende() { umount $D 2>/dev/null; echo ${u0:-enabled} >$U; echo 1 >$C/online; echo ${b0:-auto} >$B/charge_behaviour; echo mess >/sys/power/wake_unlock; echo 0 >$R/wakealarm; echo N >$W; echo FERTIG; }
trap ende EXIT
echo ${w:-0} >$W; echo mess >/sys/power/wake_lock; input keyevent 223; echo inhibit-charge >$B/charge_behaviour; echo 0 >$C/online; echo disabled >$U
mkdir -p $D; mount -t debugfs d $D; sleep 6
# Der Akku-Waechter liest denselben Zaehler: nur ein Wert zaehlt, den der naechste bestaetigt
q() { a1=x; for i1 in 1 2 3 4 5 6 7 8; do set -- $(cat $P/strom); [ $a1 = x ] || { d1=$((a1 - $2)); [ ${d1#-} -gt 50 ] || break; }; a1=$2; done; echo $2; }
zustaende() { for s in /sys/devices/system/cpu/cpu[07]/cpuidle/state*; do echo "${s#/sys/devices/system/cpu/} $(cat $s/name) aus=$(cat $s/disable) n=$(cat $s/usage) ab=$(cat $s/rejected) s2idle=$(cat $s/s2idle/usage 2>/dev/null)/$(cat $s/s2idle/time 2>/dev/null)us"; done; }
bild() { { awk 'NR>3 && $2!="0" {print "takt",$1,$2}' $D/clk/clk_summary | sort
	for r in /sys/class/regulator/regulator.*; do echo "regler $(cat $r/name) $(cat $r/state 2>/dev/null) $(cat $r/num_users)"; done | sort
	awk 'NF>=2 && $2~/^(on|off)/ {print "domaene",$1,$2}' $D/pm_genpd/pm_genpd_summary; } >$o-$1.txt; }
# Die Uhr CLOCK_MONOTONIC steht im Schlaf, /proc/uptime laeuft weiter
mono() { awk '/^now at/ {printf "%.3f", $3/1e9; exit}' /proc/timer_list; }
# schlaf NAME SEKUNDEN: setzt Q (Schritte zu 0,38147 mAs) und T (Sekunden)
schlaf() {
	bild $1; n0=$(cat $S/success); a=$(q); t0=$(cut -d" " -f1 /proc/uptime); w0=$(mono); echo 0 >$R/wakealarm; echo +$2 >$R/wakealarm; z=$(cat $R/wakealarm)
	echo mess >/sys/power/wake_unlock
	while [ $(cat $R/since_epoch) -lt $z ]; do sleep 0.05; done
	echo mess >/sys/power/wake_lock; e=$(q); T=$(awk -v a=$t0 '{printf "%.2f", $1-a}' /proc/uptime); w1=$(mono); Q=$((a - e)); m=$(($(cat $S/success) - n0))
	echo "$1: $(awk -v q=$Q -v t=$T 'BEGIN{printf "%.1f mA in %.1f s", q*0.38147/t, t}'), geschlafen $m-mal, Fehler $(cat $S/fail) $(cat $S/last_failed_dev | tr '\n' ' ')"
	awk -v n=$1 -v t=$T -v a=$w0 -v b=$w1 -v m=$m 'BEGIN{w=b-a; printf "%s: wach %.1f s von %.1f s%s\n", n, w, t, (m<1 || w>3+t/20) ? ", UNGUELTIG: zu lange wach" : ""}'
	[ $m = 1 ] || echo "$1: zuletzt geweckt durch$(grep "^ *$(cat /sys/power/pm_wakeup_irq 2>/dev/null):" /proc/interrupts | awk '{print " " $NF}')"
	for f in kurz danach runden; do sed "s/^/$1 $f /" $P/$f; done >$o-$1-spm.txt
	awk '$2=="runden" && $3=="timer" {t+=$4; v+=$6; n++} END{printf "  SPM: %d Runden, %.1f s, 26 MHz aus %.0f %%\n", n, t/32768, t?100*v/t:0}' $o-$1-spm.txt; sleep 3; }
echo "== $(uname -r) $(cat /proc/uptime | cut -d. -f1) s an, $(cat $B/voltage_now) uV, $(cat $B/temp) Zehntelgrad"
echo "== Befehlszeile $(tr ' ' '\n' </proc/cmdline | grep ignore_unused | tr '\n' ' ')"; echo "== Stufen: $(cat $Y), Watchdog im Schlaf: $(cat $W), Akku laut Waechter $(cat $B/current_now 2>/dev/null) uA"; zustaende
i=1; while [ $i -le $n ]; do schlaf k$i $k; q1=$Q; t1=$T; schlaf l$i $l
	echo "STANDBY $i: $(awk -v q=$((Q - q1)) -v t=$T -v u=$t1 'BEGIN{printf "%.1f mA", q*0.38147/(t-u)}')"; i=$((i + 1)); done
echo "== nach dem Schlaf"; zustaende; echo "== Sperrgruende der Firmware"; cat $P/sperren
echo "== PMIC anders als beim Hersteller im Schlaf"; cat $P/pmic
echo "== kurz vor dem Schlaf"; sed 's/^l1 kurz //;/^l1/d' $o-l1-spm.txt
echo "== Unterschiede k1 gegen l1"; diff $o-k1.txt $o-l1.txt | grep '^[<>]' | head -40
echo "== Weckquellen"; awk 'NR==1 || $4>0' $D/wakeup_sources | cut -c1-100 | head -20
