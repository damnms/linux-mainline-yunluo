# Kernel patches for the Xiaomi Redmi Pad (yunluo)

227 patches on top of Linux 7.4 (`87b69755cfd3`), in three series that apply one after the other:

| Series | Patches | Content |
|---|---|---|
| `mainline/` | 200 | fixes, MT6789 support, new drivers, devicetree; in the form the kernel asks for |
| `local/` | 21 | workarounds and test aids that make sense only here |
| `android/` | 6 | patches of the Android common kernel and one for Android |

Nothing of this has been sent to anybody. `BUILDING.md` tells how to build and start the kernel.

To apply them:

```
git switch -c yunluo v7.4
git am patches-yunluo/mainline/*.patch patches-yunluo/local/*.patch patches-yunluo/android/*.patch
```

`werkzeuge/serie.py` checks that the series result in `bau/linux`, `serie.py holen` brings `bau/linux` to the state of the series, `serie.py schreiben` writes the files here from the branches `yunluo-7.4-v25-mainline`, `yunluo-7.4-v25-local` and `yunluo-7.4-v25` (everything) of the kernel repository.

## Taking only some of them

The patches of `mainline/` are sorted into groups, first the fixes, then the support for the MT6789. Every group is one topic and has a section below.

- A group applies to v7.4 and builds there without the rest of the series. If it needs patches of other groups, `Apply first` names all of them. Example for the 60 Hz of the display:

  ```
  cd patches-yunluo/mainline
  git am 0028-* 0030-* 0031-* 0032-* 0120-* 0121-* 0122-* 0124-* 0125-*
  ```

- 0001–0048 do not need the MT6789. Each of these groups applies to v7.4 alone.
- Inside a group keep the order. Bindings come before the driver that uses them.
- `Works only with` names patches which the group does not need to build, but to do something useful on this tablet.
- A corrected fault is corrected in the patch that brought it in. No patch of `mainline/` repairs an earlier one.

## Checks

- Every one of the 227 states builds on its own, with `W=1` and without a new warning in the files it changes, except for a wrong comment in `xt_quota2.c` of the Android common kernel (GCC, `bau/yunluo.config` with the drivers of all patches switched on).
- Every group of `mainline/` was applied to v7.4 with nothing but the patches under `Apply first`; an earlier state of the series was also built that way, for the devicetree with the `dtb`.
- In `qemu/` the driver tests passed with this series, except `hotspot-test.py`, which passed with an earlier state. The tests cover drivers with modelled hardware, not the tablet itself. No test there covers the video decoder. The open WiFi driver is covered by `hotspot-test.py` only, and the source of its simulated radio, `funk-emu`, is not in this repository.
- On the tablet this series ran start, sleep, charging at a computer, WiFi scan, both cameras, H.264 recording and the decoders for H.264, HEVC and VP9. Hotspot and Bluetooth ran with an earlier state.
- `dt_binding_check` for all changed bindings and `dtbs_check` for both trees of the tablet report nothing.
- `checkpatch.pl --strict` for `mainline/` and `local/`: the own patches lack the `Signed-off-by`, only a human can give it. New drivers lack an entry in `MAINTAINERS` for the same reason (`FILE_PATH_CHANGES`). What else is left is on purpose or wrong:
  - `mainline/0059`, `BIT_MACRO`: the new flag is written like the twelve above it.
  - `local/0018`, `LONG_LINE`: the command line is one string.
  - `local/0021`, `UNDOCUMENTED_DT_STRING`: `restricted-dma-pool` is documented in dt-schema, not in the kernel.
- The code of others in `android/` is unchanged, also in its style.
- Each patch with code in `mainline/` that is not by sysretq0 says what was tested on the tablet. "An earlier version was tested" means that the patch has changed since then and has not run on the tablet again.

## Authors and origin

- Patches of sysretq0 come from <https://github.com/sysretq0/advan-x1-mainline> and keep author, date and `Signed-off-by`. sysretq0 signed the original only. Lines in brackets behind the `Signed-off-by` say what was squashed, split, corrected or written anew, and what of it was tested. Corrections are folded in, because a patch that is known to be wrong cannot be sent. New functions, such as C-PHY, HEVC and VP9, are patches of their own.
- To see what was changed, compare with the repository of sysretq0. The largest changes are in 0133 (video decoder), 0121 (DSI) and 0050 (clocks).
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

**Fixes, 0001–0048**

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

### 0004–0011 hi846 fixes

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
| 0011 | media: i2c: hi846: Do not warn about a 24 MHz clock | damnms |

### 0012–0014 gc08a3 fixes

Status: **ready for a human review**.

Lists: `devicetree@vger.kernel.org`, `linux-media@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0012 | media: i2c: gc08a3: Report the full pixel array as default crop | damnms |
| 0013 | media: i2c: gc08a3: Report the real pixel rate | damnms |
| 0014 | dt-bindings: media: gc08a3: Allow the common video interface properties | damnms |

### 0015–0017 panfrost power

Status: **ready for a human review**. 0017 stands alone and needs a test on another SoC.

Lists: `dri-devel@lists.freedesktop.org`

| Patch | Subject | Author |
|---|---|---|
| 0015 | drm/panfrost: Fix system resume without operating points | damnms |
| 0016 | drm/panfrost: Resume at the rate devfreq chose last | damnms |
| 0017 | drm/panfrost: Do not keep the clocks prepared all the time | damnms |

### 0018 cpuidle

Status: **ready for a human review**. Expect the question whether the idle core should do this.

Lists: `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0018 | cpuidle: psci: Wait for an interrupt when the firmware refuses a state | damnms |

