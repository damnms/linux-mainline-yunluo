# Kernel patches for the Xiaomi Redmi Pad (yunluo)

217 patches on top of Linux 7.4 (`87b69755cfd3`), in three series that apply one after the other:

| Series | Patches | Content |
|---|---|---|
| `mainline/` | 193 | fixes, MT6789 support, new drivers, devicetree; in the form the kernel asks for |
| `local/` | 20 | workarounds and test aids that make sense only here |
| `android/` | 4 | patches of the Android common kernel and one for Android |

Nothing of this has been sent to anybody. `BUILDING.md` tells how to build and start the kernel.

To apply them:

```
git switch -c yunluo v7.4
git am patches-yunluo/mainline/*.patch patches-yunluo/local/*.patch patches-yunluo/android/*.patch
```

`werkzeuge/serie.py` checks that the series result in `bau/linux`, `serie.py holen` brings `bau/linux` to the state of the series, `serie.py schreiben` writes the files here from the branches `yunluo-7.4-v18-mainline`, `yunluo-7.4-v18-local` and `yunluo-7.4-v18` (everything) of the kernel repository.

## Taking only some of them

The patches of `mainline/` are sorted into groups, first the fixes, then the support for the MT6789. Every group is one topic and has a section below.

- A group applies to v7.4 and builds there without the rest of the series. If it needs patches of other groups, `Apply first` names all of them. Example for the 60 Hz of the display:

  ```
  cd patches-yunluo/mainline
  git am 0026-* 0028-* 0029-* 0110-* 0111-* 0112-* 0114-* 0118-*
  ```

- 0001–0040 do not need the MT6789. Each of these groups applies to v7.4 alone.
- Inside a group keep the order. Bindings come before the driver that uses them.
- `Works only with` names patches which the group does not need to build, but to do something useful on this tablet.
- A corrected fault is corrected in the patch that brought it in. No patch of `mainline/` repairs an earlier one.

## Checks

- Every one of the 217 states builds on its own, with `W=1` and without a new warning in the files it changes (GCC, `bau/yunluo.config` with the drivers of all patches switched on).
- Every group of `mainline/` was applied to v7.4 with nothing but the patches under `Apply first`, and built the same way. For the devicetree that includes the `dtb`.
- The tests of the project in `qemu/` passed with an earlier state of this series, with GCC and with the hardened Clang kernel. Changed since then: `lvts_thermal.c`, `hi846.c`, the camera receiver (tested again in QEMU) and the open radio drivers. The tests cover drivers with modelled hardware, not the tablet itself.
- `dt_binding_check` for all changed bindings and `dtbs_check` for both trees of the tablet report nothing.
- `checkpatch.pl --strict` for `mainline/` and `local/`: the own patches lack the `Signed-off-by`, only a human can give it. New drivers lack an entry in `MAINTAINERS` for the same reason (`FILE_PATH_CHANGES`). What else is left is on purpose or wrong:
  - `mainline/0051`, `BIT_MACRO`: the new flag is written like the twelve above it.
  - `local/0017`, `LONG_LINE`: the command line is one string.
  - `local/0020`, `UNDOCUMENTED_DT_STRING`: `restricted-dma-pool` is documented in dt-schema, not in the kernel.
- The patches of others in `android/` are unchanged, also in their style.
- Each patch with code in `mainline/` that is not by sysretq0 says what was tested on the tablet. "An earlier version was tested" means that the patch has changed since then and has not run on the tablet again.

## Authors and origin

- Patches of sysretq0 come from <https://github.com/sysretq0/advan-x1-mainline> and keep author, date and `Signed-off-by`. sysretq0 signed the original only. Lines in brackets behind the `Signed-off-by` say what was squashed, split, corrected or written anew, and what of it was tested. Corrections are folded in, because a patch that is known to be wrong cannot be sent. New functions, such as C-PHY, HEVC and VP9, are patches of their own.
- To see what was changed, compare with the repository of sysretq0. The largest changes are in 0126 (video decoder), 0111 (DSI) and 0042 (clocks).
- The other patches are by damnms. Claude Code (Anthropic) wrote their code and texts; every patch says that in its description, as `Documentation/process/generated-content.rst` asks for. They have no `Signed-off-by`: only a human can give it.
- Code or values from the kernel sources of Xiaomi and MediaTek (GPL-2.0) are named with file and copyright in the patch or in the file.

## Before sending anything

A human has to do these steps:

1. Read and understand every line, and be able to answer questions about it without the tool. Then add the own `Signed-off-by` with a real name and a working mail address. The identity `damnms` with a noreply address is not enough, also not as maintainer in the bindings.
2. Ask sysretq0 before sending their patches, or leave the sending to them. They have to agree to the changed versions, too. A patch sent for somebody else needs the `Signed-off-by` of the sender below theirs.
3. Rebase on the tree of the subsystem or linux-next, look for newer postings, and test again on the tablet.
4. Send small postings of at most 15 patches, one per section below, fixes first. A driver needs an entry in `MAINTAINERS`.

## Series mainline

Lists are those `scripts/get_maintainer.pl` names. Every posting also goes to `linux-kernel@vger.kernel.org`, `linux-arm-kernel@lists.infradead.org` and `linux-mediatek@lists.infradead.org`. Run the script again before sending, it also names the maintainers.

**Fixes, 0001–0040**

### 0001 iio fix

Status: **do not send**. The same fix is posted as part of a series by another author, message ID `20261127025517.9548-1`.

