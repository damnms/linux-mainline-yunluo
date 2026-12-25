# SPDX-License-Identifier: GPL-2.0-only
# anzeige.sh [ANZAHL]: Display aus und ein, waehrend Kernel-Meldungen CPU 0 belasten. Findet Interrupts, die CPU 0 festhalten
D=/data/local/tmp/anzeige.txt; dmesg -C
(dmesg -w | grep -E 'SPI transfer timed|vblank wait timed|panel unpowered|dsi.*(timeout|failed)' >$D) &
L=; for k in 1 2 3; do taskset 1 sh -c 'while :; do echo "Last auf CPU 0, Last auf CPU 0, Last auf CPU 0" >/dev/kmsg; done' & L="$L $!"; done
# Auch bei Abbruch keine Lastschleifen zuruecklassen
trap 'kill $L 2>/dev/null' EXIT; trap 'exit 1' HUP INT TERM
n=0; while [ $n -lt ${1:-20} ]; do input keyevent 224; sleep 0.9; input keyevent 223; sleep 0.9; n=$((n + 1)); done
kill $L; sleep 1; pkill -x dmesg; sleep 1
z() { grep -cE "$1" $D; }
echo "Display $(z 'panel unpowered')-mal aus, SPI-Fehler $(z 'SPI transfer'), verlorene Bildimpulse $(z vblank), DSI-Fehler $(z 'dsi.*(timeout|failed)')"