### 0019 musb receive fix

Status: **ready for a human review**. The most important fix of this series: data to the tablet got lost over USB. Tested with adb and MTP on the MediaTek glue in PIO mode only; ask for a test on a board with DMA.

Lists: `linux-usb@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0019 | usb: musb: gadget: Keep a packet that came before its request | damnms |

### 0020–0022 musb gadget

Status: **gaps, see text**. Tested with the MediaTek glue only. 0022 adds a wakeup source for every musb gadget and needs a discussion.

Lists: `linux-usb@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0020 | usb: musb: Tell the gadget driver about the disconnect on suspend | damnms |
| 0021 | usb: musb: gadget: Go back to device mode when a gadget starts | damnms |
| 0022 | usb: musb: gadget: Keep the system awake while a host is active | damnms |

### 0023 MT6358 line output

Status: **gaps, see text**. Works on the tablet. The headphone output shares the code and could not be tested.

Lists: `linux-sound@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0023 | ASoC: codecs: mt6358: Power the line output up on its own | damnms |

### 0024–0025 MT8186 audio

Status: **ready for a human review**.

Lists: `linux-sound@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0024 | ASoC: mediatek: mt8186: Leave the unused audio gates alone at boot | damnms |
| 0025 | ASoC: mediatek: mt8186: Cache AFE_AUD_PAD_TOP | damnms |

### 0026 IOMMU reserved regions

Status: **gaps, see text**. Works for a page table that does not exist yet by refusing the first mapping. The core may want to solve that itself.

Lists: `iommu@lists.linux.dev`

| Patch | Subject | Author |
|---|---|---|
| 0026 | iommu/mediatek: Honour reserved regions of the devicetree | damnms |

### 0027 IOMMU resume

Status: **patches of sysretq0, needs their agreement**.

Lists: `iommu@lists.linux.dev`

| Patch | Subject | Author |
|---|---|---|
| 0027 | iommu/mediatek: Restore IOMMU registers even when wr_len_ctrl is zero | sysretq0 |

### 0028–0029 display color and page flip

Status: **ready for a human review**. 0028 concerns MediaTek SoCs without shadow registers and CMDQ in the display driver and was tested on MT6789 only. 0029 was found by reading the code and is only built.

Lists: `dri-devel@lists.freedesktop.org`

| Patch | Subject | Author |
|---|---|---|
| 0028 | drm/mediatek: Do not finish a page flip that came too late | damnms |
| 0029 | drm/mediatek: Load the color tables again after a modeset | damnms |

### 0030–0033 display power and probe

Status: 0031: **ready for a human review**. The others: **patches of sysretq0, needs their agreement**. All change every SoC and were tested on MT6789 only.

Lists: `dri-devel@lists.freedesktop.org`

| Patch | Subject | Author |
|---|---|---|
| 0030 | drm/mediatek: Do not let the first component take a background input | sysretq0 |
| 0031 | drm/mediatek: dsi: Register the DSI host last | damnms |
| 0032 | drm/mediatek: dsi: Hold the power domain while the host is on | sysretq0 |
| 0033 | drm/mediatek: Defer probe until disp-mutex device is bound | sysretq0 |

### 0034–0039 ktz8866

Status: **ready for a human review**.

Lists: `dri-devel@lists.freedesktop.org`, `linux-fbdev@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0034 | backlight: ktz8866: Restrict the writable registers | damnms |
| 0035 | backlight: ktz8866: Keep the backlight of the bootloader on | damnms |
| 0036 | backlight: ktz8866: Support max-brightness and default-brightness | damnms |
| 0037 | backlight: ktz8866: Support brightness-levels | damnms |
| 0038 | dt-bindings: backlight: kinetic,ktz8866: Add cooling cells | damnms |
| 0039 | backlight: ktz8866: Limit the brightness when the device is warm | damnms |

### 0040–0041 bq25890

Status: **ready for a human review**.

Lists: `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0040 | power: supply: bq25890: Refuse negative values | damnms |
| 0041 | power: supply: bq25890: Register the charger with its firmware node | damnms |

### 0042 clock muxes

Status: **ready for a human review**.

Lists: `linux-clk@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0042 | clk: mediatek: clk-mux: Switch gated muxes while both parents run | damnms |

### 0043 I2C bus supply

Status: **ready for a human review**. With a USB-C controller on the bus the driver takes the 5 V output of the port for the supply of the bus.

Lists: `linux-i2c@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0043 | i2c: mediatek: Take the bus supply only from the controller node | damnms |

### 0044 wusb3801 VBUS

Status: **gaps, see text**. Host mode ran only with simulated chips.

Lists: `linux-usb@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0044 | usb: typec: wusb3801: Fix the use count of the VBUS regulator | damnms |

### 0045 LVTS start

Status: **ready for a human review**. It changes all SoCs and was tested on MT6789 only. LVTS fixes of another author from December 2026 touch the same lines.

Lists: `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0045 | thermal/drivers/mediatek/lvts: Connect to all controllers before starting | damnms |

### 0046 T-PHY debugfs files

Status: **ready for a human review**. Tested on MT6789 only.

Lists: `linux-phy@lists.infradead.org`

| Patch | Subject | Author |
|---|---|---|
| 0046 | phy: mediatek: tphy: Create the debugfs files only once | damnms |

### 0047 SoC information

Status: **ready for a human review**. Tested on MT6789 only.

Lists: `linux-mediatek@lists.infradead.org`

| Patch | Subject | Author |
|---|---|---|
| 0047 | soc: mediatek: mtk-socinfo: Stay silent without the fuse cells | damnms |