Lists: `linux-iio@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0001 | iio: adc: mt6359-auxadc: Fix MT6358 VCDT request bit shift | sysretq0 |

### 0002 iio scale

Status: **gaps, see text**. It changes what user space reads. The battery driver needs it.

Lists: `linux-iio@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0002 | iio: adc: mt6359-auxadc: Take the resolution into account in the scale | damnms |

### 0003 input fix

Status: **do not send**. The same fix is posted by another author, message ID `20261126000706.15649-2`.

Lists: `linux-input@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0003 | Input: mtk-pmic-keys - Fix MT6358 long-press reset bit positions | sysretq0 |

### 0004–0010 hi846 fixes

Status: **ready for a human review**, except 0009: it changes which modes boards with four lanes get and is untested there. 0010 needs it. 0008 is only built; a test on the Librem 5 would help.

Lists: `linux-media@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0004 | media: i2c: hi846: Do not fail controls after a successful power check | damnms |
| 0005 | media: i2c: hi846: Report the full pixel array as default crop | damnms |
| 0006 | media: i2c: hi846: Report the real pixel rate | damnms |
| 0007 | media: i2c: hi846: Let only the vertical blanking set the frame length | damnms |
| 0008 | media: i2c: hi846: Switch the sensor off during system sleep | damnms |
| 0009 | media: i2c: hi846: Only offer modes the board supports | damnms |
| 0010 | media: i2c: hi846: Add a full resolution mode for two lanes | damnms |

### 0011–0013 gc08a3 fixes

Status: **ready for a human review**.

Lists: `devicetree@vger.kernel.org`, `linux-media@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0011 | media: i2c: gc08a3: Report the full pixel array as default crop | damnms |
| 0012 | media: i2c: gc08a3: Report the real pixel rate | damnms |
| 0013 | dt-bindings: media: gc08a3: Allow the common video interface properties | damnms |

### 0014–0016 panfrost power

Status: **ready for a human review**. 0016 stands alone and needs a test on another SoC.

Lists: `dri-devel@lists.freedesktop.org`

| Patch | Subject | Author |
|---|---|---|
| 0014 | drm/panfrost: Fix system resume without operating points | damnms |
| 0015 | drm/panfrost: Resume at the rate devfreq chose last | damnms |
| 0016 | drm/panfrost: Do not keep the clocks prepared all the time | damnms |

### 0017 cpuidle

Status: **ready for a human review**. Expect the question whether the idle core should do this.

Lists: `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0017 | cpuidle: psci: Wait for an interrupt when the firmware refuses a state | damnms |

### 0018 musb receive fix

Status: **ready for a human review**. The most important fix of this series: data to the tablet got lost over USB. Tested with adb and MTP on the MediaTek glue in PIO mode only; ask for a test on a board with DMA.

Lists: `linux-usb@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0018 | usb: musb: gadget: Keep a packet that came before its request | damnms |

### 0019–0021 musb gadget

Status: **gaps, see text**. Tested with the MediaTek glue only. 0021 adds a wakeup source for every musb gadget and needs a discussion.

Lists: `linux-usb@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0019 | usb: musb: Tell the gadget driver about the disconnect on suspend | damnms |
| 0020 | usb: musb: gadget: Go back to device mode when a gadget starts | damnms |
| 0021 | usb: musb: gadget: Keep the system awake while a host is active | damnms |

### 0022 MT6358 line output

Status: **gaps, see text**. Works on the tablet. The headphone output shares the code and could not be tested.

Lists: `linux-sound@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0022 | ASoC: codecs: mt6358: Power the line output up on its own | damnms |

### 0023 MT8186 audio gates

Status: **ready for a human review**.

Lists: `linux-sound@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0023 | ASoC: mediatek: mt8186: Leave the unused audio gates alone at boot | damnms |

### 0024 IOMMU reserved regions

Status: **gaps, see text**. Works for a page table that does not exist yet by refusing the first mapping. The core may want to solve that itself.

Lists: `iommu@lists.linux.dev`

| Patch | Subject | Author |
|---|---|---|
| 0024 | iommu/mediatek: Honour reserved regions of the devicetree | damnms |

### 0025 IOMMU resume

Status: **patches of sysretq0, needs their agreement**.

Lists: `iommu@lists.linux.dev`

| Patch | Subject | Author |
|---|---|---|
| 0025 | iommu/mediatek: Restore IOMMU registers even when wr_len_ctrl is zero | sysretq0 |

### 0026–0027 display color and page flip

Status: **ready for a human review**. 0026 concerns MediaTek SoCs without shadow registers and CMDQ in the display driver and was tested on MT6789 only. 0027 was found by reading the code and is only built.

Lists: `dri-devel@lists.freedesktop.org`

| Patch | Subject | Author |
|---|---|---|
| 0026 | drm/mediatek: Do not finish a page flip that came too late | damnms |
| 0027 | drm/mediatek: Load the color tables again after a modeset | damnms |

### 0028–0031 display power and probe

Status: 0030: **ready for a human review**. The others: **patches of sysretq0, needs their agreement**. All change every SoC and were tested on MT6789 only.

Lists: `dri-devel@lists.freedesktop.org`

| Patch | Subject | Author |
|---|---|---|
| 0028 | drm/mediatek: Do not let the first component take a background input | sysretq0 |
| 0029 | drm/mediatek: dsi: Hold the power domain while the host is on | sysretq0 |
| 0030 | drm/mediatek: dsi: Register the DSI host last | damnms |
| 0031 | drm/mediatek: Defer probe until disp-mutex device is bound | sysretq0 |

### 0032–0034 ktz8866

Status: **ready for a human review**.

