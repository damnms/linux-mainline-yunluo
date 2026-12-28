#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""modell-test.py [BAU]: Startet das Tablet-Image mit dem Geraetebaum des Bootloaders, einmal wie gelesen und dann umgebaut wie bei
anderen Modellen: 6 GB, verschobene Bereiche, andere Displays. Prueft den eingebetteten Baum, den der Kernel daraus macht, und dass er
damit weiterstartet. Die umgebauten Werte sind angenommen, ein solches Tablet lag nie vor.
Der Baum des Bootloaders enthaelt die Seriennummer: sie wird nie ausgegeben, alle Kopien werden geloescht."""
import os, re, socket, struct, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
os.chdir(os.path.dirname(os.path.abspath(__file__)))
T = os.path.abspath('../tmp'); os.makedirs(T, exist_ok=True)
BAU = sys.argv[1] if len(sys.argv) > 1 else 'out-android-alltag'
FDT = os.environ.get('TABLET_FDT', '../tablet/fdt.dtb')
GB = 1 << 30
P36, PB, PC = (f'panel-l83-{x}-cphy-vdo.' for x in ('36-02-0a', '44-02-0b', '44-02-0c'))
# Bootconfig hinter der Ramdisk des Bootloaders: daraus nimmt der Kernel den gestarteten Slot
def konfig(text, summe=0, rest=b''): return text + struct.pack('<II', len(text), sum(text) + summe) + b'#BOOTCONFIG\n' + rest
VOR = b'androidboot.hardware=mt6789\nandroidboot.boot_devices=soc/11270000.ufshci\n'; NACH = b'androidboot.verifiedbootstate=orange\n'; NORMAL = b'androidboot.force_normal_boot=1\n'
#        RAM, Umbau {Bereich: neue Lage}, Panel im Startbefehl
FAELLE = {
    'echt': (4, {}, P36),
    '6gb-44b': (6, {'security_tee_ree': 0x1bf200000, 'security_tee_log': 0x1bfe00000, 'dramc-rk1': 0x1bffff000, 'dramc-rk0': 0xfffff000,
                    'framebuffer': 0xfa000000, 'wifi-reserve-memory_dma': 0xbe000000, 'consys_emi_reserved': 0x7c000000}, PB),
    '44c': (4, {}, PC),
    'unbekannt': (4, {}, 'panel-anderer-hersteller.'),
}
# Ende der Ramdisk, Slot, der im Baum stehen muss. Ohne NORMAL will der Bootloader das Recovery: 6gb-44b
SLOTS = {'echt': (konfig(VOR + b'androidboot.slot_suffix=_b\n' + NORMAL + NACH), '_b'), '6gb-44b': (konfig(VOR + b'androidboot.slot_suffix = "_a"\n' + NACH + b'\0' * 7, rest=b'\0' * 3), '_a'),
    '44c': (konfig(VOR + b'androidboot.slot_suffix=_a\n', summe=1), None), 'unbekannt': (konfig(VOR + b'androidboot.slot_suffix=_c\n'), None)}
def sh(*a): return subprocess.run(a, capture_output=True, text=True, check=True).stdout
def zahl(z): return [int(x, 0) for x in z]
def baum(dts):
    """{Name: (reg, no-map)} aus reserved-memory"""
    m = re.search(r'\n\treserved-memory \{(.*?)\n\t\};', dts, re.S)[1]; aus = {}
    for n, k in re.findall(r'\n\t\t([^\s{]+) \{(.*?)\n\t\t\};', m, re.S):
        r = re.search(r'\breg = <([^>]*)>', k)
        if r: c = zahl(r[1].split()); aus[n] = (c[0] << 32 | c[1], c[2] << 32 | c[3], 'no-map;' in k, k)
    return aus
def lauf(name):
    gb, neu, panel = FAELLE[name]; S = f'{T}/modell-{os.getpid()}-{name}'
    try:
        dts = sh('dtc', '-q', '-I', 'dtb', '-O', 'dts', FDT); alt = baum(dts)
        for n, (a, g, _, k) in alt.items():
            for w, z in neu.items():
                if n.endswith(w): dts = dts.replace(k, re.sub(r'reg = <[^>]*>', f'reg = <{z >> 32:#x} {z & 0xffffffff:#x} {g >> 32:#x} {g & 0xffffffff:#x}>', k))
        if gb != 4: dts = re.sub(r'(\n\tmemory \{.*?\breg = )<[^>]*>', rf'\1<0x0 0x40000000 {gb * GB >> 32:#x} {gb * GB & 0xffffffff:#x}>', dts, count=1, flags=re.S)
        assert P36 in dts; dts = dts.replace(P36, panel); soll = baum(dts)
        subprocess.run(['dtc', '-q', '-I', 'dts', '-O', 'dtb', '-o', S + '.dtb'], input=dts, text=True, check=True)
        ende = zahl([re.search(r'linux,initrd-end = <([^>]*)>', dts)[1]])[0]; k = SLOTS[name][0]; open(S + '.rd', 'wb').write(b'\x5a' * 70000 + k)
        q = subprocess.Popen(['qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76', '-smp', '8', '-m', f'{gb}G', '-display', 'none',
            '-serial', 'none', '-monitor', f'unix:{S},server,nowait', '-no-reboot', '-nic', 'none', '-kernel', f'../bau/{BAU}/arch/arm64/boot/Image', '-dtb', S + '.dtb',
            '-device', f'loader,file={S}.rd,addr={ende - 70000 - len(k):#x},force-raw=on'], stderr=subprocess.PIPE)
        time.sleep(9); m = socket.socket(socket.AF_UNIX); m.connect(S); time.sleep(.3); m.recv(4096)
        m.sendall(f'pmemsave 0x40000000 0x8000000 "{S}.roh"\n'.encode()); time.sleep(4); m.close(); q.terminate(); q.communicate()
        d = open(S + '.roh', 'rb').read()
        # Der eingebettete Baum: der einzige mit dem Pruefknoten der Mainline-DTS
        ist = None
        for x in re.finditer(b'\xd0\x0d\xfe\xed', d):
            g = int.from_bytes(d[x.start() + 4:x.start() + 8], 'big')
            if not 40000 < g < 1 << 20: continue
            r = subprocess.run(['dtc', '-q', '-I', 'dtb', '-O', 'dts'], input=d[x.start():x.start() + g], capture_output=True)
            t = r.stdout.decode(errors='replace')
            if not r.returncode and 'xiaomi,yunluo-nt36523' in t: ist = t
        log = sorted({x.decode() for x in re.findall(rb'(?:embedded-dtb: |Kernel panic - not|Unable to handle|Internal error|OF: reserved mem: (?:OVERLAP|Res)|Root IRQ handler: gic|GICv3: \d|Linux version )[\x20-\x7e]{0,150}', d)} )
        return soll, ist, [x for x in log if '%' not in x]
    finally:
        for e in ('', '.dtb', '.roh', '.rd'):
            if os.path.exists(S + e): os.unlink(S + e)
gut = True
def pruef(t, ok, wenn=''):
    global gut; gut &= bool(ok); print(('ok    ' if ok else 'FEHLT ') + t + ('' if ok else f'  {wenn}'))
with ThreadPoolExecutor(2) as e: erg = dict(zip(FAELLE, e.map(lauf, FAELLE)))
for n, (soll, ist, log) in erg.items():
    gb, neu, panel = FAELLE[n]
    if not ist: pruef(f'{n}: eingebetteter Baum gefunden', False, log[:12]); continue
    hat = baum(ist); a = {(x[0], x[1]) for x in soll.values()}; b = {(x[0], x[1]) for x in hat.values()}
    pruef(f'{n}: {len(a)} Bereiche des Bootloaders reserviert, keiner zu viel', a == b, (sorted(map(hex, (x for x, _ in a ^ b)))))
    pruef(f'{n}: alle ausser Speicher von Android unangetastet (no-map)', all(x[2] for x in hat.values()), [k for k, x in hat.items() if not x[2]])
    lage = lambda w: next(x[0] for k, x in soll.items() if k.endswith(w)); fb = lage('-framebuffer')
    for o, w in (('framebuffer@', '-framebuffer'), ('consys@', 'consys_emi_reserved'), ('wifi-dma@', 'wifi-reserve-memory_dma'), ('ramoops@', '-pstore')):
        x = [v for k, v in hat.items() if k.startswith(o)]; pruef(f'{n}: {o[:-1]} liegt richtig', len(x) == 1 and x[0][0] == lage(w))
    f = zahl(re.search(r'simple-framebuffer";\s*reg = <([^>]*)>', ist)[1].split()); pruef(f'{n}: Startbild {fb + 0x95a000:#x}', (f[0] << 32 | f[1]) == fb + 0x95a000, f)
    i = zahl(re.search(r'iommu-addresses = <([^>]*)>', ist)[1].split()); pruef(f'{n}: Startbild im IOMMU', (i[1] << 32 | i[2]) == fb, i)
    m = zahl(re.search(r'\n\tmemory@[^{]*\{.*?\breg = <([^>]*)>', ist, re.S)[1].split()); pruef(f'{n}: {gb} GB', (m[2] << 32 | m[3]) == gb * GB, m)
    v, fw, uv = {PB: ('44b', 'fw02', 6000000), PC: ('44c', 'fw02', 6000000)}.get(panel, ('36', 'fw01', 5600000))
    pruef(f'{n}: Display -{v}, Touch {fw}, {uv / 1e6} V', f'"xiaomi,yunluo-nt36523-{v}"' in ist and f'L83_{fw}.bin"' in ist
          # dtc zeigt 5600000 (00 55 73 00) als Text
          and re.findall(r'regulator-name = "lcd-bias";\s*regulator-min-microvolt = ([^;]+);\s*regulator-max-microvolt = ([^;]+);', ist) == [({6000000: '<0x5b8d80>', 5600000: '"", "Us"'}[uv],) * 2],
          re.findall(r'nt36523-\w+"|fw0\d', ist))
    r = sorted((x[0], x[1]) for x in hat.values()); pruef(f'{n}: keine Ueberschneidung', all(x + g <= y for (x, g), (y, _) in zip(r, r[1:])), [(hex(x), hex(g)) for x, g in r])
    # In QEMU endet der Start immer an der gleichen Stelle: die Hardware des Tablets fehlt
    pruef(f'{n}: Kernel startet wie bisher', any('Undefined instruction' in x for x in log) and not any('Unable to handle' in x for x in log), log)
    s = SLOTS[n][1]; x = re.findall(r'slot_suffix = "([^"]*)"', ist); pruef(f'{n}: Slot {s or "fehlt und wird gemeldet"}', x == ([s] if s else []) and any(('slot not taken over' in z) == (not s) for z in log if 'slot' in z), (x, log))
    x = re.findall(r'\n\t\t\trecovery = "1";', ist); pruef(f'{n}: ' + ('Recovery verlangt' if n == '6gb-44b' else 'kein Recovery'), len(x) == (n == '6gb-44b'), x)
    if n == 'unbekannt': pruef('unbekannt: meldet es', any('panel not taken over' in x for x in log), log)
    if n in ('echt', '6gb-44b'): print('      ', '\n       '.join(x for x in log if 'embedded' in x))
print('MODELLTEST', 'BESTANDEN' if gut else 'FEHLGESCHLAGEN'); sys.exit(not gut)