### 0048 UFS adapt type

Status: **ready for a human review**. Tested on MT6789 only.

Lists: `linux-scsi@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0048 | scsi: ufs: mediatek: Set the adapt type only since UniPro 1.8 | damnms |

**Support for the MT6789 and the tablet, 0049–0200**

### 0049–0055 clocks

Status: **overlaps with posted work**: another author posted MT6789 clock drivers in July 2025, [v1](https://lkml.indiana.edu/hypermail/linux/kernel/2507.2/04439.html), [v2](https://lists.infradead.org/pipermail/linux-mediatek/2025-July/095733.html). Agree on one set first.

Lists: `devicetree@vger.kernel.org`, `linux-clk@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0049 | dt-bindings: clock: mediatek: Add MT6789 clock and reset bindings | sysretq0 |
| 0050 | clk: mediatek: Add MT6789 core clock drivers | sysretq0 |
| 0051 | clk: mediatek: Add MT6789 IMP I2C wrapper clock driver | sysretq0 |
| 0052 | clk: mediatek: Add MT6789 MMSYS clock driver | sysretq0 |
| 0053 | clk: mediatek: Add MT6789 MFGCFG clock driver | sysretq0 |
| 0054 | dt-bindings: clock: mediatek: Add MT6789 multimedia clock controller compatibles | sysretq0 |
| 0055 | clk: mediatek: Add MT6789 multimedia subsystem clock drivers | sysretq0 |

### 0056–0057 pin controller

Status: **patches of sysretq0, needs their agreement**.

Lists: `devicetree@vger.kernel.org`, `linux-gpio@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0056 | dt-bindings: pinctrl: mediatek: Add MT6789 pinctrl bindings | sysretq0 |
| 0057 | pinctrl: mediatek: Add MT6789 pinctrl driver | sysretq0 |

### 0058–0060 power domains

Status: **patches of sysretq0, needs their agreement**. 0059 changes the core and needs its own discussion.

Lists: `devicetree@vger.kernel.org`, `linux-pm@vger.kernel.org`, `mfd@lists.linux.dev`

| Patch | Subject | Author |
|---|---|---|
| 0058 | dt-bindings: power: mediatek: Add MT6789 power domains | sysretq0 |
| 0059 | pmdomain: core: Let a domain stay off when a device is attached | sysretq0 |
| 0060 | pmdomain: mediatek: Add MT6789 power domains support | sysretq0 |

### 0061–0062 PMIC wrapper

Status: **overlaps with posted work**. [Version 7 of another series](https://patchwork.kernel.org/series/1232616/) for MT6789 is under review.

Lists: `devicetree@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0061 | dt-bindings: soc: mediatek: pwrap: Add MT6789 compatible | sysretq0 |
| 0062 | soc: mediatek: pwrap: Add MT6789 PMIC wrapper support | sysretq0 |

### 0063–0064 SPI

Status: **overlaps with posted work**. The binding is under review from another author, message ID `20261127030542.11696-1`.

Lists: `devicetree@vger.kernel.org`, `linux-spi@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0063 | dt-bindings: spi: mediatek: Add MT6789 compatible | sysretq0 |
| 0064 | spi: spi-mt65xx: Add MT6789 SPI support | sysretq0 |

### 0065–0066 I2C

Status: **patches of sysretq0, needs their agreement**.

Lists: `devicetree@vger.kernel.org`, `linux-i2c@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0065 | dt-bindings: i2c: mt65xx: Add MT6789 compatible | sysretq0 |
| 0066 | i2c: mt65xx: Add MT6789 I2C support | sysretq0 |

### 0067 infracfg

Status: **ready for a human review**. The bit is known from MT8192 and the vendor kernel, there is no public description.

Lists: only the common lists

| Patch | Subject | Author |
|---|---|---|
| 0067 | soc: mediatek: mtk-infracfg: Disable the GPU ACP path on MT6789 | damnms |

### 0068–0072 MMSYS and mutex

Status: **patches of sysretq0, needs their agreement**.