Lists: `dri-devel@lists.freedesktop.org`, `linux-fbdev@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0032 | backlight: ktz8866: Restrict the writable registers | damnms |
| 0033 | backlight: ktz8866: Keep the backlight of the bootloader on | damnms |
| 0034 | backlight: ktz8866: Support max-brightness and default-brightness | damnms |

### 0035–0036 bq25890

Status: **ready for a human review**.

Lists: `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0035 | power: supply: bq25890: Refuse negative values | damnms |
| 0036 | power: supply: bq25890: Register the charger with its firmware node | damnms |

### 0037 clock muxes

Status: **ready for a human review**.

Lists: `linux-clk@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0037 | clk: mediatek: clk-mux: Switch gated muxes while both parents run | damnms |

### 0038 I2C bus supply

Status: **ready for a human review**. With a USB-C controller on the bus the driver takes the 5 V output of the port for the supply of the bus.

Lists: `linux-i2c@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0038 | i2c: mediatek: Take the bus supply only from the controller node | damnms |

### 0039 wusb3801 VBUS

Status: **gaps, see text**. Host mode ran only with simulated chips.

Lists: `linux-usb@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0039 | usb: typec: wusb3801: Fix the VBUS regulator | damnms |

### 0040 LVTS start

Status: **ready for a human review**. It changes all SoCs and was tested on MT6789 only. LVTS fixes of another author from December 2026 touch the same lines.

Lists: `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0040 | thermal/drivers/mediatek/lvts: Connect to all controllers before starting | damnms |

**Support for the MT6789 and the tablet, 0041–0193**

### 0041–0047 clocks

