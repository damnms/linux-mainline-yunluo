# SPDX-License-Identifier: GPL-2.0-only
# schlaf.sh SEK: Bild aus, USB darf schlafen, RTC weckt nach SEK, danach wach bleiben. Bericht: /data/local/tmp/schlaf.txt
R=/sys/class/rtc/rtc0; S=/sys/power/suspend_stats; U=/sys/devices/platform/soc/11200000.usb/musb-hdrc.4.auto/power/wakeup; exec >/data/local/tmp/schlaf.txt 2>&1
# Laufzeit minus monotone Uhr in ms: waechst, waehrend der Kernel im Schlaf seine Uhr anhaelt. Die Shell rechnet mit 32 Bit, deshalb Nanosekunden als Text kuerzen
uhr() { local u=$(cut -d' ' -f1 /proc/uptime) m=$(grep -m1 'now at' /proc/timer_list | tr -dc 0-9); echo $((${u%.*}${u#*.}0 - ${m%??????})); }
# Wachsperre, bis der Wecker steht: schlaeft das Tablet dazwischen ein, klingelt er zu spaet
# Beim Laden haelt die Ladeueberwachung das Tablet wach, deshalb ruht das Laden so lange
B=/sys/class/power_supply/yunluo-battery/charge_behaviour; b=$(sed "s/.*\[\(.*\)\].*/\1/" $B); echo inhibit-charge >$B
echo schlaftest >/sys/power/wake_lock; input keyevent SLEEP; sleep 4; ok=$(cat $S/success) fehl=$(cat $S/fail)
echo 0 >$R/wakealarm; echo +$1 >$R/wakealarm; z=$(cat $R/wakealarm); a=$(uhr); echo "Beginn $(date +%T)"; dmesg -C; echo disabled >$U; t=$(cut -d. -f1 /proc/uptime); echo schlaftest >/sys/power/wake_unlock
# kurz pollen: nach dem Wecken bleiben nur rund 100 ms, bis Android wieder einschlaeft. Die Uhr der RTC nehmen, die Systemuhr geht bis zu 1 s nach
while [ $(cat $R/since_epoch) -lt $z ]; do sleep 0.02; done
# Zaehler zuerst lesen: die eigene Wachsperre bricht den Einschlafversuch ab, der gerade laeuft
n=$(cat $S/success) f=$(cat $S/fail)
echo schlaftest >/sys/power/wake_lock; echo enabled >$U; echo $b >$B
echo "Ende $(date +%T) Schlaf $((n - ok)) abgebrochen $((f - fehl)) $(cat $S/last_failed_dev)"
echo "Uhr angehalten $(($(uhr) - a)) ms in $(($(cut -d. -f1 /proc/uptime) - t)) s"
sleep 1; dmesg | grep -vE 'avc|audit' | grep -E 'PM: suspend e|wakeup host|musb|rtc|WARN|BUG' >/data/local/tmp/schlaf-dmesg.txt; echo schlaftest >/sys/power/wake_unlock
