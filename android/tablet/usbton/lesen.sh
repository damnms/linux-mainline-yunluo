# SPDX-License-Identifier: GPL-2.0-only
# Am Tablet als root: liest alle 0,1 s 64 KB von einer zufaelligen Stelle, wie eine Musik-App, aber oefter. $1 = Sekunden
e=$(( $(date +%s) + $1 )); while [ $(date +%s) -lt $e ]; do dd if=/dev/block/by-name/super of=/dev/null bs=65536 count=1 skip=$((RANDOM * 2 % 60000)) 2>/dev/null; sleep 0.1; done
