# Kernel patches for the Xiaomi Redmi Pad (yunluo)

276 patches on top of Linux 7.4 (`87b69755cfd3`), in three series that apply one after the other:

| Series | Patches | Content |
|---|---|---|
| `mainline/` | 243 | fixes, MT6789 support, new drivers, devicetree; in the form the kernel asks for |
| `local/` | 25 | workarounds and test aids that make sense only here |
| `android/` | 8 | six patches of the Android common kernel and two of our own for Android |

Nothing of this has been sent to anybody. `BUILDING.md` tells how to build and start the kernel.

To apply them:

```
git switch -c yunluo v7.4
git am patches-yunluo/mainline/*.patch patches-yunluo/local/*.patch patches-yunluo/android/*.patch
```

`werkzeuge/serie.py` checks that the series result in `bau/linux`, `serie.py holen` brings `bau/linux` to the state of the series, `serie.py schreiben` writes the files here from the branches `yunluo-7.4-v45-mainline`, `yunluo-7.4-v45-local` and `yunluo-7.4-v45` (everything) of the kernel repository.

## Taking only some of them

The patches of `mainline/` are sorted into groups, first the fixes, then the support for the MT6789. Every group is one topic and has a section below.

- A group applies to v7.4 and builds there without the rest of the series. If it needs patches of other groups, `Apply first` names all of them. Example for the 60 Hz of the display:

  ```
  cd patches-yunluo/mainline
  git am 0031-* 0033-* 0034-* 0035-* 0125-* 0126-* 0127-* 0129-* 0130-*
  ```

- 0001–0051, 0203–0204 and 0229 do not need the MT6789. Each of these groups applies to v7.4 alone.
- Inside a group keep the order. Bindings come before the driver that uses them.
- `Works only with` names patches which the group does not need to build, but to do something useful on this tablet.
- A corrected fault is corrected in the patch that brought it in. No patch of `mainline/` repairs an earlier one.

## Checks

- Every state builds on its own, with `W=1` and without a new warning in the files it changes, except for a wrong comment in `xt_quota2.c` of the Android common kernel (GCC, `bau/yunluo.config` with the drivers of all patches switched on). `mainline/0101` to `0110`, `0236` to `0240` and `local/0023` to `0025` are younger: built with Clang and the Android configuration, only the folders they touch.
- Every group of `mainline/` was applied to v7.4 with nothing but the patches under `Apply first`; an earlier state of the series was also built that way, for the devicetree with the `dtb`.
- In `qemu/` the driver tests passed with this series, except `hotspot-test.py`, which passed with an earlier state. The tests cover drivers with modelled hardware, not the tablet itself. No test there covers the video decoder. The open WiFi driver is covered by `hotspot-test.py` only, and the source of its simulated radio, `funk-emu`, is not in this repository.
- On the tablet this series ran start, sleep, charging at a computer, WiFi scan, both cameras, H.264 recording and the decoders for H.264, HEVC and VP9. Hotspot and Bluetooth ran, too. After the start the USB PHY holds the values of 0102 and the fuse value of the MT6789 devicetree.
- `dt_binding_check` for all changed bindings and `dtbs_check` for both trees of the tablet report nothing.
- `checkpatch.pl --strict` for `mainline/` and `local/`: new drivers lack an entry in `MAINTAINERS` (`FILE_PATH_CHANGES`), only a human can take that on. What else is left is on purpose or wrong:
  - `mainline/0051`, `PARENTHESIS_ALIGNMENT`: the lines only move, they keep their indentation.
  - `mainline/0062`, `BIT_MACRO`: the new flag is written like the twelve above it.
  - `mainline/0196`, `EMBEDDED_FILENAME`: the path names the file of the vendor kernel.
  - `mainline/0209`, `UNCOMMENTED_DEFINITION`: the comment above the structure describes the mutex.
  - `mainline/0230`, `TRAILING_STATEMENTS`: the lines in `v4l2-ioctl.c` are written like the ones around them.
  - `local/0018`, `LONG_LINE`: the command line is one string.
  - `local/0021`, `UNDOCUMENTED_DT_STRING`: `restricted-dma-pool` is documented in dt-schema, not in the kernel.
- The code of others in `android/` is unchanged, also in its style.
- Each patch with code in `mainline/` that is not by sysretq0 says what was tested on the tablet. "An earlier version was tested" means that the patch has changed since then and has not run on the tablet again.

## Authors and origin

- Patches of sysretq0 come from <https://github.com/sysretq0/advan-x1-mainline> and keep author, date and `Signed-off-by`. sysretq0 signed the original only. Lines in brackets behind the `Signed-off-by` say what was squashed, split, corrected or written anew, and what of it was tested. Corrections are folded in, because a patch that is known to be wrong cannot be sent. New functions, such as C-PHY, HEVC and VP9, are patches of their own.
- To see what was changed, compare with the repository of sysretq0. The largest changes are in 0138 (video decoder), 0126 (DSI) and 0053 (clocks).
- The other patches are by damnms and carry the author and the `Signed-off-by` with the name damnms signs with. Claude Code (Anthropic) wrote their code and texts; every patch says that in its description, as `Documentation/process/generated-content.rst` asks for.
- Code or values from the kernel sources of Xiaomi and MediaTek (GPL-2.0) are named with file and copyright in the patch or in the file.

## Before sending anything

A human has to do these steps:

1. Read and understand every line, and be able to answer questions about it without the tool. The `Signed-off-by` stands for the origin and the licence, it does not replace this. The bindings still name `damnms` with a noreply address as maintainer, that needs a working one.
2. Ask sysretq0 before sending their patches, or leave the sending to them. They have to agree to the changed versions, too. A patch sent for somebody else needs the `Signed-off-by` of the sender below theirs.
3. Rebase on the tree of the subsystem or linux-next, look for newer postings, and test again on the tablet.
4. Send small postings of at most 15 patches, one per section below, fixes first. A driver needs an entry in `MAINTAINERS`.

## Series mainline

Lists are those `scripts/get_maintainer.pl` names. Every posting also goes to `linux-kernel@vger.kernel.org`, `linux-arm-kernel@lists.infradead.org` and `linux-mediatek@lists.infradead.org`. Run the script again before sending, it also names the maintainers.

**Fixes, 0001–0051**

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

### 0012–0016 gc08a3

Status: **ready for a human review**. 0016 is a new mode, its registers come from the vendor kernel. Device trees have to list 171 MHz to get it.

Lists: `devicetree@vger.kernel.org`, `linux-media@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0012 | media: i2c: gc08a3: Report the full pixel array as default crop | damnms |
| 0013 | media: i2c: gc08a3: Report the real pixel rate | damnms |
| 0014 | dt-bindings: media: gc08a3: Allow the common video interface properties | damnms |
| 0015 | media: i2c: gc08a3: Report the link frequency of the mode | damnms |
| 0016 | media: i2c: gc08a3: Add a binned mode with the full field of view | damnms |

### 0017–0019 panfrost power

Status: **ready for a human review**. 0019 stands alone and needs a test on another SoC.

Lists: `dri-devel@lists.freedesktop.org`

| Patch | Subject | Author |
|---|---|---|
| 0017 | drm/panfrost: Fix system resume without operating points | damnms |
| 0018 | drm/panfrost: Resume at the rate devfreq chose last | damnms |
| 0019 | drm/panfrost: Do not keep the clocks prepared all the time | damnms |

### 0020 cpuidle

Status: **ready for a human review**. Expect the question whether the idle core should do this.

Lists: `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0020 | cpuidle: psci: Wait for an interrupt when the firmware refuses a state | damnms |

