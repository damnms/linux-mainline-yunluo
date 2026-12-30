#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Baut aus der QEMU-virt-DTB zwei Test-DTBs (Aufruf: dts-bauen.py YUNLUO.dtb).
normal.dts:   virt + Framebuffer + ramoops (Weg ohne Umschalten)
tausch.dts:   virt + alle Reservierungen und der Framebuffer des Redmi Pad, anderes Modell (Weg mit Umschalten)"""
import os, re, subprocess, sys
yunluo = os.path.abspath(sys.argv[1])
os.chdir(os.path.dirname(os.path.abspath(__file__)))
# Grundlage ist die DTB, die QEMU selbst erzeugt
if not os.path.exists('virt.dts'):
    subprocess.run(['qemu-system-aarch64', '-machine', 'virt,gic-version=3,dumpdtb=virt.dtb', '-cpu', 'cortex-a76', '-smp', '8', '-m', '4G', '-display', 'none', '-nic', 'none'], check=True)
    subprocess.run(['dtc', '-q', '-I', 'dtb', '-O', 'dts', '-o', 'virt.dts', 'virt.dtb'], check=True)
virt = open('virt.dts').read()
yun = subprocess.run(['dtc', '-q', '-I', 'dtb', '-O', 'dts', yunluo], capture_output=True, text=True, check=True).stdout
def block(t, kopf):
    i = t.index(kopf); j = t.index('{', i); n = 0
    for k in range(j, len(t)):
        n += {'{': 1, '}': -1}.get(t[k], 0)
        if n == 0: return t[i:k+2]
res = block(yun, 'reserved-memory {')
fb = block(yun, 'framebuffer@fec1d000 {')
zus = '\n\t\t#address-cells = <2>;\n\t\t#size-cells = <2>;\n\t\tranges;\n'
# Simulierter PMIC mit AUXADC und Touch-Chip (Treiber in bau/pruefung), Regler wie in der echten DTB
# (der erste Knoten regulators gehoert dem DVFSRC). Ohne Kopplung von vgpu und vsram-gpu: der Koppler von MediaTek laeuft nur auf dessen SoCs
regl = re.sub(r'\s*(phandle|regulator-coupled-[a-z-]+) = <[^>]*>;', '', block(yun[yun.index('pwrap@'):], 'regulators {'))
tasten = re.sub(r'\s*phandle = <[^>]*>;', '', block(yun, '\tkeys {'))
# Hintergrundlicht wie in der echten DTB: ktz8866-Knoten und die beiden Festregler (Phandles bleiben)
ktz = block(yun, 'backlight@11 {')
# Eigene Phandles von Pinctrl und Bias-Regler: der erste im Block, Unterknoten kommen danach
pio, bias = (re.search(r'phandle = <([^>]*)>', block(yun, k)).group(1) for k in ('pinctrl@10005000 {', 'lcd-bias {'))
# Lader und Akku-Waechter wie in der echten DTB. Pin /CE und Interrupt bildet bau/pruefung/i2c-sy6970-test.c nach.
SIM = '0x7ffffff1'; ADC = '0x7ffffff2'; SOCADC = '0x7ffffff3'
lader = re.sub(r'interrupts-extended = <[^>]*>', f'interrupts-extended = <{SIM} 0>', block(yun, 'charger@6a {'), count=1)
lader = re.sub(r'(dpdm-switch-gpios = <)\S+ \S+', r'\g<1>' + SIM + ' 5', lader, count=1)
typec = re.sub(r'interrupts-extended = <[^>]*>', f'interrupts-extended = <{SIM} 1>', block(yun, 'typec@60 {'), count=1)
typec = re.sub(r'\n\s*pinctrl-\S+ = [^;]*;', '', typec)
# Umschalter fuer Kopfhoerer und Zubehoererkennung, mit den echten Verbindungen zum USB-C-Anschluss
schalter = re.sub(r'\n\s*pinctrl-\S+ = [^;]*;', '', block(yun, 'typec-mux@42 {'))
accdet = re.sub(r'(io-channels = <)\S+', r'\g<1>' + ADC, block(yun, '\taccdet {'), count=1)
vbus = re.search(r'phandle = <([^>]*)>', block(lader, 'usb-otg-vbus {')).group(1)
waechter = block(yun, 'battery-supervisor {')
waechter = re.sub(r'(nvmem-cells = <)\S+(>)', r'\g<1>0x7ffffff4\2', waechter, count=1)
waechter = re.sub(r'(charge-enable-gpios = <)\S+', r'\g<1>' + SIM, waechter, count=1)
waechter = re.sub(r'io-channels = <[^>]*>', f'io-channels = <{ADC} 0 {ADC} 2 {SOCADC} 1 {SOCADC} 3>', waechter, count=1)
akku = block(yun, 'battery {')
# Uhr im PMIC: ihr freies Byte haelt den Akkustand
uhr = re.sub(r'phandle = <[^>]*>', 'phandle = <0x7ffffff4>', block(yun, '\trtc {'), count=1)
# Waermezone des Akkus mit den echten Grenzen. In QEMU drosselt nur die GPU, die Prozessoren haben dort keine Takte
zone = block(yun, 'battery-thermal {')
zone = re.sub(r'cooling-device = <[^>]*?(0x\w+ 0x\w+)>', r'cooling-device = <0x7ffffff5 \1>', zone)
festregler = block(yun, 'regulator-lcd-vpos {') + '\n\t' + block(yun, 'regulator-lcd-vneg {')
# GPU-Stufen: echte Takttreiber mit Registern im RAM (Lage: STUFEN), OPP-Tabelle und Takte wie in der echten DTB
# Ohne die Bandbreiten der Stufen: den Speicher-Controller, der sie einstellt, gibt es in QEMU nicht
STUFEN = 0x90000000
def lage(t, n): return re.sub(r'reg = <[^>]*>', f'reg = <0x00 {STUFEN + n:#x} 0x00 0x1000>', t, count=1)
gpu = block(yun, 'gpu@13000000 {')
# USB-Controller und PHY mit den echten Treibern, Register im RAM. usb-host-test.py schaltet den Controller ein
# (aus789-musb -> mt6789-musb), die anderen Tests brauchen nur dummy_hcd.
usb = re.sub(r'compatible = [^;]*;', 'compatible = "mediatek,aus789-musb";', lage(block(yun, 'usb@11200000 {'), 0x10000).replace('0x00 0x1000>', '0x00 0x10000>', 1), count=1)
usb = re.sub(r'interrupts = <[^>]*>', 'interrupts = <0x00 127 0x04>', usb, count=1)
tphy = re.sub(r'ranges = <[^>]*>', f'ranges = <0x00 0x00 {STUFEN + 0x6000:#x} 0x1000>', block(yun, 't-phy@11f40000 {'), count=1)
def zeile(p): return re.search(r'\n\s*' + p + r' = <[^;]*;', gpu).group()
def phandle(k): return re.findall(r'phandle = <([^>]*)>', block(yun, k))[-1]
stufen = '\n\t'.join([block(yun, 'oscillator-26m {'), block(yun, 'oscillator-32k {'), block(yun, 'oscillator-ulposc {'), re.sub(r'\n\s*opp-peak-kBps = [^;]*;', '', block(yun, 'opp-table-gpu {')),
    lage(block(yun, 'clock-controller@10000000 {'), 0), lage(block(yun, 'clock-controller@1000c000 {'), 0x1000),
    lage(block(yun, 'clock-controller@13fbf000 {'), 0x2000), lage(block(yun, 'efuse@11c10000 {'), 0x7000)]) + """
	gpu-test {
		compatible = "test,gpu";
		phandle = <0x7ffffff5>;
		reg = <0x00 """ + hex(STUFEN + 0x3000) + """ 0x00 0x1000>;""" + ''.join(map(zeile, (
    'clocks', 'assigned-clocks', 'assigned-clock-parents', 'assigned-clock-rates', 'operating-points-v2', 'nvmem-cells', '#cooling-cells'))) + """
		nvmem-cell-names = "avs";
		mali-supply = <0x7ffffff0>;
	};