Lists: `devicetree@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0068 | dt-bindings: arm: mediatek: mmsys: Add MT6789 compatible | sysretq0 |
| 0069 | soc: mediatek: mmsys: Add MT6789 MMSYS support | sysretq0 |
| 0070 | dt-bindings: soc: mediatek: mutex: Add MT6789 compatible | sysretq0 |
| 0071 | soc: mediatek: mutex: Add MT6789 display mutex support | sysretq0 |
| 0072 | soc: mediatek: mutex: Defer when mutex device is not probed yet | sysretq0 |

### 0073–0076 SMI and IOMMU

Status: **patches of sysretq0, needs their agreement**.

Lists: `devicetree@vger.kernel.org`, `iommu@lists.linux.dev`

| Patch | Subject | Author |
|---|---|---|
| 0073 | dt-bindings: memory: mediatek: Add MT6789 SMI compatibles | sysretq0 |
| 0074 | memory: mtk-smi: Allow several upstream links and init registers of sub-commons | sysretq0 |
| 0075 | memory: mtk-smi: Add MT6789 SMI support | sysretq0 |
| 0076 | iommu/mediatek: Add MT6789 IOMMU support | sysretq0 |

### 0077–0080 GPU

Status: The compatible: **patches of sysretq0, needs their agreement**. The voltage fuses: **gaps, see text**, checked outside the kernel only. A fuse can only lower the voltage of the table; one that asks for more is ignored, because the table is meant to be enough for every chip. Expect the question whether they belong into the OPP core.

Lists: `devicetree@vger.kernel.org`, `dri-devel@lists.freedesktop.org`

| Patch | Subject | Author |
|---|---|---|
| 0077 | dt-bindings: gpu: mali-bifrost: Add MT6789 compatible | sysretq0 |
| 0078 | dt-bindings: gpu: mali-bifrost: Add the voltage fuses of MT6789 | damnms |
| 0079 | drm/panfrost: Add MT6789 Mali-G57 MC2 compatible | sysretq0 |
| 0080 | drm/panfrost: Use the voltage fuses of MT6789 | damnms |

### 0081–0087 fuses and thermal sensors

Status: **patches of sysretq0, needs their agreement**. 0087 does nothing on SoCs that keep the registers during sleep, which was seen on MT6789 only. LVTS fixes of another author from December 2026 touch the same lines.

Apply first: 0045

Lists: `devicetree@vger.kernel.org`, `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0081 | dt-bindings: nvmem: mediatek: efuse: Add MT6789 compatible | sysretq0 |
| 0082 | dt-bindings: thermal: mediatek: lvts: Add MT6789 support | sysretq0 |
| 0083 | thermal/drivers/mediatek/lvts: Add per-SoC zero-MSR guard and start settle delay | sysretq0 |
| 0084 | thermal/drivers/mediatek/lvts: Support the calibration with the RC counter | sysretq0 |
| 0085 | thermal/drivers/mediatek/lvts: Support the reset by the hardware | sysretq0 |
| 0086 | thermal/drivers/mediatek/lvts: Add MT6789 support | sysretq0 |
| 0087 | thermal/drivers/mediatek/lvts: Restore the domain after deep sleep | damnms |

### 0088–0090 MMC, UFS and watchdog bindings

Status: **patches of sysretq0, needs their agreement**. They go to three subsystems.

Lists: `devicetree@vger.kernel.org`, `linux-mmc@vger.kernel.org`, `linux-scsi@vger.kernel.org`, `linux-watchdog@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0088 | dt-bindings: mmc: mtk-sd: Add MT6789 compatible | sysretq0 |
| 0089 | scsi: ufs: dt-bindings: mediatek,ufs: Add MT6789 compatible | sysretq0 |
| 0090 | dt-bindings: watchdog: mediatek: Add MT6789 compatible and reboot-mode | sysretq0 |

### 0091–0093 timer and random numbers

Status: **ready for a human review**.

Lists: `devicetree@vger.kernel.org`, `linux-crypto@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0091 | dt-bindings: timer: mediatek,timer: Add MT6789 compatible | damnms |
| 0092 | dt-bindings: rng: mtk-rng: Add MT6789 | damnms |
| 0093 | hwrng: mtk - Support MT6789 | damnms |

### 0094 keypad binding

Status: **ready for a human review**.

Lists: `devicetree@vger.kernel.org`, `linux-input@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0094 | dt-bindings: input: mediatek,mt6779-keypad: Add MT6789 | damnms |

### 0095–0098 USB PHY and controller

Status: 0097: **ready for a human review**. The others: **patches of sysretq0, needs their agreement**.

Lists: `devicetree@vger.kernel.org`, `linux-phy@lists.infradead.org`, `linux-usb@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0095 | dt-bindings: phy: mediatek,tphy: Add MT6789 compatible | sysretq0 |
| 0096 | phy: mediatek: tphy: Add MT6789 USB2 PHY wakeup and OTG session forcing | sysretq0 |
| 0097 | phy: mediatek: tphy: Put the USB2 PHY of MT6789 into suspend when off | damnms |
| 0098 | dt-bindings: usb: mediatek,musb: Add MT6789 compatible | sysretq0 |

### 0099–0103 USB host

Status: **gaps, see text**. The port controller works as a device on the tablet, host mode only with simulated chips. 0102 and 0103 change MT2701, MT7623 and MT8516, too.

Apply first: 0044

Works only with: 0043

Lists: `devicetree@vger.kernel.org`, `linux-usb@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0099 | dt-bindings: usb: mediatek,musb: Allow a connector of another device | damnms |
| 0100 | usb: typec: wusb3801: Tell the USB controller its role | damnms |
| 0101 | usb: musb: Add a way for role switches to change the role | damnms |
| 0102 | usb: musb: mediatek: Do not change the role through the sysfs file | damnms |
| 0103 | usb: musb: mediatek: Fix the role switch | damnms |

### 0104–0106 USB during system sleep

Status: **gaps, see text**. Works on the tablet; wakeup by cable is untested. 0104 is tested with 50 sleeps with the 26 MHz oscillator off.

Apply first: 0044, 0100–0103

Lists: `devicetree@vger.kernel.org`, `linux-usb@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0104 | usb: musb: mediatek: Support system sleep | damnms |
| 0105 | dt-bindings: usb: wusb3801: Allow wakeup-source | damnms |
| 0106 | usb: typec: wusb3801: Handle a changed port after the system resume | damnms |

### 0107–0110 MIPI TX PHY

Status: D-PHY: **patches of sysretq0, needs their agreement**. C-PHY: **ready for a human review**.

Lists: `devicetree@vger.kernel.org`, `dri-devel@lists.freedesktop.org`, `linux-phy@lists.infradead.org`

| Patch | Subject | Author |
|---|---|---|
| 0107 | dt-bindings: phy: mediatek: dsi-phy: Add MT6789 compatible | sysretq0 |
| 0108 | phy: mediatek: mipi-dsi: Add MT6789 MIPI-TX PHY support | sysretq0 |
| 0109 | dt-bindings: phy: mediatek,dsi-phy: Add phy-type for C-PHY | damnms |
| 0110 | phy: mediatek: mipi-dsi: Support C-PHY on MT6789 | damnms |

