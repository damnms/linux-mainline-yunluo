# SPDX-License-Identifier: GPL-2.0-only
# Am Tablet als root: usb_f_ton in den USB-Geraeteteil haengen (an) oder wieder heraus (aus). Trennt USB kurz.
G=/config/usb_gadget/g1; cd $G
case $1 in
an) lsmod | grep -q usb_f_ton || insmod /data/local/tmp/usb_f_ton.ko; U=$(cat UDC); [ -n "$U" ] || U=musb-hdrc.4.auto; echo none >UDC 2>/dev/null || echo "" >UDC; mkdir functions/ton.0; ln -s functions/ton.0 configs/b.1/ton; sleep 1; echo $U >UDC;;
aus) U=musb-hdrc.4.auto; echo none >UDC 2>/dev/null || echo "" >UDC; rm configs/b.1/ton; rmdir functions/ton.0; sleep 1; echo $U >UDC; rmmod usb_f_ton;;
esac
sleep 3; cat UDC /sys/class/udc/*/state; ls configs/b.1; dmesg | grep -iE 'fton|usb_f_ton|gadget' | tail -8