"""
regl = re.sub(r'(vgpu \{)', r'\1\n\t\t\t\tphandle = <0x7ffffff0>;', regl, count=1)
# ConnSys: echte Knoten, SPM und infracfg im RAM, freie Interrupts. Die Register dahinter bildet bau/pruefung/connsys-test.c nach.
for n in ('vcn18', 'vcn28', 'vcn33'):
    regl = re.sub(r'(\b' + n + r' \{)', lambda m: m[1] + '\n\t\t\t\tphandle = <' + phandle(n + ' {') + '>;', regl, count=1)
spm = block(yun, 'power-controller {')
spm = re.sub(r'\n\s*power-domain@[2-9a-f] \{.*', '\n\t\t};\n', spm, flags=re.S)
def frei(t, *nr):
    nr = iter(nr); return re.sub(r'interrupts = <[^>]*>', lambda m: 'interrupts = <' + ' '.join(f'0x00 {next(nr)} 0x04' for _ in range(len(m[0].split('<')[1].split()) // 3)) + '>', t, count=1)
consys = block(yun, 'consys@18002000 {')
conn = '\n\t'.join([lage(block(yun, 'clock-controller@10001000 {'), 0x5000),
    'syscon@10006000 {\n\t\tcompatible = "mediatek,mt6789-scpsys", "syscon", "simple-mfd";\n\t\treg = <0x00 0x90004000 0x00 0x1000>;\n\t\t' + spm + '\n\t};',
    frei(block(yun, 'btif@1100c000 {'), 120, 121, 122), frei(block(yun, 'wifi@18000000 {'), 123), frei(consys, 124, 125, 126)])
pmic = re.search(r'\bpmic = <([^>]*)>', consys)[1]
sim = """
	pwrap-test {
		compatible = "test,pwrap";
		pmic {
			compatible = "mediatek,mt6366", "mediatek,mt6358";
			phandle = <""" + pmic + """>;
			interrupts = <0 100 4>;
			interrupt-controller;
			#interrupt-cells = <2>;
			""" + regl + tasten + """
			adc {
				compatible = "mediatek,mt6358-auxadc";
				phandle = <""" + ADC + """>;
				#io-channel-cells = <1>;
			};
			""" + uhr + accdet + """
		};
	};
	i2c-test {
		compatible = "test,i2c-ktz8866";
		#address-cells = <1>;
		#size-cells = <0>;
		pins {
			gpio-controller;
			#gpio-cells = <2>;
			phandle = <""" + pio + """>;
		};
		""" + ktz + schalter + """
	};
	lader-test {
		compatible = "test,i2c-sy6970";
		#address-cells = <1>;
		#size-cells = <0>;
		phandle = <""" + SIM + """>;
		gpio-controller;
		#gpio-cells = <2>;
		interrupt-controller;
		#interrupt-cells = <1>;
		""" + lader + typec + """
	};
	soc-adc-test {
		compatible = "test,soc-adc";
		phandle = <""" + SOCADC + """>;
		#io-channel-cells = <1>;
	};
	/* Schalter fuer den 5-V-Ausgang in sysfs */
	vbus-test {
		compatible = "regulator-output";
		vout-supply = <""" + vbus + """>;
	};
	""" + usb + tphy + """
	""" + akku + """
	""" + waechter + """
	thermal-zones {
		""" + zone + """
	};
	/* Schalter fuer den Bias-Regler in sysfs, statt des Panels */
	bias-test {
		compatible = "regulator-output";
		vout-supply = <""" + bias + """>;
	};
	spi-test {
		compatible = "test,spi-nt36523";
		phandle = <0x7ffffff6>;
		interrupts = <0 101 1>;
		#address-cells = <1>;
		#size-cells = <0>;
		touchscreen@0 {
			compatible = "novatek,nt36523-ts";
			reg = <0>;
			spi-max-frequency = <15000000>;
			interrupts = <0 101 1>;
			firmware-name = "novatek_nt36523_L83_fw01.bin";
			panel = <0x7ffffff6>;
			wakeup-source;
		};
	};
