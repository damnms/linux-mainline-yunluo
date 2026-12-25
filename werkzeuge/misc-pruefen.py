#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""misc-pruefen.py DATEI: prueft an einem Abbild von misc, ob der Zaehler der Fehlstarts (android/vorstufe/vorlauf) bei 1 MiB Platz hat.
Belegt sind nur die ersten 64 KiB:
  0 bis 6 KiB     Bootloader: Nachricht an Recovery, bei 2 KiB der A/B-Zustand mit 32 Bytes. Preloader und LK lesen und schreiben sonst nichts
  bis 64 KiB      Android: bootable/recovery/bootloader_message/include/bootloader_message/bootloader_message_core.h
Alles dahinter muss leer sein, ausser dem Zaehler selbst. Gibt nur Stellen aus, keinen Inhalt."""
import re, sys, zlib
GRENZE, ZAEHLER, SEKTOR = 64 << 10, 1 << 20, 512
d = open(sys.argv[1], 'rb').read(); fehler = []
ab = d[2048:2080]
if ab[4:8] != b'BCAB' or zlib.crc32(ab[:28]) != int.from_bytes(ab[28:32], 'little'): fehler.append('A/B-Zustand bei 2 KiB unbekannt oder kaputt')
if len(d) < ZAEHLER + SEKTOR: fehler.append(f'misc hat nur {len(d)} Bytes')
z = d[ZAEHLER:ZAEHLER + SEKTOR]
if z.strip(b'\0') and not re.fullmatch(rb'yunluo \d+\n\0*', z): fehler.append('der Platz des Zaehlers ist belegt')
fremd = [i for i in range(GRENZE, len(d), SEKTOR) if i != ZAEHLER and any(d[i:i + SEKTOR])]
if fremd: fehler.append(f'{len(fremd)} Sektoren hinter 64 KiB sind belegt, der erste bei {fremd[0]:#x}')
if fehler: sys.exit('misc: ' + '; '.join(fehler))
print(f"misc: {len(d)} Bytes, A/B-Zustand gueltig, hinter 64 KiB leer, Zaehler {'steht' if any(z) else 'noch nicht angelegt'}")