### 0111–0122 display pipeline

Status: **patches of sysretq0, needs their agreement**, except 0112 and 0113: **ready for a human review**. 0122 is unused on this tablet.

Apply first: 0030–0032, 0049

Lists: `devicetree@vger.kernel.org`, `dri-devel@lists.freedesktop.org`

| Patch | Subject | Author |
|---|---|---|
| 0111 | dt-bindings: display: mediatek: Add MT6789 compatibles | sysretq0 |
| 0112 | dt-bindings: display: mediatek: ovl: Add memory-region | damnms |
| 0113 | dt-bindings: display: mediatek: ovl: Add resets and the MT6789 reset ID | damnms |
| 0114 | drm/mediatek: ovl: Add support for MT6789 | sysretq0 |
| 0115 | drm/mediatek: rdma: Add support for MT6789 | sysretq0 |
| 0116 | drm/mediatek: color: Add support for MT6789 | sysretq0 |
| 0117 | drm/mediatek: ccorr: Add support for MT6789 | sysretq0 |
| 0118 | drm/mediatek: aal: Add support for MT6789 | sysretq0 |
| 0119 | drm/mediatek: gamma: Add support for MT6789 | sysretq0 |
| 0120 | drm/mediatek: Add MT6789 display pipeline support | sysretq0 |
| 0121 | drm/mediatek: dsi: Add support for MT6789 | sysretq0 |
| 0122 | drm/mediatek: Support DSC 1.1 for DSI panels | sysretq0 |

### 0123–0124 DSI C-PHY

Status: **gaps, see text**. 0124 calculates the timing in its own file. `mediatek,cphy-hs-trail` needs an opinion from the binding maintainers: it is a property of the panel.

Apply first: 0030–0032, 0120–0122

Lists: `devicetree@vger.kernel.org`, `dri-devel@lists.freedesktop.org`

| Patch | Subject | Author |
|---|---|---|
| 0123 | dt-bindings: display: mediatek: dsi: Add mediatek,cphy-hs-trail | damnms |
| 0124 | drm/mediatek: dsi: Support C-PHY on MT6789 | damnms |

### 0125 60 Hz

Status: **ready for a human review**. Works on the tablet, 150 switches without a message; brightness and flicker not judged by eye. Only on for MT6789.

Apply first: 0028, 0030–0032, 0120–0122, 0124

Lists: `dri-devel@lists.freedesktop.org`

| Patch | Subject | Author |
|---|---|---|
| 0125 | drm/mediatek: Change the refresh rate without a modeset | damnms |

### 0126–0127 panel

Status: **gaps, see text**. Support for the chip exists in `panel-novatek-nt36523.c`; the patch says why this is a driver of its own, expect the question again. The two panels of the vendor `0x44` were only compared with the tables of the vendor kernel in QEMU.

Lists: `devicetree@vger.kernel.org`, `dri-devel@lists.freedesktop.org`

| Patch | Subject | Author |
|---|---|---|
| 0126 | dt-bindings: display: panel: Add the Xiaomi Redmi Pad panels | damnms |
| 0127 | drm/panel: Add driver for the Xiaomi Redmi Pad panels | damnms |

### 0128–0131 touchscreen

