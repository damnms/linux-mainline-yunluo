# SPDX-License-Identifier: GPL-2.0-only
# bildrate.sh [REGLER...]: Einstellungen, App-Liste und Statusleiste scrollen, ausgelassene Bilder aus gfxinfo, Takt der GPU. Ohne Angabe mit dem laufenden Regler
D=$(ls -d /sys/class/devfreq/*gpu); G=$(cat $D/governor); settings put system screen_off_timeout 1800000
input keyevent 224; sleep 1; wm dismiss-keyguard; sleep 1
wisch() { n=0; while [ $n -lt $1 ]; do input swipe 600 1600 600 400 120; input swipe 600 1600 600 400 120; input swipe 600 400 600 1600 120; n=$((n + 1)); done; }
aus() { dumpsys gfxinfo $2 | awk -v n="$1" '/^Total frames/{t=$4} /^Janky frames:/{j=$3} /^50th perc/{a=$3} /^90th perc/{b=$3} /^99th perc/{c=$3} /^50th gpu/{d=$4} /^90th gpu/{e=$4} /^99th gpu/{f=$4} /^Number Missed Vsync/{v=$4} END{printf "  %-13s %5d Bilder, %d ausgelassen (%.1f %%), Vsync verpasst %d, Bild %s/%s/%s, GPU %s/%s/%s (50/90/99 %%)\n",n,t,j,t?100*j/t:0,v,a,b,c,d,e,f}'; }
for g in ${*:-$G}; do echo $g >$D/governor; echo 0 >$D/trans_stat
	am force-stop com.android.settings; am start -W -a android.settings.SETTINGS >/dev/null 2>&1; sleep 1; dumpsys gfxinfo com.android.settings reset >/dev/null; wisch 6; echo "$g"; aus Einstellungen com.android.settings
	am start -W -a android.settings.MANAGE_ALL_APPLICATIONS_SETTINGS >/dev/null 2>&1; sleep 2; dumpsys gfxinfo com.android.settings reset >/dev/null; wisch 6; aus App-Liste com.android.settings
	dumpsys gfxinfo com.android.systemui reset >/dev/null; n=0; while [ $n -lt 6 ]; do input swipe 300 5 300 1500 250; sleep 0.6; input swipe 300 1500 300 100 250; sleep 0.6; n=$((n + 1)); done; aus Statusleiste com.android.systemui
	awk '/^\*?[ *]*[0-9]+:/{gsub(/[*:]/,""); s+=$NF; z[$1]=$NF} END{printf "  Takt:"; for(f in z) if(z[f]) printf " %d MHz %.0f %%",f/1000000,100*z[f]/s; print ""}' $D/trans_stat; done
echo $G >$D/governor; input keyevent 3; settings put system screen_off_timeout 60000; input keyevent 223