### 0021 musb receive fix

Status: **ready for a human review**. The most important fix of this series: data to the tablet got lost over USB. Tested with adb and MTP on the MediaTek glue in PIO mode only; ask for a test on a board with DMA.

Lists: `linux-usb@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0021 | usb: musb: gadget: Keep a packet that came before its request | damnms |

### 0022 musb host fix

Status: **ready for a human review**. Without it a USB sound card that is unplugged while it plays stops a CPU for seconds, 9 s for five transfers, 18 ms with it. Measured on the tablet with `bau/pruefung/musb-test.c`; ask for a test on a board with DMA.

Lists: `linux-usb@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0022 | usb: musb: host: Do not wait for a device that is gone | damnms |

### 0023–0025 musb gadget

Status: **gaps, see text**. Tested with the MediaTek glue only. 0025 adds a wakeup source for every musb gadget and needs a discussion.

Lists: `linux-usb@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0023 | usb: musb: Tell the gadget driver about the disconnect on suspend | damnms |
| 0024 | usb: musb: gadget: Go back to device mode when a gadget starts | damnms |
| 0025 | usb: musb: gadget: Keep the system awake while a host is active | damnms |

### 0026 MT6358 line output

Status: **gaps, see text**. Works on the tablet. The headphone output shares the code and could not be tested.

Lists: `linux-sound@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0026 | ASoC: codecs: mt6358: Power the line output up on its own | damnms |

### 0027–0028 MT8186 audio

Status: **ready for a human review**.

Lists: `linux-sound@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0027 | ASoC: mediatek: mt8186: Leave the unused audio gates alone at boot | damnms |
| 0028 | ASoC: mediatek: mt8186: Cache AFE_AUD_PAD_TOP | damnms |

### 0029 IOMMU reserved regions

Status: **gaps, see text**. Works for a page table that does not exist yet by refusing the first mapping. The core may want to solve that itself.

Lists: `iommu@lists.linux.dev`

| Patch | Subject | Author |
|---|---|---|
| 0029 | iommu/mediatek: Honour reserved regions of the devicetree | damnms |

### 0030 IOMMU resume

Status: **patches of sysretq0, needs their agreement**.

Lists: `iommu@lists.linux.dev`

| Patch | Subject | Author |
|---|---|---|
| 0030 | iommu/mediatek: Restore IOMMU registers even when wr_len_ctrl is zero | sysretq0 |

### 0031–0032 display color and page flip

Status: **ready for a human review**. 0031 concerns MediaTek SoCs without shadow registers and CMDQ in the display driver and was tested on MT6789 only. 0032 was found by reading the code and is only built.

Lists: `dri-devel@lists.freedesktop.org`

| Patch | Subject | Author |
|---|---|---|
| 0031 | drm/mediatek: Do not finish a page flip that came too late | damnms |
| 0032 | drm/mediatek: Load the color tables again after a modeset | damnms |

### 0033–0036 display power and probe

Status: 0034: **ready for a human review**. The others: **patches of sysretq0, needs their agreement**. All change every SoC and were tested on MT6789 only.

Lists: `dri-devel@lists.freedesktop.org`

| Patch | Subject | Author |
|---|---|---|
| 0033 | drm/mediatek: Do not let the first component take a background input | sysretq0 |
| 0034 | drm/mediatek: dsi: Register the DSI host last | damnms |
| 0035 | drm/mediatek: dsi: Hold the power domain while the host is on | sysretq0 |
| 0036 | drm/mediatek: Defer probe until disp-mutex device is bound | sysretq0 |

### 0037–0042 ktz8866

Status: **ready for a human review**.

Lists: `dri-devel@lists.freedesktop.org`, `linux-fbdev@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0037 | backlight: ktz8866: Restrict the writable registers | damnms |
| 0038 | backlight: ktz8866: Keep the backlight of the bootloader on | damnms |
| 0039 | backlight: ktz8866: Support max-brightness and default-brightness | damnms |
| 0040 | backlight: ktz8866: Support brightness-levels | damnms |
| 0041 | dt-bindings: backlight: kinetic,ktz8866: Add cooling cells | damnms |
| 0042 | backlight: ktz8866: Limit the brightness when the device is warm | damnms |

### 0043–0044 bq25890

Status: **ready for a human review**.

Lists: `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0043 | power: supply: bq25890: Refuse negative values | damnms |
| 0044 | power: supply: bq25890: Register the charger with its firmware node | damnms |

### 0045 clock muxes

Status: **ready for a human review**.

Lists: `linux-clk@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0045 | clk: mediatek: clk-mux: Switch gated muxes while both parents run | damnms |

### 0046 I2C bus supply

Status: **ready for a human review**. With a USB-C controller on the bus the driver takes the 5 V output of the port for the supply of the bus.

Lists: `linux-i2c@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0046 | i2c: mediatek: Take the bus supply only from the controller node | damnms |

### 0047 wusb3801 VBUS

Status: **gaps, see text**. Host mode ran only with simulated chips.

Lists: `linux-usb@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0047 | usb: typec: wusb3801: Fix the use count of the VBUS regulator | damnms |

### 0048 LVTS start

Status: **ready for a human review**. It changes all SoCs and was tested on MT6789 only. LVTS fixes of another author from December 2026 touch the same lines.

Lists: `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0048 | thermal/drivers/mediatek/lvts: Connect to all controllers before starting | damnms |

### 0049 T-PHY debugfs files

Status: **ready for a human review**. Tested on MT6789 only.

Lists: `linux-phy@lists.infradead.org`

| Patch | Subject | Author |
|---|---|---|
| 0049 | phy: mediatek: tphy: Create the debugfs files only once | damnms |

### 0050 SoC information

Status: **ready for a human review**. Tested on MT6789 only.

Lists: `linux-mediatek@lists.infradead.org`

| Patch | Subject | Author |
|---|---|---|
| 0050 | soc: mediatek: mtk-socinfo: Stay silent without the fuse cells | damnms |

### 0051 UFS adapt type

Status: **ready for a human review**. Tested on MT6789 only.

Lists: `linux-scsi@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0051 | scsi: ufs: mediatek: Set the adapt type only since UniPro 1.8 | damnms |

**Support for the MT6789 and the tablet, 0052–0202**

### 0052–0058 clocks