Status: **gaps, see text**. NT36xxx drivers of other authors were posted several times and not merged: [v10 for I2C](https://lore.kernel.org/lkml/20230808-topic-nt36xxx-v10-1-dd135dfa0b5e@linaro.org/T/), [RFC for SPI](https://patchwork.kernel.org/project/linux-input/cover/20241015-nt36xxx-v1-0-3919d0bffee6@gmail.com/). Look for a common driver first. The firmware is not in linux-firmware. 0130 and 0131 wake the tablet by a double tap, tested on the tablet. Only the panel patch in `local/` makes use of `keep_power`; without it the panel stays powered anyway.

Lists: `devicetree@vger.kernel.org`, `dri-devel@lists.freedesktop.org`, `linux-input@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0128 | dt-bindings: input: touchscreen: Add Novatek NT36523 | damnms |
| 0129 | Input: Add driver for the Novatek NT36523 touch controller | damnms |
| 0130 | drm/panel: Let a follower keep the panel powered | damnms |
| 0131 | Input: nt36523 - wake up on a double tap | damnms |

### 0132–0135 video decoder

Status: 0132, 0133: **patches of sysretq0, needs their agreement**. 0134, 0135: **gaps, see text**. The checks of the stream and system sleep are tested in QEMU only. Needs reports of `v4l2-compliance` and `fluster`. HEVC and VP9 have no documentation as a source. Expect the question why this is not part of the existing `vcodec/decoder`.

Lists: `devicetree@vger.kernel.org`, `linux-media@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0132 | dt-bindings: media: Add MediaTek MT6789 stateless video decoder | sysretq0 |
| 0133 | media: mediatek: Add MT6789 stateless H.264 video decoder driver | sysretq0 |
| 0134 | media: mediatek: mt6789-vdec: Add HEVC | damnms |
| 0135 | media: mediatek: mt6789-vdec: Add VP9 | damnms |

### 0136–0137 H.264 encoder

Status: **gaps, see text**. Works on the tablet up to 1080p. The register values come from recordings of the driver of the vendor.

Apply first: 0133–0135

Lists: `devicetree@vger.kernel.org`, `linux-media@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0136 | dt-bindings: media: Add MediaTek MT6789 video encoder | damnms |
| 0137 | media: mediatek: Add MT6789 H.264 encoder driver | damnms |

### 0138–0140 SY6970 charger

Status: **gaps, see text**. The charge behaviour as a kernel internal interface needs a discussion.

Lists: `devicetree@vger.kernel.org`, `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0138 | dt-bindings: power: supply: bq25890: Add Silergy SY6970 | damnms |
| 0139 | power: supply: bq25890: Let a battery driver stop the charging | damnms |
| 0140 | power: supply: bq25890: Add support for the Silergy SY6970 | damnms |

### 0141–0143 USB port type

Status: **gaps, see text**. The detection works on the tablet at a computer and with one charger. 0141 adds a PHY mode for one user, expect a discussion.

Apply first: 0041, 0138–0140

Lists: `devicetree@vger.kernel.org`, `linux-phy@lists.infradead.org`, `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0141 | phy: mediatek: tphy: Let a charger use the USB data lines | damnms |
| 0142 | dt-bindings: power: supply: bq25890: Describe the way of D+ and D- | damnms |
| 0143 | power: supply: bq25890: Find out the USB port type with the SY6970 | damnms |

### 0144–0145 SY6970 boost mode

Status: **gaps, see text**. Tested only with simulated chips.

Apply first: 0041, 0138–0143

Lists: `devicetree@vger.kernel.org`, `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0144 | dt-bindings: power: supply: bq25890: Add the VBUS regulator | damnms |
| 0145 | power: supply: bq25890: Allow the boost mode of the SY6970 | damnms |

### 0146–0147 battery

Status: **gaps, see text**. A driver for one tablet, its node describes no single chip. Expect the request to use generic parts. Cold and heat were only simulated, the check of the counter against the charger is open.

Lists: `devicetree@vger.kernel.org`, `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0146 | dt-bindings: power: supply: Add the Xiaomi Redmi Pad battery | damnms |
| 0147 | power: supply: Add driver for the Xiaomi Redmi Pad battery | damnms |

### 0148–0150 SIA8159 amplifier

Status: **gaps, see text**. No datasheet. The register values are those of one board.

Lists: `devicetree@vger.kernel.org`, `linux-sound@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0148 | dt-bindings: vendor-prefixes: Add SI-IN | damnms |
| 0149 | ASoC: dt-bindings: Add SI-IN SIA8159 | damnms |
| 0150 | ASoC: codecs: Add driver for the SI-IN SIA8159 amplifier | damnms |

### 0151–0155 audio front end and sound card

Status: **gaps, see text**. Partly based on work of sysretq0.

Lists: `devicetree@vger.kernel.org`, `linux-sound@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0151 | ASoC: dt-bindings: mt8186-afe-pcm: Add MT6789 | damnms |
| 0152 | ASoC: mediatek: mt8186: Move what depends on the SoC to match data | damnms |
| 0153 | ASoC: mediatek: mt8186: Support the audio front end of MT6789 | damnms |
| 0154 | ASoC: dt-bindings: mediatek: Add MT6789 with MT6366 sound card | damnms |
| 0155 | ASoC: mediatek: mt8186: Add machine driver for MT6789 with MT6366 | damnms |

### 0156–0157 camera interface

Status: **gaps, see text**. Photos and recordings with both cameras work on the tablet, streaming across system sleep was tested in QEMU only. A debugfs file shows the registers. Needs a report of `v4l2-compliance`. MediaTek's SENINF and CAMSV drivers for MT8365 (ISP 3.0) were posted, but are not in this tree; compare first.

Lists: `devicetree@vger.kernel.org`, `linux-media@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0156 | dt-bindings: media: Add MediaTek MT6789 camera interface | damnms |
| 0157 | media: mediatek: Add MT6789 camera interface driver | damnms |

### 0158–0159 accelerometer

Status: **gaps, see text**. Tested with a variant only, which has no public data sheet. FIFO and events are missing. The step counter of the chip is missing: it needs a configuration file of Bosch, and none with a license is known for the ID `0x10`.

Lists: `devicetree@vger.kernel.org`, `linux-iio@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0158 | dt-bindings: iio: accel: Add Bosch BMA422 | damnms |
| 0159 | iio: accel: Add driver for Bosch BMA4xx | damnms |

### 0160–0161 light sensor

Status: **gaps, see text**. Illuminance is not compared with a light meter. `bu27034` is a close relative; expect the question about a common driver.

Lists: `devicetree@vger.kernel.org`, `linux-iio@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0160 | dt-bindings: iio: light: Add ROHM BU27030 | damnms |
| 0161 | iio: light: Add driver for ROHM BU27030 | damnms |

### 0162–0163 RTC base year

Status: **gaps, see text**. `start-year` exists and does something else. Expect an objection against a second property.

Lists: `devicetree@vger.kernel.org`, `linux-pm@vger.kernel.org`, `linux-rtc@vger.kernel.org`, `mfd@lists.linux.dev`

| Patch | Subject | Author |
|---|---|---|
| 0162 | dt-bindings: mfd: mediatek,mt6397: Add mediatek,base-year to the RTC | damnms |
| 0163 | rtc: mt6397: Support another base year | damnms |

### 0164–0165 deep idle and suspend

Status: **gaps, see text**. The tablet sleeps and wakes up with it, with the 26 MHz oscillator off. The calls into the firmware come from the vendor kernel.

Lists: `devicetree@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0164 | dt-bindings: firmware: Add MediaTek MT6789 low power management | damnms |
| 0165 | soc: mediatek: Add a low power management driver | damnms |

### 0166–0171 CONNSYS

Status: **gaps, see text**. 0167 is useful alone. The firmware is not in linux-firmware, it comes from the tablet. WLAN needs a few commands which only the Bluetooth driver can send, and the CONNSYS sleeps only after another one; expect a discussion about this interface and about the break of the serial port as the wakeup line. The debugfs switch is an aid for the bring-up.

Apply first: 0049, 0112, 0113

Lists: `devicetree@vger.kernel.org`, `linux-serial@vger.kernel.org`, `linux-watchdog@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0166 | dt-bindings: reset: mt6789: Add the reset of the CONNSYS MCU | damnms |
| 0167 | watchdog: mtk_wdt: Add the resets of the MT6789 | damnms |
| 0168 | dt-bindings: serial: 8250: Add MT6789 BTIF | damnms |
| 0169 | serial: 8250_of: Set up the BTIF of the MT6789 | damnms |
| 0170 | dt-bindings: soc: mediatek: Add the MT6789 CONNSYS | damnms |
| 0171 | soc: mediatek: Add a driver for the CONNSYS of the MT6789 | damnms |

### 0172–0173 Bluetooth

Status: **gaps, see text**. Tested on the tablet: setup, scan, off, sleep. Not tested: pairing and audio. The driver reads the factory data `BT_Addr` as a firmware file; expect the question about NVMEM.

Apply first: 0171

Works only with: 0166–0171

Lists: `devicetree@vger.kernel.org`, `linux-bluetooth@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0172 | dt-bindings: net: bluetooth: mediatek,mt7622: Add MT6789 | damnms |
| 0173 | Bluetooth: btmtkuart: Add support for the MT6789 | damnms |

### 0174–0182 WLAN

Status: **gaps, see text**. Tested on the tablet: scan, connect, throughput, sleep, start of an AP on 2.4 and 5 GHz, also beside a connection, and of a Wi-Fi Direct group. Not tested: any device that connects to them. The channels and power limits of 232 countries are a table in the driver; expect the request to use the regulatory database and the power limits of the devicetree. The module cannot be removed cleanly after a long sleep. Radar detection is missing.

Apply first: 0171

Works only with: 0166–0173

Lists: `devicetree@vger.kernel.org`, `linux-wireless@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0174 | dt-bindings: net: wireless: mt76: Add MT6789 | damnms |
| 0175 | wifi: mt76: mt7615: add support for the MT6789 | damnms |
| 0176 | wifi: mt76: mt7615: connect with the MT6789 | damnms |
| 0177 | wifi: mt76: mt7615: let the MT6789 sleep | damnms |
| 0178 | wifi: mt76: mt7615: look for known networks on the MT6789 | damnms |
| 0179 | wifi: mt76: mt7615: give every peer of the MT6789 its own number | damnms |
| 0180 | wifi: mt76: mt7615: use channel contexts for the MT6789 | damnms |
| 0181 | wifi: mt76: mt7615: add AP mode for the MT6789 | damnms |
| 0182 | wifi: mt76: mt7615: add Wi-Fi Direct for the MT6789 | damnms |

### 0183–0188 devicetree

Status: **gaps, see text**. Goes after all bindings. Split it: a minimal board first, then one patch per function. 0185 and 0186 were measured on the tablet. The states of 0187 saved nothing there, the tablet hardly ever entered them. `local` switches the idle states off by default. The latencies come from the vendor kernel.

Apply first: 0049, 0056, 0058, 0073, 0082, 0112, 0113, 0166

Lists: `devicetree@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0183 | dt-bindings: arm: mediatek: Add Xiaomi Redmi Pad | damnms |
| 0184 | arm64: dts: mediatek: Add MT6789 | damnms |
| 0185 | arm64: dts: mediatek: mt6789: Add the MCUSYS off idle state | damnms |
| 0186 | arm64: dts: mediatek: mt6789: Add the system suspend idle state | damnms |
| 0187 | arm64: dts: mediatek: mt6789: Add the system idle states | damnms |
| 0188 | arm64: dts: mediatek: Add Xiaomi Redmi Pad | damnms |

### 0189–0192 analog audio on USB-C

Status: **gaps, see text**. Tested in QEMU with simulated chips. On the tablet the switch goes to audio and back to USB, not tested with an adapter. The differences of the ET7480 and the DIO4480 come from the vendor kernel, no data sheet is public. The chip on the tablet has the ID 0x49, its maker is unknown.

Apply first: 0044, 0100

Lists: `devicetree@vger.kernel.org`, `linux-usb@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0189 | dt-bindings: usb: fcs,fsa4480: Add ETEK ET7480 | damnms |
| 0190 | usb: typec: fsa4480: Add support for ET7480 and DIO4480 | damnms |
| 0191 | usb: typec: wusb3801: Go on without the switches of the connector | damnms |
| 0192 | usb: typec: wusb3801: Switch the connector for audio adapters | damnms |

### 0193–0195 accessory detection of the PMIC

Status: **gaps, see text**. Tested in QEMU with a simulated PMIC. On the tablet it sees the open line without an adapter, not tested with headphones. Only for boards with the analog audio on USB-C; a 3.5 mm jack needs the plug detection of the unit, which is missing.

Works only with: 0001, 0002

Lists: `devicetree@vger.kernel.org`, `linux-sound@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0193 | dt-bindings: sound: Add the MediaTek MT6358 accessory detection | damnms |
| 0194 | ASoC: codecs: Add a driver for the MT6358 accessory detection | damnms |
| 0195 | mfd: mt6397: Add the accessory detection of the MT6358 | damnms |

### 0196–0197 headset jack of the sound card

Status: **gaps, see text**. On the tablet Android follows a report from a test module, for playback and recording. Not tested with headphones.

Apply first: 0151–0155

Works only with: 0189–0195

Lists: `devicetree@vger.kernel.org`, `linux-sound@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0196 | ASoC: dt-bindings: mediatek,mt6789-mt6366: Add the accessory detection | damnms |
| 0197 | ASoC: mediatek: mt6789-mt6366: Add a headset jack | damnms |

### 0198–0200 devicetree for headphones and proximity sensor

Status: **gaps, see text**. Tested on the tablet, the headphones without an adapter. The electrodes of the proximity sensor come from a table in the vendor firmware, each has values of its own; how they change with a hand was not tested. The driver reports the difference to a running average, so a single read gives 0; with an event switched on the chip stays awake and the values move. Nothing uses them yet.

Apply first: 0183–0188 and what they need, 0154, 0189, 0193, 0196

Lists: `devicetree@vger.kernel.org`, `linux-iio@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0198 | arm64: dts: mediatek: mt8781-xiaomi-yunluo: Add headphones | damnms |
| 0199 | dt-bindings: iio: proximity: semtech,sx9324: Add SX9325 | damnms |
| 0200 | arm64: dts: mediatek: mt8781-xiaomi-yunluo: Add the proximity sensor | damnms |

## Series local

Not for mainline.

| Patch | Subject | Author | Reason |
|---|---|---|---|
| 0001 | arm64: Build a devicetree into the kernel image | damnms | The bootloader passes its own devicetree. Goes away with a bootloader that loads ours. |
| 0002 | arm64: Hand the bootloader's serial number to the embedded tree | damnms | Belongs to the patch before. On in the daily version only. |
| 0003 | arm64: Take memory and panel over from the bootloader's tree | damnms | Belongs to the first patch. The tablets have 4 or 6 GB of memory and one of three panels. |
| 0004 | scsi: ufs: Guard the flash of the tablet against writes | damnms | Protects the bootloader and the calibration data while testing. Off by default, see `BUILDING.md`. |
| 0005 | scsi: ufs: Let SECURITY PROTOCOL commands through to the RPMB | damnms | An exception to the write guard for the TEE, off by default. |
| 0006 | misc: Add a wakeup timer for suspend tests | damnms | Test aid. Adds the option `YUNLUO_TEST`, which this and the next three patches need. The daily version is built without it. |
| 0007 | watchdog: mtk_wdt: Allow the watchdog to run during suspend | damnms | Test aid for hangs in system sleep. |
| 0008 | pmdomain: mediatek: Log switching of the power domains | damnms | Test aid, off by default. |
| 0009 | drm/mediatek: Add a dry run of the modeset | damnms | Test aid. |
| 0010 | soc: mediatek: Add switches for the deep sleep of yunluo | damnms | Turns each step on or off. A to D have passed on the tablet and are on by default. Drop it after some weeks of daily use. |
| 0011 | power: supply: xiaomi-yunluo-battery: Add simulated temperatures | damnms | Test aid for the limits of the battery driver. |
| 0012 | power: supply: bq25890: Add a 9 V input for the SY6970 | damnms | Tried on the tablet with one power supply. Off by default. |
| 0013 | power: supply: xiaomi-yunluo-battery: Add a switch for 9 V input | damnms | As above. |
| 0014 | dt-bindings: display: Describe the switched bias of the Xiaomi Redmi Pad | damnms | For the next patch. |
| 0015 | drm/panel: xiaomi-l83: Allow to switch the panel off completely | damnms | Off by default. Saves little power. |
| 0016 | dt-bindings: soc: mediatek: Add MT6789 CONNSYS, BTIF, and Wi-Fi bindings | sysretq0 | For the driver of the vendor for the connectivity subsystem, which is out of tree. The open drivers have bindings in `mainline`. |
| 0017 | arm64: dts: mediatek: mt8781-xiaomi-yunluo: Add the CONNSYS nodes | damnms | As above. |
| 0018 | arm64: dts: mediatek: mt8781-xiaomi-yunluo: Add a command line | damnms | Command line for the systems on this tablet. |
| 0019 | dt-bindings: firmware: Add the Microtrust TEE | damnms | For the next patch. |
| 0020 | arm64: dts: mediatek: mt8781-xiaomi-yunluo: Add the Microtrust TEE | damnms | The driver is the one of the vendor and stays out of tree. |
| 0021 | arm64: dts: mediatek: mt8781-xiaomi-yunluo: Add a variant with mt76 | damnms | A second tree with the nodes for the open radio drivers of `mainline`. The board tree has those for the driver of the vendor. When that is gone, the nodes belong into the board tree. |

## Series android

Not for mainline. 0001 to 0003, 0005 and 0006 come from the Android common kernel. 0004 gives `/data` the format that dm-default-key of the Android common kernel has, its marks for the block layer, fscrypt and f2fs follow the ones there.

| Patch | Subject | Author |
|---|---|---|
| 0001 | ANDROID: usb: gadget: configfs: Add Uevent to notify userspace | Lee Jones |
| 0002 | ANDROID: mm/memfd-ashmem-shim: Introduce shim layer | Isaac J. Manjarres |
| 0003 | ANDROID: mm: shmem: Use memfd-ashmem-shim ioctl handler | Isaac J. Manjarres |
| 0004 | ANDROID: dm-inlinecrypt: Add Android's target default-key | damnms |
| 0005 | ANDROID: netfilter: xt_quota2: Add the quota match of Android | JP Abgrall |
| 0006 | ANDROID: cgroups: Relax permissions on moving tasks between cgroups | Lee Jones |
