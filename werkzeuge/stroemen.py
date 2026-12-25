#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""stroemen.py DATEI BEFEHL: Datei ueber das USB-Netz an BEFEHL auf dem Tablet schicken, z. B.
stroemen.py super.gz 'gunzip | dd of=/dev/mmcblk0p3 bs=4M'. Ohne DATEI ("-") nur BEFEHL ausfuehren.
Anders als bei senden.py muss die Datei nicht ins RAM passen, dafuer prueft BEFEHL selbst.
Endet mit dem Rueckgabewert von BEFEHL. Der PC braucht auf der USB-Verbindung die Adresse 172.16.42.2:
nmcli con add save no type ethernet ifname enx020000004202 con-name redmi-usb ipv4.method manual \\
  ipv4.addresses 172.16.42.2/24 ipv4.never-default yes ipv6.method disabled autoconnect no; nmcli con up redmi-usb"""
import re, socket, sys, time
datei, befehl = sys.argv[1:3]; tablet = '172.16.42.1'
k = socket.create_connection((tablet, 23), 5); k.settimeout(0.5)
def lies(s, muster=None):
    r = b''; ende = time.time() + s
    while time.time() < ende:
        try: d = k.recv(65536)
        except socket.timeout: continue
        if not d: sys.exit('Verbindung weg')
        r += d
        if muster and re.search(muster, r): return r
    if muster: sys.exit(f'keine Antwort: {r[-800:].decode(errors="replace")}')
    return r
lies(1); k.sendall(b'stty -echo\n'); lies(1)
ein = '' if datei == '-' else 'nc -l -p 5000 | '
k.sendall(f'{ein}sh -c \'{befehl}\' 2>&1; echo "RC=$?="\n'.encode())
if ein:
    time.sleep(1); d = socket.create_connection((tablet, 5000), 5); d.settimeout(60); t = time.time(); n = 0
    try:
        with open(datei, 'rb') as q:
            while b := q.read(1 << 20): d.sendall(b); n += len(b)
        d.shutdown(socket.SHUT_WR)
        print(f'{n} Bytes in {time.time() - t:.0f} s, {n / (time.time() - t) / 1e6:.0f} MB/s', flush=True)
    except OSError as f: print(f'abgebrochen nach {n} Bytes: {f}', flush=True)
r = lies(900, rb'RC=\d+=').decode(errors='replace').replace('\r', '')
print(r[:r.index('RC=')].strip()); sys.exit(int(re.search(r'RC=(\d+)=', r)[1]))