Status: **overlaps with posted work**: another author posted MT6789 clock drivers in July 2025, [v1](https://lkml.indiana.edu/hypermail/linux/kernel/2507.2/04439.html), [v2](https://lists.infradead.org/pipermail/linux-mediatek/2025-July/095733.html). Agree on one set first.

Lists: `devicetree@vger.kernel.org`, `linux-clk@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0052 | dt-bindings: clock: mediatek: Add MT6789 clock and reset bindings | sysretq0 |
| 0053 | clk: mediatek: Add MT6789 core clock drivers | sysretq0 |
| 0054 | clk: mediatek: Add MT6789 IMP I2C wrapper clock driver | sysretq0 |
| 0055 | clk: mediatek: Add MT6789 MMSYS clock driver | sysretq0 |
| 0056 | clk: mediatek: Add MT6789 MFGCFG clock driver | sysretq0 |
| 0057 | dt-bindings: clock: mediatek: Add MT6789 multimedia clock controller compatibles | sysretq0 |
| 0058 | clk: mediatek: Add MT6789 multimedia subsystem clock drivers | sysretq0 |

### 0059–0060 pin controller

Status: **patches of sysretq0, needs their agreement**.

Lists: `devicetree@vger.kernel.org`, `linux-gpio@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0059 | dt-bindings: pinctrl: mediatek: Add MT6789 pinctrl bindings | sysretq0 |
| 0060 | pinctrl: mediatek: Add MT6789 pinctrl driver | sysretq0 |

### 0061–0063 power domains

Status: **patches of sysretq0, needs their agreement**. 0062 changes the core and needs its own discussion.

Lists: `devicetree@vger.kernel.org`, `linux-pm@vger.kernel.org`, `mfd@lists.linux.dev`

| Patch | Subject | Author |
|---|---|---|
| 0061 | dt-bindings: power: mediatek: Add MT6789 power domains | sysretq0 |
| 0062 | pmdomain: core: Let a domain stay off when a device is attached | sysretq0 |
| 0063 | pmdomain: mediatek: Add MT6789 power domains support | sysretq0 |

### 0064–0065 PMIC wrapper

Status: **overlaps with posted work**. [Version 7 of another series](https://patchwork.kernel.org/series/1232616/) for MT6789 is under review.

Lists: `devicetree@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0064 | dt-bindings: soc: mediatek: pwrap: Add MT6789 compatible | sysretq0 |
| 0065 | soc: mediatek: pwrap: Add MT6789 PMIC wrapper support | sysretq0 |

### 0066–0067 SPI

Status: **overlaps with posted work**. The binding is under review from another author, message ID `20261127030542.11696-1`.

Lists: `devicetree@vger.kernel.org`, `linux-spi@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0066 | dt-bindings: spi: mediatek: Add MT6789 compatible | sysretq0 |
| 0067 | spi: spi-mt65xx: Add MT6789 SPI support | sysretq0 |

### 0068–0069 I2C

Status: **patches of sysretq0, needs their agreement**.

Lists: `devicetree@vger.kernel.org`, `linux-i2c@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0068 | dt-bindings: i2c: mt65xx: Add MT6789 compatible | sysretq0 |
| 0069 | i2c: mt65xx: Add MT6789 I2C support | sysretq0 |

### 0070 infracfg

Status: **ready for a human review**. The bit is known from MT8192 and the vendor kernel, there is no public description.

Lists: only the common lists

| Patch | Subject | Author |
|---|---|---|
| 0070 | soc: mediatek: mtk-infracfg: Disable the GPU ACP path on MT6789 | damnms |

### 0071–0075 MMSYS and mutex

Status: **patches of sysretq0, needs their agreement**.

Lists: `devicetree@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0071 | dt-bindings: arm: mediatek: mmsys: Add MT6789 compatible | sysretq0 |
| 0072 | soc: mediatek: mmsys: Add MT6789 MMSYS support | sysretq0 |
| 0073 | dt-bindings: soc: mediatek: mutex: Add MT6789 compatible | sysretq0 |
| 0074 | soc: mediatek: mutex: Add MT6789 display mutex support | sysretq0 |
| 0075 | soc: mediatek: mutex: Defer when mutex device is not probed yet | sysretq0 |

### 0076–0079 SMI and IOMMU

Status: **patches of sysretq0, needs their agreement**.

Lists: `devicetree@vger.kernel.org`, `iommu@lists.linux.dev`

| Patch | Subject | Author |
|---|---|---|
| 0076 | dt-bindings: memory: mediatek: Add MT6789 SMI compatibles | sysretq0 |
| 0077 | memory: mtk-smi: Allow several upstream links and init registers of sub-commons | sysretq0 |
| 0078 | memory: mtk-smi: Add MT6789 SMI support | sysretq0 |
| 0079 | iommu/mediatek: Add MT6789 IOMMU support | sysretq0 |

### 0080–0083 GPU

Status: The compatible: **patches of sysretq0, needs their agreement**. The voltage fuses: **gaps, see text**. Checked outside the kernel for all plausible fuse values, tested on one tablet: 743.75 mV instead of 831.25 mV at 962 MHz. A fuse can only lower the voltage of the table; one that asks for more is ignored, because the table is meant to be enough for every chip. Expect the question whether they belong into the OPP core.

Lists: `devicetree@vger.kernel.org`, `dri-devel@lists.freedesktop.org`

| Patch | Subject | Author |
|---|---|---|
| 0080 | dt-bindings: gpu: mali-bifrost: Add MT6789 compatible | sysretq0 |
| 0081 | dt-bindings: gpu: mali-bifrost: Add the voltage fuses of MT6789 | damnms |
| 0082 | drm/panfrost: Add MT6789 Mali-G57 MC2 compatible | sysretq0 |
| 0083 | drm/panfrost: Use the voltage fuses of MT6789 | damnms |

### 0084–0090 fuses and thermal sensors

Status: **patches of sysretq0, needs their agreement**. 0090 does nothing on SoCs that keep the registers during sleep, which was seen on MT6789 only. LVTS fixes of another author from December 2026 touch the same lines.

Apply first: 0048

Lists: `devicetree@vger.kernel.org`, `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0084 | dt-bindings: nvmem: mediatek: efuse: Add MT6789 compatible | sysretq0 |
| 0085 | dt-bindings: thermal: mediatek: lvts: Add MT6789 support | sysretq0 |
| 0086 | thermal/drivers/mediatek/lvts: Add per-SoC zero-MSR guard and start settle delay | sysretq0 |
| 0087 | thermal/drivers/mediatek/lvts: Support the calibration with the RC counter | sysretq0 |
| 0088 | thermal/drivers/mediatek/lvts: Support the reset by the hardware | sysretq0 |
| 0089 | thermal/drivers/mediatek/lvts: Add MT6789 support | sysretq0 |
| 0090 | thermal/drivers/mediatek/lvts: Restore the domain after deep sleep | damnms |

### 0091–0093 MMC, UFS and watchdog bindings

Status: **patches of sysretq0, needs their agreement**. They go to three subsystems.

Lists: `devicetree@vger.kernel.org`, `linux-mmc@vger.kernel.org`, `linux-scsi@vger.kernel.org`, `linux-watchdog@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0091 | dt-bindings: mmc: mtk-sd: Add MT6789 compatible | sysretq0 |
| 0092 | scsi: ufs: dt-bindings: mediatek,ufs: Add MT6789 compatible | sysretq0 |
| 0093 | dt-bindings: watchdog: mediatek: Add MT6789 compatible and reboot-mode | sysretq0 |

### 0094–0096 timer and random numbers

Status: **ready for a human review**.

Lists: `devicetree@vger.kernel.org`, `linux-crypto@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0094 | dt-bindings: timer: mediatek,timer: Add MT6789 compatible | damnms |
| 0095 | dt-bindings: rng: mtk-rng: Add MT6789 | damnms |
| 0096 | hwrng: mtk - Support MT6789 | damnms |

### 0097 keypad binding

Status: **ready for a human review**.

Lists: `devicetree@vger.kernel.org`, `linux-input@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0097 | dt-bindings: input: mediatek,mt6779-keypad: Add MT6789 | damnms |

### 0098–0103 USB PHY and controller

Status: 0100: **ready for a human review**. 0101: **gaps**, tested in QEMU only. 0102: **gaps**, tested on one tablet only: the PHY holds the three values, USB with a computer works. The others: **patches of sysretq0, needs their agreement**.

Lists: `devicetree@vger.kernel.org`, `linux-phy@lists.infradead.org`, `linux-usb@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0098 | dt-bindings: phy: mediatek,tphy: Add MT6789 compatible | sysretq0 |
| 0099 | phy: mediatek: tphy: Add MT6789 USB2 PHY wakeup and OTG session forcing | sysretq0 |
| 0100 | phy: mediatek: tphy: Put the USB2 PHY of MT6789 into suspend when off | damnms |
| 0101 | phy: mediatek: tphy: Report the end of a session on MT6789 | damnms |
| 0102 | phy: mediatek: tphy: Use the vendor settings for the MT6789 USB2 PHY | damnms |
| 0103 | dt-bindings: usb: mediatek,musb: Add MT6789 compatible | sysretq0 |

### 0104–0109 USB host

Status: **gaps, see text**. The port controller works as a device on the tablet, host mode with a USB headset. The way back from the host role ran only with simulated chips. 0107 to 0109 change MT2701, MT7623 and MT8516, too.

Apply first: 0047

Works only with: 0046, 0101

Lists: `devicetree@vger.kernel.org`, `linux-usb@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0104 | dt-bindings: usb: mediatek,musb: Allow a connector of another device | damnms |
| 0105 | usb: typec: wusb3801: Tell the USB controller its role | damnms |
| 0106 | usb: musb: Add a way for role switches to change the role | damnms |
| 0107 | usb: musb: mediatek: Do not change the role through the sysfs file | damnms |
| 0108 | usb: musb: mediatek: Fix the role switch | damnms |
| 0109 | usb: musb: mediatek: Add the reset of the controller | damnms |

### 0110–0112 USB during system sleep

Status: **gaps, see text**. Works on the tablet; wakeup by cable is untested. 0110 is tested with 50 sleeps with the 26 MHz oscillator off.

Apply first: 0047, 0105–0109

Lists: `devicetree@vger.kernel.org`, `linux-usb@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0110 | usb: musb: mediatek: Support system sleep | damnms |
| 0111 | dt-bindings: usb: wusb3801: Allow wakeup-source | damnms |
| 0112 | usb: typec: wusb3801: Handle a changed port after the system resume | damnms |

### 0113–0116 MIPI TX PHY

Status: D-PHY: **patches of sysretq0, needs their agreement**. C-PHY: **ready for a human review**.

Lists: `devicetree@vger.kernel.org`, `dri-devel@lists.freedesktop.org`, `linux-phy@lists.infradead.org`

| Patch | Subject | Author |
|---|---|---|
| 0113 | dt-bindings: phy: mediatek: dsi-phy: Add MT6789 compatible | sysretq0 |
| 0114 | phy: mediatek: mipi-dsi: Add MT6789 MIPI-TX PHY support | sysretq0 |
| 0115 | dt-bindings: phy: mediatek,dsi-phy: Add phy-type for C-PHY | damnms |
| 0116 | phy: mediatek: mipi-dsi: Support C-PHY on MT6789 | damnms |

### 0117–0127 display pipeline

Status: **patches of sysretq0, needs their agreement**, except 0118: **ready for a human review**. 0127 is unused on this tablet.

Apply first: 0033–0035, 0052

Lists: `devicetree@vger.kernel.org`, `dri-devel@lists.freedesktop.org`

| Patch | Subject | Author |
|---|---|---|
| 0117 | dt-bindings: display: mediatek: Add MT6789 compatibles | sysretq0 |
| 0118 | dt-bindings: display: mediatek: ovl: Add memory-region, resets and paths | damnms |
| 0119 | drm/mediatek: ovl: Add support for MT6789 | sysretq0 |
| 0120 | drm/mediatek: rdma: Add support for MT6789 | sysretq0 |
| 0121 | drm/mediatek: color: Add support for MT6789 | sysretq0 |
| 0122 | drm/mediatek: ccorr: Add support for MT6789 | sysretq0 |
| 0123 | drm/mediatek: aal: Add support for MT6789 | sysretq0 |
| 0124 | drm/mediatek: gamma: Add support for MT6789 | sysretq0 |
| 0125 | drm/mediatek: Add MT6789 display pipeline support | sysretq0 |
| 0126 | drm/mediatek: dsi: Add support for MT6789 | sysretq0 |
| 0127 | drm/mediatek: Support DSC 1.1 for DSI panels | sysretq0 |

### 0128–0129 DSI C-PHY

Status: **gaps, see text**. 0129 calculates the timing in its own file. `mediatek,cphy-hs-trail` needs an opinion from the binding maintainers: it is a property of the panel.

Apply first: 0033–0035, 0125–0127

Lists: `devicetree@vger.kernel.org`, `dri-devel@lists.freedesktop.org`

| Patch | Subject | Author |
|---|---|---|
| 0128 | dt-bindings: display: mediatek: dsi: Add mediatek,cphy-hs-trail | damnms |
| 0129 | drm/mediatek: dsi: Support C-PHY on MT6789 | damnms |

### 0130 60 Hz

Status: **ready for a human review**. Works on the tablet, 150 switches without a message; brightness and flicker not judged by eye. Only on for MT6789.

Apply first: 0031, 0033–0035, 0125–0127, 0129

Lists: `dri-devel@lists.freedesktop.org`

| Patch | Subject | Author |
|---|---|---|
| 0130 | drm/mediatek: Change the refresh rate without a modeset | damnms |

### 0131–0132 panel

Status: **gaps, see text**. Support for the chip exists in `panel-novatek-nt36523.c`; the patch says why this is a driver of its own, expect the question again. The two panels of the vendor `0x44` were only compared with the tables of the vendor kernel in QEMU.

Lists: `devicetree@vger.kernel.org`, `dri-devel@lists.freedesktop.org`

| Patch | Subject | Author |
|---|---|---|
| 0131 | dt-bindings: display: panel: Add the Xiaomi Redmi Pad panels | damnms |
| 0132 | drm/panel: Add driver for the Xiaomi Redmi Pad panels | damnms |

### 0133–0136 touchscreen

Status: **gaps, see text**. NT36xxx drivers of other authors were posted several times and not merged: [v10 for I2C](https://lore.kernel.org/lkml/20230808-topic-nt36xxx-v10-1-dd135dfa0b5e@linaro.org/T/), [RFC for SPI](https://patchwork.kernel.org/project/linux-input/cover/20241015-nt36xxx-v1-0-3919d0bffee6@gmail.com/). Look for a common driver first. The firmware is not in linux-firmware. 0135 and 0136 wake the tablet by a double tap, tested on the tablet. Only the panel patch in `local/` makes use of `keep_power`; without it the panel stays powered anyway.

Lists: `devicetree@vger.kernel.org`, `dri-devel@lists.freedesktop.org`, `linux-input@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0133 | dt-bindings: input: touchscreen: Add Novatek NT36523 | damnms |
| 0134 | Input: Add driver for the Novatek NT36523 touch controller | damnms |
| 0135 | drm/panel: Let a follower keep the panel powered | damnms |
| 0136 | Input: nt36523 - wake up on a double tap | damnms |

### 0137–0140 video decoder

Status: 0137, 0138: **patches of sysretq0, needs their agreement**. 0139, 0140: **gaps, see text**. The checks of the stream and system sleep are tested in QEMU only. Needs reports of `v4l2-compliance` and `fluster`. HEVC and VP9 have no documentation as a source. Expect the question why this is not part of the existing `vcodec/decoder`.

Lists: `devicetree@vger.kernel.org`, `linux-media@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0137 | dt-bindings: media: Add MediaTek MT6789 stateless video decoder | sysretq0 |
| 0138 | media: mediatek: Add MT6789 stateless H.264 video decoder driver | sysretq0 |
| 0139 | media: mediatek: mt6789-vdec: Add HEVC | damnms |
| 0140 | media: mediatek: mt6789-vdec: Add VP9 | damnms |

### 0141–0142 H.264 encoder

Status: **gaps, see text**. Works on the tablet up to 1080p. The bandwidth is that of the lowest rate, the only one it uses. The register values come from recordings of the driver of the vendor.

Apply first: 0138–0140

Lists: `devicetree@vger.kernel.org`, `linux-media@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0141 | dt-bindings: media: Add MediaTek MT6789 video encoder | damnms |
| 0142 | media: mediatek: Add MT6789 H.264 encoder driver | damnms |

### 0143–0145 SY6970 charger

Status: **gaps, see text**. The charge behaviour as a kernel internal interface needs a discussion.

Lists: `devicetree@vger.kernel.org`, `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0143 | dt-bindings: power: supply: bq25890: Add Silergy SY6970 | damnms |
| 0144 | power: supply: bq25890: Let a battery driver stop the charging | damnms |
| 0145 | power: supply: bq25890: Add support for the Silergy SY6970 | damnms |

### 0146–0147 USB port type

Status: **gaps, see text**. The detection works on the tablet at a computer and with one charger. 0146 adds a PHY mode for one user, expect a discussion.

Apply first: 0044, 0143–0145

Lists: `devicetree@vger.kernel.org`, `linux-phy@lists.infradead.org`, `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0146 | phy: mediatek: tphy: Let a charger use the USB data lines | damnms |
| 0147 | power: supply: bq25890: Find out the USB port type with the SY6970 | damnms |

### 0148–0149 SY6970 boost mode

Status: **gaps, see text**. Tested only with simulated chips.

Apply first: 0044, 0143–0147

Lists: `devicetree@vger.kernel.org`, `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0148 | dt-bindings: power: supply: bq25890: Add the VBUS regulator | damnms |
| 0149 | power: supply: bq25890: Allow the boost mode of the SY6970 | damnms |

### 0150–0151 battery

Status: **gaps, see text**. A driver for one tablet, its node describes no single chip. Expect the request to use generic parts. Cold and heat were only simulated, the check of the counter against the charger is open.

Lists: `devicetree@vger.kernel.org`, `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0150 | dt-bindings: power: supply: Add the Xiaomi Redmi Pad battery | damnms |
| 0151 | power: supply: Add driver for the Xiaomi Redmi Pad battery | damnms |

### 0152–0154 SIA8159 amplifier

Status: **gaps, see text**. No datasheet. The register values are those of one board.

Lists: `devicetree@vger.kernel.org`, `linux-sound@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0152 | dt-bindings: vendor-prefixes: Add SI-IN | damnms |
| 0153 | ASoC: dt-bindings: Add SI-IN SIA8159 | damnms |
| 0154 | ASoC: codecs: Add driver for the SI-IN SIA8159 amplifier | damnms |

### 0155–0159 audio front end and sound card

Status: **gaps, see text**. Partly based on work of sysretq0.

Lists: `devicetree@vger.kernel.org`, `linux-sound@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0155 | ASoC: dt-bindings: mt8186-afe-pcm: Add MT6789 | damnms |
| 0156 | ASoC: mediatek: mt8186: Move what depends on the SoC to match data | damnms |
| 0157 | ASoC: mediatek: mt8186: Support the audio front end of MT6789 | damnms |
| 0158 | ASoC: dt-bindings: mediatek: Add MT6789 with MT6366 sound card | damnms |
| 0159 | ASoC: mediatek: mt8186: Add machine driver for MT6789 with MT6366 | damnms |

### 0160–0161 camera interface

Status: **gaps, see text**. Photos and recordings with both cameras work on the tablet, streaming across system sleep was tested in QEMU only. A debugfs file shows the registers. Needs a report of `v4l2-compliance`. MediaTek's SENINF and CAMSV drivers for MT8365 (ISP 3.0) were posted, but are not in this tree; compare first.

Lists: `devicetree@vger.kernel.org`, `linux-media@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0160 | dt-bindings: media: Add MediaTek MT6789 camera interface | damnms |
| 0161 | media: mediatek: Add MT6789 camera interface driver | damnms |

### 0162–0163 accelerometer

Status: **gaps, see text**. Tested with a variant only, which has no public data sheet. FIFO and events are missing. Step counting is missing: whether the chip can do it is unknown, and it would need a configuration file of Bosch. None with a license is known for the ID `0x10`.

Lists: `devicetree@vger.kernel.org`, `linux-iio@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0162 | dt-bindings: iio: accel: Add Bosch BMA422 | damnms |
| 0163 | iio: accel: Add driver for Bosch BMA4xx | damnms |

### 0164–0165 light sensor

Status: **gaps, see text**. Illuminance is not compared with a light meter. `bu27034` is a close relative; expect the question about a common driver.

Lists: `devicetree@vger.kernel.org`, `linux-iio@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0164 | dt-bindings: iio: light: Add ROHM BU27030 | damnms |
| 0165 | iio: light: Add driver for ROHM BU27030 | damnms |

### 0166–0167 RTC base year

Status: **gaps, see text**. `start-year` exists and does something else. Expect an objection against a second property.

Lists: `devicetree@vger.kernel.org`, `linux-pm@vger.kernel.org`, `linux-rtc@vger.kernel.org`, `mfd@lists.linux.dev`

| Patch | Subject | Author |
|---|---|---|
| 0166 | dt-bindings: mfd: mediatek,mt6397: Add mediatek,base-year to the RTC | damnms |
| 0167 | rtc: mt6397: Support another base year | damnms |

### 0168–0169 deep idle and suspend

Status: **gaps, see text**. The tablet sleeps and wakes up with it, with the 26 MHz oscillator off. The calls into the firmware come from the vendor kernel.

Lists: `devicetree@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0168 | dt-bindings: firmware: Add MediaTek MT6789 low power management | damnms |
| 0169 | soc: mediatek: Add a low power management driver | damnms |

### 0170–0175 CONNSYS

Status: **gaps, see text**. 0171 is useful alone. The firmware is not in linux-firmware, it comes from the tablet. WLAN needs a few commands which only the Bluetooth driver can send, and the CONNSYS sleeps only after another one; expect a discussion about this interface and about the break of the serial port as the wakeup line. The debugfs switch is an aid for the bring-up.

Apply first: 0052, 0118

Lists: `devicetree@vger.kernel.org`, `linux-serial@vger.kernel.org`, `linux-watchdog@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0170 | dt-bindings: reset: mt6789: Add the reset of the CONNSYS MCU | damnms |
| 0171 | watchdog: mtk_wdt: Add the resets of the MT6789 | damnms |
| 0172 | dt-bindings: serial: 8250: Add MT6789 BTIF | damnms |
| 0173 | serial: 8250_of: Set up the BTIF of the MT6789 | damnms |
| 0174 | dt-bindings: soc: mediatek: Add the MT6789 CONNSYS | damnms |
| 0175 | soc: mediatek: Add a driver for the CONNSYS of the MT6789 | damnms |

### 0176–0177 Bluetooth

Status: **gaps, see text**. Tested on the tablet: setup, scan, off, sleep. Not tested: pairing and audio. The driver reads the factory data `BT_Addr` as a firmware file; expect the question about NVMEM.

Apply first: 0175

Works only with: 0170–0175

Lists: `devicetree@vger.kernel.org`, `linux-bluetooth@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0176 | dt-bindings: net: bluetooth: mediatek,mt7622: Add MT6789 | damnms |
| 0177 | Bluetooth: btmtkuart: Add support for the MT6789 | damnms |

### 0178–0187 WLAN

Status: **gaps, see text**. Tested on the tablet: scan, connect, throughput, sleep, start of an AP on 2.4 and 5 GHz, also beside a connection, and of a Wi-Fi Direct group. Not tested: any device that connects to them. The channels and power limits of 232 countries are a table in the driver; expect the request to use the regulatory database and the power limits of the devicetree. After the module is removed, the next probe can fail with -5 until a restart. Radar detection is missing. Seven downloads at once, six of them slow, filled the restricted DMA pool of 6 MiB within 10 s without 0179 and the copying in 0180, and the throughput fell from 190 to 15 Mbit/s; with them it never filled in 80 s, at 220 Mbit/s.

Apply first: 0175

Works only with: 0170–0177

Lists: `devicetree@vger.kernel.org`, `linux-wireless@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0178 | dt-bindings: net: wireless: mt76: Add MT6789 | damnms |
| 0179 | wifi: mt76: map several TXWIs at once | damnms |
| 0180 | wifi: mt76: mt7615: add support for the MT6789 | damnms |
| 0181 | wifi: mt76: mt7615: connect with the MT6789 | damnms |
| 0182 | wifi: mt76: mt7615: let the MT6789 sleep | damnms |
| 0183 | wifi: mt76: mt7615: look for known networks on the MT6789 | damnms |
| 0184 | wifi: mt76: mt7615: give every peer of the MT6789 its own number | damnms |
| 0185 | wifi: mt76: mt7615: use channel contexts for the MT6789 | damnms |
| 0186 | wifi: mt76: mt7615: add AP mode for the MT6789 | damnms |
| 0187 | wifi: mt76: mt7615: add Wi-Fi Direct for the MT6789 | damnms |

### 0188–0191 devicetree

Status: **gaps, see text**. Goes after all bindings. Split it: a minimal board first, then one patch per function. The states of 0190 were measured on the tablet; those for the running system saved nothing there, it hardly ever entered them. `local` switches the idle states off by default. The latencies come from the vendor kernel.

Apply first: 0052, 0059, 0061, 0076, 0085, 0118, 0170

Lists: `devicetree@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0188 | dt-bindings: arm: mediatek: Add Xiaomi Redmi Pad | damnms |
| 0189 | arm64: dts: mediatek: Add MT6789 | damnms |
| 0190 | arm64: dts: mediatek: mt6789: Add the deep idle states | damnms |
| 0191 | arm64: dts: mediatek: Add Xiaomi Redmi Pad | damnms |

### 0192–0194 analog audio on USB-C

Status: **gaps, see text**. Tested in QEMU with simulated chips. On the tablet the switch goes to audio and back to USB, not tested with an adapter. The differences of the ET7480 and the DIO4480 come from the vendor kernel, no data sheet is public. The chip on the tablet has the ID 0x49, its maker is unknown.

Apply first: 0047, 0105

Lists: `devicetree@vger.kernel.org`, `linux-usb@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0192 | dt-bindings: usb: fcs,fsa4480: Add ETEK ET7480 | damnms |
| 0193 | usb: typec: fsa4480: Add support for ET7480 and DIO4480 | damnms |
| 0194 | usb: typec: wusb3801: Switch the connector for audio adapters | damnms |

### 0195–0197 accessory detection of the PMIC

Status: **gaps, see text**. Tested in QEMU with a simulated PMIC. On the tablet it sees the open line without an adapter, not tested with headphones. Only for boards with the analog audio on USB-C; a 3.5 mm jack needs the plug detection of the unit, which is missing.

Works only with: 0001, 0002

Lists: `devicetree@vger.kernel.org`, `linux-sound@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0195 | dt-bindings: sound: Add the MediaTek MT6358 accessory detection | damnms |
| 0196 | ASoC: codecs: Add a driver for the MT6358 accessory detection | damnms |
| 0197 | mfd: mt6397: Add the accessory detection of the MT6358 | damnms |

### 0198–0199 headset jack of the sound card

Status: **gaps, see text**. On the tablet Android follows a report from a test module, for playback and recording. Not tested with headphones.

Apply first: 0155–0159

Works only with: 0192–0197

Lists: `devicetree@vger.kernel.org`, `linux-sound@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0198 | ASoC: dt-bindings: mediatek,mt6789-mt6366: Add the accessory detection | damnms |
| 0199 | ASoC: mediatek: mt6789-mt6366: Add a headset jack | damnms |

### 0200–0202 devicetree for headphones and proximity sensor

Status: **gaps, see text**. Tested on the tablet, the headphones without an adapter. The electrodes of the proximity sensor come from a table in the vendor firmware, each has values of its own; how they change with a hand was not tested. The driver reports the difference to a running average, so a single read gives 0; with an event switched on the chip stays awake and the values move. Nothing uses them yet.

Apply first: 0188–0191 and what they need, 0158, 0192, 0195, 0198

Lists: `devicetree@vger.kernel.org`, `linux-iio@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0200 | arm64: dts: mediatek: mt8781-xiaomi-yunluo: Add headphones | damnms |
| 0201 | dt-bindings: iio: proximity: semtech,sx9324: Add SX9325 | damnms |
| 0202 | arm64: dts: mediatek: mt8781-xiaomi-yunluo: Add the proximity sensor | damnms |

### 0203–0204 DVFSRC and interconnect fixes

Status: **ready for a human review**. Independent fixes, found while the MT6789 was added. Checked on the tablet as part of the whole series.

Lists: `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0203 | soc: mediatek: mtk-dvfsrc: Do not read past the OPP table | damnms |
| 0204 | interconnect: mediatek: Use the bandwidth that the core works out | damnms |

### 0205–0209 DVFSRC of the MT6789

Status: **gaps, see text**. Measured on the tablet, the numbers are in [HARDWARE.md](../HARDWARE.md). The start without the SPM firmware (0208) was tested in QEMU only.

Apply first: 0203, 0204

Lists: `devicetree@vger.kernel.org`, `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0205 | dt-bindings: soc: mediatek: dvfsrc: Add MT6789 | damnms |
| 0206 | dt-bindings: regulator: mediatek,mt6873-dvfsrc-regulator: Add MT6789 | damnms |
| 0207 | dt-bindings: interconnect: mediatek,mt8183-emi: Add MT6789 | damnms |
| 0208 | soc: mediatek: mtk-dvfsrc: Add support for MT6789 | damnms |
| 0209 | regulator: mtk-dvfsrc: Add support for MT6789 | damnms |

### 0210–0211 core voltage of the display domain, decoder clock

Status: **gaps, see text**. Tested on the tablet. 0210 asks for one fixed voltage, because the clocks behind the domain have fixed rates.

Apply first: 0052–0058, 0061–0063

Lists: `linux-clk@vger.kernel.org`, `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0210 | pmdomain: mediatek: Ask for a core voltage for the MT6789 display domain | damnms |
| 0211 | clk: mediatek: mt6789: Do not pass the decoder rate on to the PLLs | damnms |

### 0212 memory bandwidth of the display

Status: **gaps, see text**. No underrun on the tablet. The bandwidth follows from the pixel clock and is made for the 60 Hz of this panel; a general version has to use the mode.

Apply first: 0031–0036, 0052, 0117–0130

Lists: `devicetree@vger.kernel.org`, `dri-devel@lists.freedesktop.org`

| Patch | Subject | Author |
|---|---|---|
| 0212 | drm/mediatek: Ask for memory bandwidth | damnms |

### 0213–0214 decoder follows the load

Status: **gaps, see text**. Tested on the tablet up to 1440p60. User space does not tell the frame rate, so the driver assumes 60 pictures per second.

Apply first: 0137–0142

Lists: `devicetree@vger.kernel.org`, `linux-media@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0213 | dt-bindings: media: mediatek,mt6789-vcodec-dec: Add operating points | damnms |
| 0214 | media: mediatek: vcodec: mt6789: Scale the decoder with the load | damnms |

### 0215–0216 core voltage of the SD host

Status: **ready for a human review**. The request was tested in QEMU, and on the tablet with a microSD card. Without 0218 no devicetree uses it.

Lists: `devicetree@vger.kernel.org`, `linux-mmc@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0215 | dt-bindings: mmc: mtk-sd: Add a core supply for MT6789 | damnms |
| 0216 | mmc: mtk-sd: Ask for a core voltage on MT6789 | damnms |

### 0217 memory bandwidth of the CPU

Status: **gaps, see text**. Tested on the tablet. Expect the question why a cpufreq driver measures the load.

Lists: `linux-pm@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0217 | cpufreq: mediatek-hw: Ask for memory bandwidth | damnms |

### 0218 devicetree for core voltage and memory rate

Status: **gaps, see text**. Goes after the bindings and drivers of 0205 to 0215.

Apply first: 0188–0190 and what they need

Lists: `devicetree@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0218 | arm64: dts: mediatek: mt6789: Scale core voltage and memory rate | damnms |

### 0219–0223 weak battery

Status: **gaps, see text**. Tested on the tablet with raised thresholds, not with an empty battery.

Apply first: 0150, 0151, 0188–0191 and what they need, 0195–0197, 0200

Lists: `devicetree@vger.kernel.org`, `linux-pm@vger.kernel.org`, `mfd@lists.linux.dev`

| Patch | Subject | Author |
|---|---|---|
| 0219 | dt-bindings: power: supply: Add MediaTek MT6358 battery limiter | damnms |
| 0220 | power: supply: Add MediaTek MT6358 battery limiter | damnms |
| 0221 | mfd: mt6397: Add the battery limiter of the MT6358 | damnms |
| 0222 | arm64: dts: mediatek: mt6789: Add the GPU rate for a weak battery | damnms |
| 0223 | arm64: dts: mediatek: yunluo: Slow down when the battery is weak | damnms |

### 0224–0228 GPU up to 1003 MHz

Status: **gaps, see text**. Tested on the tablet: all ten rates, both supplies stay within the voltages of the vendor kernel; the order of the steps between them was checked in QEMU only. 1003 MHz computes and draws 4 % faster than 962 MHz. The bandwidth in 0228 comes from one drawing test on this tablet, other loads may need less.

Apply first: 0080–0083, 0188–0191 and what they need, 0200, 0218, 0222

Lists: `devicetree@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0224 | soc: mediatek: mtk-regulator-coupler: Add support for MT6789 | damnms |
| 0225 | arm64: dts: mediatek: yunluo: Let the SRAM voltage follow the GPU | damnms |
| 0226 | arm64: dts: mediatek: mt6789: Add the GPU rates up to 1003 MHz | damnms |
| 0227 | dt-bindings: gpu: mali-bifrost: Add interconnects | damnms |
| 0228 | arm64: dts: mediatek: mt6789: Ask for memory bandwidth for the GPU | damnms |

### 0229 UFS encryption fix

Status: **ready for a human review**. The engine runs on the tablet. Its failure was provoked in QEMU only, it was not seen on hardware.

Lists: `linux-scsi@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0229 | scsi: ufs: core: Refuse encrypted requests when the crypto engine is off | damnms |

### 0230–0235 image signal processor

Status: **gaps, see text**. The scaler was tested on the tablet with both sensors and 8, 10 and 12 bits, 12 bits only with the rear one. The statistics, colours and noise reduction of the processor are missing. Some register bits were found by experiments, nobody but the vendor knows their full meaning. Needs a report of `v4l2-compliance`. MediaTek posted the pixel formats of 0230 with other drivers, compare with the newest version first.

Apply first: 0160, 0161, 0188–0191 and what they need, 0200, 0218

Lists: `devicetree@vger.kernel.org`, `linux-media@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0230 | media: uapi: Add packed Full-G Bayer formats of MediaTek | damnms |
| 0231 | dt-bindings: media: Add MediaTek MT6789 image signal processor | damnms |
| 0232 | media: mt6789-camif: Separate the receiver from its output | damnms |
| 0233 | media: mt6789-camif: Add the scaler of the image signal processor | damnms |
| 0234 | arm64: dts: mediatek: mt6789: Add image signal processor | damnms |
| 0235 | arm64: dts: mediatek: yunluo: Enable image signal processor | damnms |

### 0236 URBs that go back at the same time

Status: **ready for a human review**. A bug of the musb host driver in Linux 7.4, not of this SoC. When a sound card stops while the controller finishes a packet, the driver writes into freed memory or keeps the endpoint for ever; the next change of the interface then dereferences NULL and the system crashes. Found with KASAN in QEMU by `bau/pruefung/musb-qmu-test.c` with `dauer=15`, which failed within two rounds before and passed 6581 rounds with the patch. On the tablet `bau/pruefung/musb-abbruch-test.c` unlinks from two CPUs: a restart within seconds before, 122000 rounds without an error with the patch. The crash log of a user shows the NULL pointer, `usb_set_interface()` called by a music player with its own USB driver.

Lists: `linux-usb@vger.kernel.org`

Apply first: 0022

| Patch | Subject | Author |
|---|---|---|
| 0236 | usb: musb: host: Fix use after free when URBs go back at the same time | damnms |

### 0237–0238 queues for isochronous transfers

Status: **ready for a human review**. The FIFO of the USB controller holds one packet, and the CPU has to load the next one within 125 us. If it is late, a packet is missing and a sound card crackles. The queue management unit of the controller (QMU) works through a list of 32 ms on its own; the kernel of Xiaomi uses it, too. 0237 adds the hooks to the host side of musb, 0238 the queue for the MT6789. Measured on the tablet as a USB gadget with `android/tablet/usbton/`, which runs the same registers and descriptors, under load on all CPUs: 136 of 47224 packets missing with the FIFO, none of 47360 with the queue, also when it is filled every 28 ms only. In host mode the queue started, filled and stopped there without a device. A user plays 192 kHz through a sound card without a gap. `qemu/usb-host-test.py` checks order, long URBs, unlinking and errors with a model of the queue. Endpoints with several packets per microframe, such as those of most webcams, keep the FIFO.

Lists: `linux-usb@vger.kernel.org`

Apply first: 0104–0109, 0236

| Patch | Subject | Author |
|---|---|---|
| 0237 | usb: musb: host: Let the glue layer queue isochronous transfers | damnms |
| 0238 | usb: musb: mediatek: Use the queues of the MT6789 for isochronous URBs | damnms |

### 0239–0240 voice over Bluetooth

Status: **gaps, see text**. The firmware exchanges the packets of SCO and eSCO links with the CPU over a memory and not over the serial interface. The driver turns them into SCO packets of the HCI and codes CVSD, which the host expects from the controller. Tested on the tablet with a Sony WH-1000XM3: microphone and output with mSBC and with CVSD, 30 s each without a loss. Not tested: LC3 and links that the headset starts. `sound/soc/mediatek/common/mtk-btcvsd.c` uses the same memory as a sound card; expect the question why this driver does not.

Apply first: 0170–0177

Lists: `devicetree@vger.kernel.org`, `linux-bluetooth@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0239 | dt-bindings: net: bluetooth: mediatek,mt7622-bluetooth: Add voice memory | damnms |
| 0240 | Bluetooth: btmtkuart: Support voice on the MT6789 | damnms |

### 0241 HEVC encoder

Status: **gaps, see text**. Works on the tablet up to 2000x1200, 44 pictures of 1080p per second at the lowest rate. The register values come from recordings of the encoder library of the vendor.

Apply first: 0138–0142

Lists: `linux-media@vger.kernel.org`

| Patch | Subject | Author |
|---|---|---|
| 0241 | media: mediatek: mt6789-venc: Add HEVC | damnms |

### 0242–0243 picture improvement

Status: **gaps, see text**. The colour values are the registers of the vendor system, read on the running tablet. The curve for dark areas is a model of 45 pictures measured there. Tested on the tablet: registers, interrupts only above 8000 lx, on and off with the screen. Not tested in the sun. The values belong to this tablet and sit in the driver; expect the question for a devicetree binding or a DRM property.

Apply first: 0031–0036, 0052, 0117–0130

Lists: `dri-devel@lists.freedesktop.org`, `linux-mediatek@lists.infradead.org`

| Patch | Subject | Author |
|---|---|---|
| 0242 | drm/mediatek: Tune the colours of the Redmi Pad | damnms |
| 0243 | drm/mediatek: aal: Brighten dark areas in sunlight | damnms |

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
| 0022 | scsi: ufs: mediatek: Let the crypto engine run with "plain" | damnms | `ufs_mediatek.plain=1`, which the systems here use, leaves out the power saving of the host driver and left out the crypto engine, too. |
| 0023 | scsi: ufs: mediatek: Add a switch for power saving with "plain" | damnms | `ufs_mediatek.powersave`: 1 gates the clocks, which the boot image sets: awake with the display off the tablet draws 46 instead of 58 mA, files written with many pauses were right. 2 shall also put the storage to sleep, but it stayed active on the tablet. |
| 0024 | arm64: Pass on that the bootloader wants the recovery | damnms | Belongs to 0003. For the recovery in the partition `boot`. |
| 0025 | arm64: dts: mediatek: yunluo: Add the voice memory of Bluetooth | damnms | Belongs to 0021. |

## Series android

Not for mainline. 0001 to 0003, 0005, 0006 and 0008 come from the Android common kernel. 0004 passes the encryption on to the storage controller like its dm-default-key and gives `/data` the format that dm-default-key of the Android common kernel has, its marks for the block layer, fscrypt and f2fs follow the ones there.

| Patch | Subject | Author |
|---|---|---|
| 0001 | ANDROID: usb: gadget: configfs: Add Uevent to notify userspace | Lee Jones |
| 0002 | ANDROID: mm/memfd-ashmem-shim: Introduce shim layer | Isaac J. Manjarres |
| 0003 | ANDROID: mm: shmem: Use memfd-ashmem-shim ioctl handler | Isaac J. Manjarres |
| 0004 | ANDROID: dm-inlinecrypt: Add Android's target default-key | damnms |
| 0005 | ANDROID: netfilter: xt_quota2: Add the quota match of Android | JP Abgrall |
| 0006 | ANDROID: cgroups: Relax permissions on moving tasks between cgroups | Lee Jones |
| 0007 | netfilter: xt_IDLETIMER: Send a uevent when the state changes | damnms |
| 0008 | ANDROID: uid_sys_stats: Count CPU time and I/O per app | Jin Qian |
