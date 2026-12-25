#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""auswerten.py ERGEBNIS [VERGLEICH]: erklaert schlafmess.txt: welche PLLs, Domaenen und Anforderer kurz vor dem Schlaf an sind.
Mit zweiter Datei nur die Unterschiede, z. B. ein niedriger gegen einen hohen Lauf."""
import re, sys
PLL = 'armpll_ll armpll_bl0 ccipll mfgpll univpll apll1 apll2 mainpll msdcpll mmpll tvdpll mpll npupll usbpll'.split()
DOM = {0: 'md', 1: 'conn'}
ANF = {'src_req_sta_0': [('modem', 0xfff), ('conn', 0x3f << 12), ('nfc', 7 << 18), ('disp', 0xf << 26)],
       'src_req_sta_1': [('scp', 0x1f), ('adsp', 0x1f << 5), ('ufs', 0x1f << 10), ('gce', 0xf << 15), ('msdc', 0x3ff << 21)],
       'src_req_sta_4': [('apu', 0x1f)], 'src_req': [('spm', 0x9b)]}
def lies(d):
    t = open(d).read(); r = {}
    for n, w in re.findall(r'^(\w+) (0x[0-9a-f]{8})$', t, re.M): r[n] = int(w, 16)
    aus = {f'PLL {p}': bool(r[p] & (4 if p == 'usbpll' else 1)) for p in PLL if p in r}
    for b in range(32):
        if 'pwr_status' in r: aus[f'Domaene {DOM.get(b, "Bit %d" % b)}'] = bool(r['pwr_status'] & r['pwr_status_2nd'] & 1 << b)
    for reg, l in ANF.items():
        for n, m in l:
            if reg in r: aus[f'Anforderung {n}'] = bool(r[reg] & m)
    for reg in r:
        if reg.startswith(('infra_cg', 'clk_cfg')): aus[reg] = f'{r[reg]:#010x}'
    return re.findall(r'^(?:STANDBY|[kl]\d+:|  SPM).*$', t, re.M), aus
if __name__ == '__main__':
    z, a = lies(sys.argv[1]); print('\n'.join(z))
    if len(sys.argv) > 2:
        z2, b = lies(sys.argv[2]); print('--', *z2, sep='\n')
        for k in a:
            if a[k] != b.get(k): print(f'{k}: {a[k]} -> {b.get(k)}')
    else: print('an:', ', '.join(k for k, v in a.items() if v is True))