Status: **overlaps with posted work**: another author posted MT6789 clock drivers in July 2025, [v1](https://lkml.indiana.edu/hypermail/linux/kernel/2507.2/04439.html), [v2](https://lists.infradead.org/pipermail/linux-mediatek/2025-July/095733.html). Agree on one set first.

Lists: `devicetree@vger.kernel.org`, `linux-clk@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0041 | dt-bindings: clock: mediatek: Add MT6789 clock and reset bindings | sysretq0 |
| 0042 | clk: mediatek: Add MT6789 core clock drivers | sysretq0 |
| 0043 | clk: mediatek: Add MT6789 IMP I2C wrapper clock driver | sysretq0 |
| 0044 | clk: mediatek: Add MT6789 MMSYS clock driver | sysretq0 |
| 0045 | clk: mediatek: Add MT6789 MFGCFG clock driver | sysretq0 |
| 0046 | dt-bindings: clock: mediatek: Add MT6789 multimedia clock controller compatibles | sysretq0 |
| 0047 | clk: mediatek: Add MT6789 multimedia subsystem clock drivers | sysretq0 |

### 0048–0049 pin controller

Status: **patches of sysretq0, needs their agreement**.

Lists: `devicetree@vger.kernel.org`, `linux-gpio@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0048 | dt-bindings: pinctrl: mediatek: Add MT6789 pinctrl bindings | sysretq0 |
| 0049 | pinctrl: mediatek: Add MT6789 pinctrl driver | sysretq0 |

### 0050–0052 power domains

Status: **patches of sysretq0, needs their agreement**. 0051 changes the core and needs its own discussion.

Lists: `devicetree@vger.kernel.org`, `linux-pm@vger.kernel.org`, `mfd@lists.linux.dev`

| Patch | Subject | Author |
|---|---|---|
| 0050 | dt-bindings: power: mediatek: Add MT6789 power domains | sysretq0 |
| 0051 | pmdomain: core: Let a domain stay off when a device is attached | sysretq0 |
| 0052 | pmdomain: mediatek: Add MT6789 power domains support | sysretq0 |

### 0053–0054 PMIC wrapper

Status: **overlaps with posted work**. [Version 7 of another series](https://patchwork.kernel.org/series/1232616/) for MT6789 is under review.

Lists: `devicetree@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0053 | dt-bindings: soc: mediatek: pwrap: Add MT6789 compatible | sysretq0 |
| 0054 | soc: mediatek: pwrap: Add MT6789 PMIC wrapper support | sysretq0 |

### 0055–0056 SPI

Status: **overlaps with posted work**. The binding is under review from another author, message ID `20261127030542.11696-1`.

Lists: `devicetree@vger.kernel.org`, `linux-spi@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0055 | dt-bindings: spi: mediatek: Add MT6789 compatible | sysretq0 |
| 0056 | spi: spi-mt65xx: Add MT6789 SPI support | sysretq0 |

### 0057–0058 I2C

Status: **patches of sysretq0, needs their agreement**.

Lists: `devicetree@vger.kernel.org`, `linux-i2c@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0057 | dt-bindings: i2c: mt65xx: Add MT6789 compatible | sysretq0 |
| 0058 | i2c: mt65xx: Add MT6789 I2C support | sysretq0 |

### 0059 infracfg

Status: **ready for a human review**. The bit is known from MT8192 and the vendor kernel, there is no public description.

Lists: only the common lists

| Patch | Subject | Author |
|---|---|---|
| 0059 | soc: mediatek: mtk-infracfg: Disable the GPU ACP path on MT6789 | damnms |

### 0060–0064 MMSYS and mutex

Status: **patches of sysretq0, needs their agreement**.

Lists: `devicetree@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0060 | dt-bindings: arm: mediatek: mmsys: Add MT6789 compatible | sysretq0 |
| 0061 | soc: mediatek: mmsys: Add MT6789 MMSYS support | sysretq0 |
| 0062 | dt-bindings: soc: mediatek: mutex: Add MT6789 compatible | sysretq0 |
| 0063 | soc: mediatek: mutex: Add MT6789 display mutex support | sysretq0 |
| 0064 | soc: mediatek: mutex: Defer when mutex device is not probed yet | sysretq0 |

### 0065–0068 SMI and IOMMU

Status: **patches of sysretq0, needs their agreement**.

Lists: `devicetree@vger.kernel.org`, `iommu@lists.linux.dev`

| Patch | Subject | Author |
|---|---|---|
| 0065 | dt-bindings: memory: mediatek: Add MT6789 SMI compatibles | sysretq0 |
| 0066 | memory: mtk-smi: Allow several upstream links and init registers of sub-commons | sysretq0 |
| 0067 | memory: mtk-smi: Add MT6789 SMI support | sysretq0 |
| 0068 | iommu/mediatek: Add MT6789 IOMMU support | sysretq0 |

### 0069–0072 GPU

Status: The compatible: **patches of sysretq0, needs their agreement**. The voltage fuses: **gaps, see text**, checked outside the kernel only. Expect the question whether they belong into the OPP core.

Lists: `devicetree@vger.kernel.org`, `dri-devel@lists.freedesktop.org`

| Patch | Subject | Author |
|---|---|---|
| 0069 | dt-bindings: gpu: mali-bifrost: Add MT6789 compatible | sysretq0 |
| 0070 | dt-bindings: gpu: mali-bifrost: Add the voltage fuses of MT6789 | damnms |
| 0071 | drm/panfrost: Add MT6789 Mali-G57 MC2 compatible | sysretq0 |
| 0072 | drm/panfrost: Use the voltage fuses of MT6789 | damnms |

### 0073–0079 fuses and thermal sensors

Status: **patches of sysretq0, needs their agreement**. 0079 does nothing on SoCs that keep the registers during sleep, which was seen on MT6789 only. LVTS fixes of another author from December 2026 touch the same lines.

Apply first: 0040

Lists: `devicetree@vger.kernel.org`, `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0073 | dt-bindings: nvmem: mediatek: efuse: Add MT6789 compatible | sysretq0 |
| 0074 | dt-bindings: thermal: mediatek: lvts: Add MT6789 support | sysretq0 |
| 0075 | thermal/drivers/mediatek/lvts: Add per-SoC zero-MSR guard and start settle delay | sysretq0 |
| 0076 | thermal/drivers/mediatek/lvts: Support the calibration with the RC counter | sysretq0 |
| 0077 | thermal/drivers/mediatek/lvts: Support the reset by the hardware | sysretq0 |
| 0078 | thermal/drivers/mediatek/lvts: Add MT6789 support | sysretq0 |
| 0079 | thermal/drivers/mediatek/lvts: Restore the domain after deep sleep | damnms |

### 0080–0082 MMC, UFS and watchdog bindings

Status: **patches of sysretq0, needs their agreement**. They go to three subsystems.

Lists: `devicetree@vger.kernel.org`, `linux-mmc@vger.kernel.org`, `linux-scsi@vger.kernel.org`, `linux-watchdog@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0080 | dt-bindings: mmc: mtk-sd: Add MT6789 compatible | sysretq0 |
| 0081 | scsi: ufs: dt-bindings: mediatek,ufs: Add MT6789 compatible | sysretq0 |
| 0082 | dt-bindings: watchdog: mediatek: Add MT6789 compatible and reboot-mode | sysretq0 |

### 0083–0085 timer and random numbers

Status: **ready for a human review**.

Lists: `devicetree@vger.kernel.org`, `linux-crypto@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0083 | dt-bindings: timer: mediatek,timer: Add MT6789 compatible | damnms |
| 0084 | dt-bindings: rng: mtk-rng: Add MT6789 | damnms |
| 0085 | hwrng: mtk - Support MT6789 | damnms |

### 0086 keypad binding

Status: **ready for a human review**.

Lists: `devicetree@vger.kernel.org`, `linux-input@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0086 | dt-bindings: input: mediatek,mt6779-keypad: Add MT6789 | damnms |

### 0087–0090 USB PHY and controller

Status: 0089: **ready for a human review**. The others: **patches of sysretq0, needs their agreement**.

Lists: `devicetree@vger.kernel.org`, `linux-phy@lists.infradead.org`, `linux-usb@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0087 | dt-bindings: phy: mediatek,tphy: Add MT6789 compatible | sysretq0 |
| 0088 | phy: mediatek: tphy: Add MT6789 USB2 PHY wakeup and OTG session forcing | sysretq0 |
| 0089 | phy: mediatek: tphy: Put the USB2 PHY of MT6789 into suspend when off | damnms |
| 0090 | dt-bindings: usb: mediatek,musb: Add MT6789 compatible | sysretq0 |

### 0091–0095 USB host

Status: **gaps, see text**. The port controller works as a device on the tablet, host mode only with simulated chips. 0094 and 0095 change MT2701, MT7623 and MT8516, too.

Apply first: 0039

Works only with: 0038

Lists: `devicetree@vger.kernel.org`, `linux-usb@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0091 | dt-bindings: usb: mediatek,musb: Allow a connector of another device | damnms |
| 0092 | usb: typec: wusb3801: Tell the USB controller its role | damnms |
| 0093 | usb: musb: Add a way for role switches to change the role | damnms |
| 0094 | usb: musb: mediatek: Do not change the role through the sysfs file | damnms |
| 0095 | usb: musb: mediatek: Fix the role switch | damnms |

### 0096–0098 USB during system sleep

Status: **gaps, see text**. Works on the tablet; wakeup by cable is untested. 0096 is tested with 50 sleeps with the 26 MHz oscillator off.

Apply first: 0039, 0093–0095

Lists: `devicetree@vger.kernel.org`, `linux-usb@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0096 | usb: musb: mediatek: Support system sleep | damnms |
| 0097 | dt-bindings: usb: wusb3801: Allow wakeup-source | damnms |
| 0098 | usb: typec: wusb3801: Handle a changed port after the system resume | damnms |

### 0099–0102 MIPI TX PHY

Status: D-PHY: **patches of sysretq0, needs their agreement**. C-PHY: **ready for a human review**.

Lists: `devicetree@vger.kernel.org`, `dri-devel@lists.freedesktop.org`, `linux-phy@lists.infradead.org`

| Patch | Subject | Author |
|---|---|---|
| 0099 | dt-bindings: phy: mediatek: dsi-phy: Add MT6789 compatible | sysretq0 |
| 0100 | phy: mediatek: mipi-dsi: Add MT6789 MIPI-TX PHY support | sysretq0 |
| 0101 | dt-bindings: phy: mediatek,dsi-phy: Add phy-type for C-PHY | damnms |
| 0102 | phy: mediatek: mipi-dsi: Support C-PHY on MT6789 | damnms |

### 0103–0112 display pipeline

Status: **patches of sysretq0, needs their agreement**. 0112 is unused on this tablet.

Apply first: 0028, 0029

Lists: `devicetree@vger.kernel.org`, `dri-devel@lists.freedesktop.org`

| Patch | Subject | Author |
|---|---|---|
| 0103 | dt-bindings: display: mediatek: Add MT6789 compatibles | sysretq0 |
| 0104 | drm/mediatek: ovl: Add support for MT6789 | sysretq0 |
| 0105 | drm/mediatek: rdma: Add support for MT6789 | sysretq0 |
| 0106 | drm/mediatek: color: Add support for MT6789 | sysretq0 |
| 0107 | drm/mediatek: ccorr: Add support for MT6789 | sysretq0 |
| 0108 | drm/mediatek: aal: Add support for MT6789 | sysretq0 |
| 0109 | drm/mediatek: gamma: Add support for MT6789 | sysretq0 |
| 0110 | drm/mediatek: Add MT6789 display pipeline support | sysretq0 |
| 0111 | drm/mediatek: dsi: Add support for MT6789 | sysretq0 |
| 0112 | drm/mediatek: Support DSC 1.1 for DSI panels | sysretq0 |

### 0113–0117 DSI C-PHY and OVL

Status: **gaps, see text**. 0114 calculates the timing in its own file. `mediatek,cphy-hs-trail` needs an opinion from the binding maintainers: it is a property of the panel.

Apply first: 0028, 0029, 0041, 0104, 0110–0112

Lists: `devicetree@vger.kernel.org`, `dri-devel@lists.freedesktop.org`

| Patch | Subject | Author |
|---|---|---|
| 0113 | dt-bindings: display: mediatek: dsi: Add mediatek,cphy-hs-trail | damnms |
| 0114 | drm/mediatek: dsi: Support C-PHY on MT6789 | damnms |
| 0115 | dt-bindings: display: mediatek: ovl: Add memory-region | damnms |
| 0116 | dt-bindings: display: mediatek: ovl: Add resets and the MT6789 reset ID | damnms |
| 0117 | drm/mediatek: ovl: Reset OVL after stopping the bootloader scanout | damnms |

### 0118 60 Hz

Status: **ready for a human review**. Works on the tablet, 150 switches without a message; brightness and flicker not judged by eye. Only on for MT6789.

Apply first: 0026, 0028, 0029, 0110–0112, 0114

Lists: `dri-devel@lists.freedesktop.org`

| Patch | Subject | Author |
|---|---|---|
| 0118 | drm/mediatek: Change the refresh rate without a modeset | damnms |

### 0119–0120 panel

Status: **gaps, see text**. Support for the chip exists in `panel-novatek-nt36523.c`; the patch says why this is a driver of its own, expect the question again. Panels of other vendors are not supported.

Lists: `devicetree@vger.kernel.org`, `dri-devel@lists.freedesktop.org`

| Patch | Subject | Author |
|---|---|---|
| 0119 | dt-bindings: display: panel: Add the Xiaomi Redmi Pad panel | damnms |
| 0120 | drm/panel: Add driver for the Xiaomi Redmi Pad panel | damnms |

### 0121–0124 touchscreen

Status: **gaps, see text**. NT36xxx drivers of other authors were posted several times and not merged: [v10 for I2C](https://lore.kernel.org/lkml/20230808-topic-nt36xxx-v10-1-dd135dfa0b5e@linaro.org/T/), [RFC for SPI](https://patchwork.kernel.org/project/linux-input/cover/20241015-nt36xxx-v1-0-3919d0bffee6@gmail.com/). Look for a common driver first. The firmware is not in linux-firmware. 0123 and 0124 wake the tablet by a double tap, tested on the tablet. Only the panel patch in `local/` makes use of `keep_power`; without it the panel stays powered anyway.

Lists: `devicetree@vger.kernel.org`, `dri-devel@lists.freedesktop.org`, `linux-input@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0121 | dt-bindings: input: touchscreen: Add Novatek NT36523 | damnms |
| 0122 | Input: Add driver for the Novatek NT36523 touch controller | damnms |
| 0123 | drm/panel: Let a follower keep the panel powered | damnms |
| 0124 | Input: nt36523 - wake up on a double tap | damnms |

### 0125–0128 video decoder

Status: 0125, 0126: **patches of sysretq0, needs their agreement**. 0127, 0128: **gaps, see text**. The checks of the stream and system sleep are tested in QEMU only. Needs reports of `v4l2-compliance` and `fluster`. HEVC and VP9 have no documentation as a source. Expect the question why this is not part of the existing `vcodec/decoder`.

Lists: `devicetree@vger.kernel.org`, `linux-media@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0125 | dt-bindings: media: Add MediaTek MT6789 stateless video decoder | sysretq0 |
| 0126 | media: mediatek: Add MT6789 stateless H.264 video decoder driver | sysretq0 |
| 0127 | media: mediatek: mt6789-vdec: Add HEVC | damnms |
| 0128 | media: mediatek: mt6789-vdec: Add VP9 | damnms |

### 0129–0130 H.264 encoder

Status: **gaps, see text**. Works on the tablet up to 1080p. The register values come from recordings of the driver of the vendor.

Apply first: 0126

Lists: `devicetree@vger.kernel.org`, `linux-media@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0129 | dt-bindings: media: Add MediaTek MT6789 video encoder | damnms |
| 0130 | media: mediatek: Add MT6789 H.264 encoder driver | damnms |

### 0131–0133 SY6970 charger

Status: **gaps, see text**. The charge behaviour as a kernel internal interface needs a discussion.

Lists: `devicetree@vger.kernel.org`, `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0131 | dt-bindings: power: supply: bq25890: Add Silergy SY6970 | damnms |
| 0132 | power: supply: bq25890: Let a battery driver stop the charging | damnms |
| 0133 | power: supply: bq25890: Add support for the Silergy SY6970 | damnms |

### 0134–0136 USB port type

Status: **gaps, see text**. The detection works on the tablet at a computer, a 2 A charger was only simulated. 0134 adds a PHY mode for one user, expect a discussion.

Apply first: 0131–0133

Lists: `devicetree@vger.kernel.org`, `linux-phy@lists.infradead.org`, `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0134 | phy: mediatek: tphy: Let a charger use the USB data lines | damnms |
| 0135 | dt-bindings: power: supply: bq25890: Describe the way of D+ and D- | damnms |
| 0136 | power: supply: bq25890: Find out the USB port type with the SY6970 | damnms |

### 0137–0138 SY6970 boost mode

Status: **gaps, see text**. Tested only with simulated chips.

Apply first: 0131–0136

Lists: `devicetree@vger.kernel.org`, `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0137 | dt-bindings: power: supply: bq25890: Add the VBUS regulator | damnms |
| 0138 | power: supply: bq25890: Allow the boost mode of the SY6970 | damnms |

### 0139–0140 battery

Status: **gaps, see text**. A driver for one tablet, its node describes no single chip. Expect the request to use generic parts. Cold and heat were only simulated, the check of the counter against the charger is open.

Lists: `devicetree@vger.kernel.org`, `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0139 | dt-bindings: power: supply: Add the Xiaomi Redmi Pad battery | damnms |
| 0140 | power: supply: Add driver for the Xiaomi Redmi Pad battery | damnms |

### 0141–0143 SIA8159 amplifier

Status: **gaps, see text**. No datasheet. The register values are those of one board.

Lists: `devicetree@vger.kernel.org`, `linux-sound@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0141 | dt-bindings: vendor-prefixes: Add SI-IN | damnms |
| 0142 | ASoC: dt-bindings: Add SI-IN SIA8159 | damnms |
| 0143 | ASoC: codecs: Add driver for the SI-IN SIA8159 amplifier | damnms |

### 0144–0148 audio front end and sound card

Status: **gaps, see text**. Partly based on work of sysretq0.

Lists: `devicetree@vger.kernel.org`, `linux-sound@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0144 | ASoC: dt-bindings: mt8186-afe-pcm: Add MT6789 | damnms |
| 0145 | ASoC: mediatek: mt8186: Move what depends on the SoC to match data | damnms |
| 0146 | ASoC: mediatek: mt8186: Support the audio front end of MT6789 | damnms |
| 0147 | ASoC: dt-bindings: mediatek: Add MT6789 with MT6366 sound card | damnms |
| 0148 | ASoC: mediatek: mt8186: Add machine driver for MT6789 with MT6366 | damnms |

### 0149–0150 camera interface

Status: **gaps, see text**. The code has changed since the test on the tablet. A debugfs file shows the registers. Needs a report of `v4l2-compliance`. MediaTek's SENINF and CAMSV drivers for MT8365 (ISP 3.0) were posted, but are not in this tree; compare first.

Lists: `devicetree@vger.kernel.org`, `linux-media@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0149 | dt-bindings: media: Add MediaTek MT6789 camera interface | damnms |
| 0150 | media: mediatek: Add MT6789 camera interface driver | damnms |

### 0151–0152 accelerometer

Status: **gaps, see text**. Tested with a variant only, which has no public data sheet. FIFO and events are missing. The step counter of the chip is missing: it needs a configuration file of Bosch, and none with a license is known for the ID `0x10`.

Lists: `devicetree@vger.kernel.org`, `linux-iio@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0151 | dt-bindings: iio: accel: Add Bosch BMA422 | damnms |
| 0152 | iio: accel: Add driver for Bosch BMA4xx | damnms |

### 0153–0154 light sensor

Status: **gaps, see text**. Illuminance is not compared with a light meter. `bu27034` is a close relative; expect the question about a common driver.

Lists: `devicetree@vger.kernel.org`, `linux-iio@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0153 | dt-bindings: iio: light: Add ROHM BU27030 | damnms |
| 0154 | iio: light: Add driver for ROHM BU27030 | damnms |

### 0155–0156 RTC base year

Status: **gaps, see text**. `start-year` exists and does something else. Expect an objection against a second property.

Lists: `devicetree@vger.kernel.org`, `linux-pm@vger.kernel.org`, `linux-rtc@vger.kernel.org`, `mfd@lists.linux.dev`

| Patch | Subject | Author |
|---|---|---|
| 0155 | dt-bindings: mfd: mediatek,mt6397: Add mediatek,base-year to the RTC | damnms |
| 0156 | rtc: mt6397: Support another base year | damnms |

### 0157–0158 deep idle and suspend

Status: **gaps, see text**. The tablet sleeps and wakes up with it, with the 26 MHz oscillator off. The calls into the firmware come from the vendor kernel.

Lists: `devicetree@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0157 | dt-bindings: firmware: Add MediaTek MT6789 low power management | damnms |
| 0158 | soc: mediatek: Add a low power management driver | damnms |

### 0159–0164 CONNSYS

Status: **gaps, see text**. 0160 is useful alone. The firmware is not in linux-firmware, it comes from the tablet. WLAN needs a few commands which only the Bluetooth driver can send, and the CONNSYS sleeps only after another one; expect a discussion about this interface and about the break of the serial port as the wakeup line. The debugfs switch is an aid for the bring-up.

Apply first: 0041, 0115, 0116

Lists: `devicetree@vger.kernel.org`, `linux-serial@vger.kernel.org`, `linux-watchdog@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0159 | dt-bindings: reset: mt6789: Add the reset of the CONNSYS MCU | damnms |
| 0160 | watchdog: mtk_wdt: Add the resets of the MT6789 | damnms |
| 0161 | dt-bindings: serial: 8250: Add MT6789 BTIF | damnms |
| 0162 | serial: 8250_of: Set up the BTIF of the MT6789 | damnms |
| 0163 | dt-bindings: soc: mediatek: Add the MT6789 CONNSYS | damnms |
| 0164 | soc: mediatek: Add a driver for the CONNSYS of the MT6789 | damnms |

### 0165–0166 Bluetooth

Status: **gaps, see text**. Tested on the tablet: setup, scan, off, sleep. Not tested: pairing and audio. The driver reads the factory data `BT_Addr` as a firmware file; expect the question about NVMEM.

Apply first: 0164

Works only with: 0159–0164

Lists: `devicetree@vger.kernel.org`, `linux-bluetooth@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0165 | dt-bindings: net: bluetooth: mediatek,mt7622: Add MT6789 | damnms |
| 0166 | Bluetooth: btmtkuart: Add support for the MT6789 | damnms |

### 0167–0175 WLAN

Status: **gaps, see text**. Tested on the tablet: scan, connect, throughput, sleep, start of an AP on 2.4 and 5 GHz, also beside a connection, and of a Wi-Fi Direct group. Not tested: any device that connects to them. The power limits of 31 countries are a table in the driver, in all other countries it does not transmit; expect the request to use the regulatory database and the power limits of the devicetree. The module cannot be removed cleanly after a long sleep. Radar detection is missing.

Apply first: 0164

Works only with: 0159–0166

Lists: `devicetree@vger.kernel.org`, `linux-wireless@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0167 | dt-bindings: net: wireless: mt76: Add MT6789 | damnms |
| 0168 | wifi: mt76: mt7615: add support for the MT6789 | damnms |
| 0169 | wifi: mt76: mt7615: connect with the MT6789 | damnms |
| 0170 | wifi: mt76: mt7615: let the MT6789 sleep | damnms |
| 0171 | wifi: mt76: mt7615: look for known networks on the MT6789 | damnms |
| 0172 | wifi: mt76: mt7615: give every peer of the MT6789 its own number | damnms |
| 0173 | wifi: mt76: mt7615: use channel contexts for the MT6789 | damnms |
| 0174 | wifi: mt76: mt7615: add AP mode for the MT6789 | damnms |
| 0175 | wifi: mt76: mt7615: add Wi-Fi Direct for the MT6789 | damnms |

### 0176–0181 devicetree

Status: **gaps, see text**. Goes after all bindings. Split it: a minimal board first, then one patch per function. 0178 and 0179 were measured on the tablet. The states of 0180 saved nothing there, the tablet hardly ever entered them. `local` switches the idle states off by default. The latencies come from the vendor kernel.

Apply first: 0041, 0048, 0050, 0065, 0074, 0115, 0116, 0159

Lists: `devicetree@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0176 | dt-bindings: arm: mediatek: Add Xiaomi Redmi Pad | damnms |
| 0177 | arm64: dts: mediatek: Add MT6789 | damnms |
| 0178 | arm64: dts: mediatek: mt6789: Add the MCUSYS off idle state | damnms |
| 0179 | arm64: dts: mediatek: mt6789: Add the system suspend idle state | damnms |
| 0180 | arm64: dts: mediatek: mt6789: Add the system idle states | damnms |
| 0181 | arm64: dts: mediatek: Add Xiaomi Redmi Pad | damnms |

### 0182–0185 analog audio on USB-C

Status: **gaps, see text**. Tested in QEMU with simulated chips. On the tablet the switch goes to audio and back to USB, not tested with an adapter. The differences of the ET7480 and the DIO4480 come from the vendor kernel, no data sheet is public. The chip on the tablet has the ID 0x49, its maker is unknown.

Apply first: 0039, 0092

Lists: `devicetree@vger.kernel.org`, `linux-usb@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0182 | dt-bindings: usb: fcs,fsa4480: Add ETEK ET7480 | damnms |
| 0183 | usb: typec: fsa4480: Add support for ET7480 and DIO4480 | damnms |
| 0184 | usb: typec: wusb3801: Go on without the switches of the connector | damnms |
| 0185 | usb: typec: wusb3801: Switch the connector for audio adapters | damnms |

### 0186–0188 accessory detection of the PMIC

Status: **gaps, see text**. Tested in QEMU with a simulated PMIC. On the tablet it sees the open line without an adapter, not tested with headphones. Only for boards with the analog audio on USB-C; a 3.5 mm jack needs the plug detection of the unit, which is missing.

Works only with: 0001, 0002

Lists: `devicetree@vger.kernel.org`, `linux-sound@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0186 | dt-bindings: sound: Add the MediaTek MT6358 accessory detection | damnms |
| 0187 | ASoC: codecs: Add a driver for the MT6358 accessory detection | damnms |
| 0188 | mfd: mt6397: Add the accessory detection of the MT6358 | damnms |

### 0189–0190 headset jack of the sound card

Status: **gaps, see text**. On the tablet Android follows a report from a test module, for playback and recording. Not tested with headphones.

Apply first: 0144–0148

Works only with: 0182–0188

Lists: `devicetree@vger.kernel.org`, `linux-sound@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0189 | ASoC: dt-bindings: mediatek,mt6789-mt6366: Add the accessory detection | damnms |
| 0190 | ASoC: mediatek: mt6789-mt6366: Add a headset jack | damnms |

### 0191–0193 devicetree for headphones and proximity sensor

Status: **gaps, see text**. Tested on the tablet, the headphones without an adapter. The electrodes of the proximity sensor come from a table in the vendor firmware, each has values of its own; how they change with a hand was not tested. The driver reports the difference to a running average, so a single read gives 0; with an event switched on the chip stays awake and the values move. Nothing uses them yet.

Apply first: 0176–0181 and what they need, 0182, 0186, 0189

Lists: `devicetree@vger.kernel.org`, `linux-iio@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0191 | arm64: dts: mediatek: mt8781-xiaomi-yunluo: Add headphones | damnms |
| 0192 | dt-bindings: iio: proximity: semtech,sx9324: Add SX9325 | damnms |
| 0193 | arm64: dts: mediatek: mt8781-xiaomi-yunluo: Add the proximity sensor | damnms |

## Series local

Not for mainline.

| Patch | Subject | Author | Reason |
|---|---|---|---|
| 0001 | arm64: Build a devicetree into the kernel image | damnms | The bootloader passes its own devicetree. Goes away with a bootloader that loads ours. |
| 0002 | arm64: Hand the bootloader's serial number to the embedded tree | damnms | Belongs to the patch before. On in the daily version only. |
| 0003 | scsi: ufs: Guard the flash of the tablet against writes | damnms | Protects the bootloader and the calibration data while testing. Off by default, see `BUILDING.md`. |
| 0004 | scsi: ufs: Let SECURITY PROTOCOL commands through to the RPMB | damnms | An exception to the write guard for the TEE, off by default. |
| 0005 | misc: Add a wakeup timer for suspend tests | damnms | Test aid. Adds the option `YUNLUO_TEST`, which this and the next three patches need. The daily version is built without it. |
| 0006 | watchdog: mtk_wdt: Allow the watchdog to run during suspend | damnms | Test aid for hangs in system sleep. |
| 0007 | pmdomain: mediatek: Log switching of the power domains | damnms | Test aid, off by default. |
| 0008 | drm/mediatek: Add a dry run of the modeset | damnms | Test aid. |
| 0009 | soc: mediatek: Add switches for the deep sleep of yunluo | damnms | Turns each step on or off. A to D have passed on the tablet and are on by default. Drop it after some weeks of daily use. |
| 0010 | power: supply: xiaomi-yunluo-battery: Add simulated temperatures | damnms | Test aid for the limits of the battery driver. |
| 0011 | power: supply: bq25890: Add a 9 V input for the SY6970 | damnms | Tried on the tablet with one power supply. Off by default. |
| 0012 | power: supply: xiaomi-yunluo-battery: Add a switch for 9 V input | damnms | As above. |
| 0013 | dt-bindings: display: Describe the switched bias of the Xiaomi Redmi Pad | damnms | For the next patch. |
| 0014 | drm/panel: xiaomi-l83: Allow to switch the panel off completely | damnms | Off by default. Saves little power. |
| 0015 | dt-bindings: soc: mediatek: Add MT6789 CONNSYS, BTIF, and Wi-Fi bindings | sysretq0 | For the driver of the vendor for the connectivity subsystem, which is out of tree. The open drivers have bindings in `mainline`. |
| 0016 | arm64: dts: mediatek: mt8781-xiaomi-yunluo: Add the CONNSYS nodes | damnms | As above. |
| 0017 | arm64: dts: mediatek: mt8781-xiaomi-yunluo: Add a command line | damnms | Command line for the systems on this tablet. |
| 0018 | dt-bindings: firmware: Add the Microtrust TEE | damnms | For the next patch. |
| 0019 | arm64: dts: mediatek: mt8781-xiaomi-yunluo: Add the Microtrust TEE | damnms | The driver is the one of the vendor and stays out of tree. |
| 0020 | arm64: dts: mediatek: mt8781-xiaomi-yunluo: Add a variant with mt76 | damnms | A second tree with the nodes for the open radio drivers of `mainline`. The board tree has those for the driver of the vendor. When that is gone, the nodes belong into the board tree. |

## Series android

Not for mainline. 0001 to 0003 come from the Android common kernel.

| Patch | Subject | Author |
|---|---|---|
| 0001 | ANDROID: usb: gadget: configfs: Add Uevent to notify userspace | Lee Jones |
| 0002 | ANDROID: mm/memfd-ashmem-shim: Introduce shim layer | Isaac J. Manjarres |
| 0003 | ANDROID: mm: shmem: Use memfd-ashmem-shim ioctl handler | Isaac J. Manjarres |
| 0004 | ANDROID: dm-inlinecrypt: Also register the target as default-key | damnms |