"""
def baue(reserv, modell):
    t = re.sub(r'chosen \{', lambda m: 'chosen {' + zus, virt, count=1)
    # Properties muessen vor Unterknoten stehen: Framebuffer ans Ende von chosen
    c = block(t, 'chosen {'); t = t.replace(c, c[:-2] + fb + '\n\t};')
    t = re.sub(r'\n/ \{\n', lambda m: f'\n/ {{\n\tmodel = "{modell}";\n', re.sub(r'\n\tmodel = .*?;', '', t), count=1)
    return t.rstrip()[:-2] + '\n\t' + reserv + sim + stufen + conn + '\n\t' + festregler + '\n};\n'
klein = ['reserved-memory {', '#address-cells = <2>;', '#size-cells = <2>;', 'ranges;',
         block(res, 'framebuffer@'), block(res, 'ramoops@').replace('48090000', 'fd000000'), '};']
open('normal.dts', 'w').write(baue('\n'.join(klein), 'QEMU normal'))
t = baue(res.rstrip()[:-2] + '\n\t\ttaktregister@90000000 {\n\t\t\treg = <0x00 0x90000000 0x00 0x20000>;\n\t\t\tno-map;\n\t\t};\n\t};', 'QEMU getauscht')
t = re.sub(r'bootargs = .*?;', '', t)
t = t.replace('chosen {', 'chosen {\n\t\tbootargs = "console=tty0 console=ttyAMA0 loglevel=7 panic=15 clk_ignore_unused fbcon=rotate:1 watchdog.open_timeout=90 scsi_mod.scan=manual mem_sleep_default=s2idle mini_start=ohne";', 1)
open('tausch.dts', 'w').write(t)
for n in ('normal', 'tausch'):
    subprocess.run(['dtc', '-q', '-I', 'dts', '-O', 'dtb', '-o', n + '.dtb', n + '.dts'], check=True)
