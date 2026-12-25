# SPDX-License-Identifier: GPL-2.0-only
# gesamt.sh: Ueberblick ueber das laufende System
echo "== Dienste"; getprop | grep -E "init.svc\." | grep -vE "running|stopped" ; ls /data/tombstones | wc -l; dumpsys -l | wc -l
echo "== WLAN/BT"; dumpsys wifi | grep -oE "Supplicant state: [A-Z]+" | head -1; curl -s -o /dev/null -w "Netz %{http_code}\n" -m 8 http://connectivitycheck.gstatic.com/generate_204; dumpsys bluetooth_manager | grep -E "^  (enabled|state)"
echo "== Ton"; cat /proc/asound/cards; echo "== GPU"; dumpsys SurfaceFlinger | grep -m1 GLES; echo "== Akku"; dumpsys battery | grep -E "level|status|temperature|powered: true"
echo "== Speicher"; df -h /data /metadata | tail -2; echo 3 >/proc/sys/vm/drop_caches; dd if=/dev/block/sda70 of=/dev/null bs=4M count=100 2>&1 | tail -1
echo "== Touch/Sensoren"; dumpsys input | grep -E "^ +[0-9-]+: " | head -8; echo "== RAM"; free -m | sed -n 2p; for z in /sys/class/thermal/thermal_zone*; do echo -n "$(cat $z/type)=$(cat $z/temp) "; done; echo
echo "== Slot"; getprop ro.boot.slot_suffix
echo "== Kernel"; dmesg | grep -iE "BUG|Oops|Call trace|WARNING:|I/O error|iommu.*fault|ufshcd.*err|f2fs.*(err|warn|corrupt)" | head; uptime; getenforce
input keyevent 223
