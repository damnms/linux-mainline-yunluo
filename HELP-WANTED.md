# Help wanted: open drivers and closed firmware

This tablet should run with Linux for as long as the hardware lives. Two things stand in the way: drivers that are open but not in Linux, and programs that exist only as binaries. This page lists both, for people who want to take one of them on.

State: 25 December 2026, one tablet with 4 GB of memory. "Unknown" means that nobody here has checked it. Effort and benefit are estimates.

## Rules for contributions

- Work from public documentation, from GPL source code, and from what you observe yourself at the interface between Linux and the part: registers, messages, timing. Name the source of every value.
- **Leaked source code or documents are not accepted**, nor is anything derived from them.
- Do not add firmware, excerpts of its code, keys, serial numbers or calibration data to this repository, to issues or to pull requests.
- Whether you may analyse a binary depends on the law where you live. Check that first.
- This project does not look for ways around signature checks or copy protection. Where a part is signed, the way forward is an open program at a place that is not signed, or the documented interface to the part.
- **A write to the bootloader partitions can destroy the tablet.** Nothing on this page needs one as a first step.

## Open software that has to get into Linux

The source code is there, GPL or better. No reverse engineering is needed.

| Part | Today | Way into Linux | Effort | Benefit |
|---|---|---|---|---|
| WiFi | `mt76/mt7615` works and is the default, `mainline/0167` to `0175` | tests with a second device, close the gaps, review, see [below](#wifi-and-bluetooth) | medium | very high |
| Bluetooth | `btmtkuart` finds devices, `mainline/0165` and `0166` | test pairing and sound, review, see [below](#wifi-and-bluetooth) | small to medium | very high |
| Power and start of the radio | `mtk-connsys`, `mainline/0159` to `0164` | an agreement about the interface to the Bluetooth driver, see [below](#wifi-and-bluetooth) | medium | very high, both radios need it |
| Drivers and MT6789 support in `patches-yunluo/mainline` | 181 patches, nothing sent | review, own `Signed-off-by`, posting; the [README](patches-yunluo/README.md) names the gaps of each series | small to medium for each series | very high |
| Devicetree of the bootloader, `local/0001` | our devicetree is built into the kernel image | a bootloader that loads ours, see [LK](#bootloader-lk) | medium | high |
| Panel power, `local/0013` and `0014` | private interface between the panel and the KTZ8866 | regulators for the bias supply of the KTZ8866 | small | small |
| Deep sleep switches, `local/0009` | all steps on by default, one hour of standby and 20 restarts tested | some weeks of daily use, then drop the switches | small | high |
| Secure world, `local/0004`, `0018`, `0019`, `treiber/isee` | MICROTRUST's GPL driver as a module | a new driver for the `tee` subsystem; the protocol is not the one of OP-TEE | large | medium |
| GPU hangs in Mesa, `android/quellen/mesa` | a patch of lexia lim reports them, WebView blocks WebGL without it; not in Mesa itself | review and a merge request, by its author | small | medium, for every tablet with a Mali before v10 |
| Memory and core voltage scaling (DVFSRC), bandwidth control | missing | MT6789 data for `mtk-dvfsrc` and an interconnect driver; the vendor kernel has both | medium | medium, not measured |
| Command queue (GCE) | missing | MT6789 data for `mtk-cmdq-mailbox` | small | small, needed for the scaler |
| Scaler (MDP), JPEG encoder | missing | variants of the mainline drivers, not checked how close they are | medium | small |
| Encryption in the UFS controller | the CPU encrypts | the crypto support of the UFS core; the way the keys get in is unknown | medium | small |
| Fast charging with 9 V | built in, off by default, tested in QEMU only: `local/0011`, `0012` | tests with chargers, then `bq25890` | medium | medium |

`local/0002`, `0003`, `0005` to `0008`, `0010` and `0017` are test aids or belong to this one tablet and stay out. `local/0015` and `0016` describe the radio for MediaTek's driver and go away with it; the nodes of `local/0020` then move into the devicetree of the board.

### WiFi and Bluetooth

The radio is a block in the SoC, `soc2_2` in MediaTek's names, with an MT6631 as the analog part: 802.11ac with one antenna, and Bluetooth. It belongs to the first CONNAC generation.

Both work with mainline drivers, `mt76/mt7615` and `btmtkuart`, and with the firmware as it is. The patches are `mainline/0159` to `0175`; nothing of it has been sent. These drivers are the default, [BUILDING.md](BUILDING.md#open-drivers-for-wifi-and-bluetooth) says how to change to MediaTek's.

| Part | What is known |
|---|---|
| Power and start | `mtk-connsys` switches on the supplies, copies the firmware of the radio's processor to reserved memory and releases its reset. The firmware needs a few WMT commands before a radio starts, and these go through the serial port of Bluetooth. WiFi therefore waits for `btmtkuart` |
| WiFi | a variant of `mt7615`, a relative of the MT7663 with one stream. The CPU copies two regions of the firmware to memory, there is no ROM patch, data goes through ring 0 and commands through ring 15. The firmware owns the registers of MAC and PHY |
| Bluetooth | `btmtkuart` over the BTIF, a serial port with extra registers |
| Sleep | the radio's processor sleeps only after a WMT command from Linux, else it keeps the 26 MHz oscillator running, even with both radios off. The driver sends it after 100 ms without traffic and before suspend, and wakes the processor with a line of the BTIF |
| Tested on the tablet | scan, connection on 2.4 and 5 GHz, 240 to 248 Mbit/s to the tablet and 182 to 197 from it, reconnecting with the screen off, a suspend with the connection kept, three minutes of suspend with both radios on at 9.9 mA, start and stop of an access point on 2.4 and 5 GHz, an access point beside a connection on the same and on another channel, a Wi-Fi Direct group on 2.4 and 5 GHz, scan for Bluetooth devices |
| Transmit power | the driver sends the tables and commands of the vendor driver. For Switzerland they were compared in QEMU and are identical. 31 countries share this table, in all others the driver does not transmit |

What is missing:

| Gap | Kind of work |
|---|---|
| A second device: a client at the hotspot, a peer with Wi-Fi Direct, Bluetooth headphones | test on the tablet |
| [The cut off answer](#the-cut-off-answer-of-the-radios-processor) to the sleep command | find the cause |
| Power limits of other countries | they are a table in the driver. Upstream will probably ask for the regulatory database and limits in the devicetree |
| Radar detection | missing, these channels are closed for hotspot and Wi-Fi Direct |
| `mt7615e` could not be removed cleanly after a long sleep | cause unknown. The radio then starts only after a reboot. Not tested again since the radio's processor sleeps |
| Standby over hours | measured for one hour: 9.9 mA, the 26 MHz oscillator is off 91 % of the time with both radios on. With WiFi alone it was 97 % over three minutes. A whole night was not measured |
| Factory data | the drivers read `WIFI` and `BT_Addr` as firmware files. Upstream will probably ask for NVMEM |
| Firmware | not in linux-firmware, only MediaTek can change that |

#### The cut off answer of the radio's processor

Shortly after boot, in 4 of 10 starts of one test and in none of 25 starts of a later one, only the first byte of the answer to the sleep command arrives.

| | |
|---|---|
| Command | WMT opcode `0x03`, "sleep": `01 03 01 00 01` in an STP frame of 11 bytes. `mtk-connsys` sends it through `btmtkuart` |
| Expected | a frame of 12 bytes, `80 40 06 00`, `02 03 02 00 00 01`, `00 00`. It normally arrives in less than 1 ms |
| Seen | a single `80` after about 7 ms, then nothing for a second. Meanwhile the BTIF reports no further data |
| After it | a break on the BTIF wakes the processor, and it reports that with a complete frame. The same sleep command then works |
| Today | the driver drops the byte, wakes the processor and repeats the command up to three times. Bluetooth waits up to about 1 s. The log shows `incomplete packet: 0 bytes missing` and `MCU does not sleep (-110)` |
| Effect without that | Bluetooth fails for about 17 s, because the receiver takes the next answers for the rest of the frame |
| Unknown | whether the processor falls asleep before its answer has left the FIFO, whether the BTIF loses the rest, and why it happens only shortly after boot |
| First step | trace `serdev_device_write_buf`, `ttyport_receive_buf` and the interrupts of the BTIF during a start, and compare the order of the steps with `wmt` in MediaTek's driver. **Such a trace contains the Bluetooth address, remove it before you post one** |

First step for the radio as a whole: test with a second device and report the kernel log. After that, `mainline/0160` is useful alone and small. **Do not transmit with other limits, another country table or other calibration data than those of the vendor driver.**

## Closed parts

| Part | Runs on | Signed | Effort | Benefit |
|---|---|---|---|---|
| [WiFi firmware](#firmware-of-the-radio) | radio | unknown, partly encrypted | very large | high |
| [Bluetooth firmware](#firmware-of-the-radio) | radio | unknown | very large | high |
| [Firmware of the radio's processor](#firmware-of-the-radio) | radio | unknown | very large | high |
| [Touch firmware NT36523](#touch-firmware-nt36523) | touch controller | unknown, checksums | large | medium |
| [SSPM](#sspm) | SoC | yes | large | medium |
| [MCUPM](#mcupm) | SoC | yes | large | medium |
| [SPM](#spm) | SoC | yes | large | high |
| [DPM](#dpm) | SoC | yes | very large | small |
| [SCP, sensor hub](#scp-sensor-hub) | SoC | yes | medium | medium |
| [Camera processor CCU and image processing](#camera-processor-ccu-and-image-processing) | SoC and CPU | unknown | very large | medium |
| [Preloader](#preloader) | CPU | yes | very large | high |
| [Bootloader LK](#bootloader-lk) | CPU | yes | medium for a second stage | high |
| [Trusted firmware, BL31](#trusted-firmware-bl31) | CPU | yes | very large | high |
| [GenieZone, hypervisor](#geniezone-hypervisor) | CPU | yes, probably encrypted | very large | small |
| [Secure world with KeyMint and Gatekeeper](#secure-world-with-keymint-and-gatekeeper) | CPU | the image yes, its programs unknown | very large | medium |
| `pi_img`, 8 KB, "picachu" in the boot log | unknown | yes | unknown | unknown |
| Widevine | CPU | – | – | closed, out of scope |

"Signed: yes" means that the image carries two certificates; for nearly all of them the boot log also reports a successful check. The preloader has a format of its own, see there. The tablet the log comes from is unlocked and still checks. What happens after a failed check is unknown, and trying it risks the tablet.

Not needed, because the tablet works without them: the video processor VCP (switched off in Xiaomi's devicetree), firmware for the Mali-G57 (`panfrost` loads none) and for the video codecs. No use of an audio DSP was found in the devicetree; the CPU handles the sound. The command queue GCE needs no firmware file in the vendor driver; a mainline driver exists for it.

### Firmware of the radio

| | |
|---|---|
| Does | WiFi: scanning, connection, rates, power saving. Bluetooth: the controller. The third image runs the processor all of them share |
| Files | `WIFI_RAM_CODE_soc2_2_1d_1.bin` and `soc2_2_ram_wifi_1d_1_hdr.bin`, `soc2_2_ram_bt_1d_1_hdr.bin`, `soc2_2_ram_mcu_1d_1_hdr.bin` in `/vendor/firmware` |
| Processor | unknown; the drivers call the WiFi core "N9" |
| Signed | unknown. The driver checks no signature. Three of the five regions of the WiFi file are marked as encrypted, they are about 14 of 690 KB |
| Known | file formats, load addresses, commands and events: `gen4m`, `wmt` and `mt76` are open. The open drivers of this repository load all four files |
| Open | which commands the firmware supports beyond those `gen4m` sends; the format of the calibration data compared to `mt76` |
| First step | a list of commands and answers, recorded with one of the two open drivers |
| Estimate | An open firmware is very large work, and radio rules apply to it. The open **driver** already brings most of the benefit |

### Touch firmware NT36523

| | |
|---|---|
| Does | turns the measurements of the sensor into finger positions, and recognises gestures such as the double tap |
| File | `novatek_nt36523_L83_fw01.bin`, 192 KB, in `/vendor/firmware`. It is loaded into the RAM of the controller after every reset of the panel |
| Processor | unknown |
| Signed | unknown. The driver writes checksums for two parts, code and data; no signature is known |
| Known | download, checksums, event buffer and the commands for sleep: `mainline/0122`; the double tap: `mainline/0124`. The vendor driver is GPL |
| Open | raw data of the sensor (32 × 48), the other gestures, all other commands |
| First step | the other gestures: the GPL driver of the vendor (`drivers/input/touchscreen/nt36523`) shows the events. This needs no change of the firmware |
| Estimate | gestures small, open firmware large; benefit medium, because the file only works with this panel and Xiaomi has to provide it |

### SSPM

| | |
|---|---|
| Does | power management outside of the CPU. The vendor kernel sends it requests for GPU, memory bus, PMIC, thermal limits and suspend |
| Where | partition `sspm`, image `tinysys-sspm`; registers at `0x10400000`; 1.5 MiB of reserved memory |
| Processor | unknown |
| Signed | yes |
| Known | mailboxes, message numbers and an SCMI node (`arm,scmi`) with one vendor protocol, `0x80`: `drivers/misc/mediatek/sspm` and `mt6789.dts` in the vendor kernel. Coreboot ships the same kind of firmware for the MT8186, also as a binary |
| Open | what it does without requests. Under this kernel it runs, but nobody talks to it |
| First step | the SCMI base protocol from mainline over a mailbox driver, only reading |
| Estimate | interface medium, open firmware large; benefit medium |

### MCUPM

| | |
|---|---|
| Does | clock, voltage and idle states of the CPU clusters |
| Where | partition `mcupm`, image `tinysys-mcupm-RV33_A`; `0x0c540000`; 1 MiB of reserved memory |
| Processor | "RV33" according to the name of the image, probably RISC-V like the "RV55" of the [SCP](#scp-sensor-hub) |
| Signed | yes |
| Known | message numbers for CPU clock, idle, suspend and voltage: `drivers/misc/mediatek/mcupm` in the vendor kernel. CPU clock and idle states work in mainline without a message to it |
| Open | how it decides, and what the messages would improve |
| First step | describe the mailbox and the state it shows in memory, read-only |
| Estimate | large; benefit medium |

### SPM

| | |
|---|---|
| Does | puts memory, PLLs and the 26 MHz oscillator to sleep when all CPUs sleep |
| Where | partition `spmfw`, 10 KB; registers at `0x10006000` |
| Processor | unknown, a small sequencer inside the power manager |
| Signed | yes |
| Known | the calls into BL31 for sleep and for the wakeup sources: `mainline/0158`. TF-A has an open SPM driver for the MT8186; coreboot ships the program for the sequencer of that SoC as a binary |
| Open | the instruction set, the conditions that keep the tablet awake, the voltage of the core in sleep |
| First step | compare the registers before and after a sleep with TF-A's MT8186 driver and document them |
| Estimate | large; benefit high: about 10 mA in standby are left |

### DPM

| | |
|---|---|
| Does | low power states of the memory, according to coreboot, which uses such a firmware for the MT8192 |
| Where | partition `dpm`, images `dpmpm`, `dpmdm`, `dpmpt` |
| Processor | unknown |
| Signed | yes |
| Known | nothing beyond the names |
| Open | everything |
| First step | look for the interface in the vendor kernel and in coreboot |
| Estimate | very large, a mistake corrupts memory; benefit small |

### SCP, sensor hub

| | |
|---|---|
| Does | reads the sensors while the CPU sleeps, counts steps, listens for a wake word |
| Where | partition `scp`, images `tinysys-scp-RV55_A` and `_dram`; `0x10500000`; 4 MiB of reserved memory |
| Processor | "RV55" according to the name of the image. The open firmware for the MT8188 uses the same name for its RISC-V core (`rv32i`) |
| Signed | yes, as far as the bootloader loads it |
| Known | registers and mailboxes: `drivers/misc/mediatek/scp` in the vendor kernel. Mainline has `mtk_scp` for the MT8186, MT8188, MT8192 and MT8195, which loads a firmware from Linux. The ChromiumOS EC project has [open firmware](https://chromium.googlesource.com/chromiumos/platform/ec/+/refs/heads/firmware-geralt-15842.B-main/chip/mt_scp/) for the SCP of the MT8188 and others |
| Open | whether Linux may load its own program into the SCP of the MT6789 or whether the secure firmware blocks it |
| First step | in the rescue system, read the control registers of the SCP and compare them with the MT8188 variant of `mtk_scp` |
| Estimate | medium if Linux may load it, else not possible; benefit medium: step counter, wake word. **The best candidate for an open firmware on this tablet** |

### Camera processor CCU and image processing

| | |
|---|---|
| Does | exposure, white balance and focus for the camera ISP |
| Files | `lib3a.ccu` in `/vendor/firmware`, 2.6 MB, and many libraries in `/vendor/lib64` (`libcamalgo.*`, `libmtkisp_metadata.so`, tuning per sensor) |
| Processor | the file is an ELF for ARCv2; the libraries are arm64 |
| Signed | unknown |
| Known | the vendor kernel has GPL drivers for the ISP and the CCU, but user space fills in most of the registers. The receiver works in mainline, `mainline/0150` |
| Open | the meaning of the ISP registers |
| First step | the first ISP stage, which writes raw pictures and statistics: describe its registers from the vendor kernel driver |
| Estimate | very large; benefit medium. libcamera's software ISP takes the pictures today |

### Preloader

| | |
|---|---|
| Does | first program after the boot ROM: sets up the memory, loads and checks everything else |
| Where | `preloader_raw_a` and `_b`, about 360 KB; `bl2_ext` in the partition `lk` belongs to the same stage |
| Processor | the arm64 CPU |
| Signed | yes, the boot log reports that secure boot is on (`sbc_en = 1`) |
| Known | the order of the start from the boot log. Coreboot replaces this stage on Chromebooks with the MT8186; its memory training is a binary there, too |
| Open | the memory training for this board |
| First step | none on the tablet. **A wrong preloader makes it unusable.** Useful is a comparison of the clock and PMIC setup with coreboot's MT8186 code |
| Estimate | very large; benefit high in theory. With secure boot on, an own preloader cannot replace this one |

### Bootloader LK

| | |
|---|---|
| Does | fastboot, picks the slot, loads the helper processors and the kernel, changes the devicetree |
| Where | partition `lk`, images `lk`, `aee`, `lk_main_dtb` |
| Processor | the arm64 CPU |
| Signed | yes. The kernel image after it may be unsigned on an unlocked tablet |
| Known | what it hands over: devicetree, reserved memory, picture. [Little Kernel](https://github.com/littlekernel/lk) itself is open, MediaTek's version is not |
| Open | whether U-Boot runs on this tablet. The postmarketOS wiki has a [page about the MT6789](https://wiki.postmarketos.org/wiki/MediaTek_MT6789) |
| First step | U-Boot as a second stage, packed like a kernel into `boot_b`. The signed parts stay as they are, the way back is the old `boot_b` |
| Estimate | medium; benefit high: own devicetree, boot menu, a start from the microSD card, and `local/0001` can go |

### Trusted firmware, BL31

| | |
|---|---|
| Does | the highest privilege level: switches CPUs, idle states, deep sleep, protects registers |
| Where | partition `tee`, image `atf`, 192 KB |
| Processor | the arm64 CPU, EL3 |
| Signed | yes |
| Known | PSCI and the calls mainline uses: `mtk_sip_svc.h`, `mainline/0158`. [TF-A](https://www.trustedfirmware.org/projects/tf-a/) is open and has ports for the MT8186 and MT8188. A port for the MT6789 was not found |
| Open | the other calls of the vendor kernel and the setup of the memory protection |
| First step | a list of all calls (`MTK_SIP_*`) in the vendor kernel with arguments and effect, compared with TF-A's MT8186 port |
| Estimate | the list small, a port very large; benefit high. The signature keeps a port off this tablet, but it would serve boards with the same SoC |

### GenieZone, hypervisor

| | |
|---|---|
| Does | MediaTek's hypervisor; the image `mkp_service` protects the memory of the vendor kernel |
| Where | partition `gz`, images `gz`, `mkp_service`, `unmap2` |
| Processor | the arm64 CPU, probably EL2 |
| Signed | yes. The content looks like random data, so it is probably encrypted |
| Known | Linux starts in EL1, so KVM is not available. The vendor kernel has the open side in `drivers/misc/mediatek/geniezone` |
| Open | what stays active under this kernel |
| First step | list the calls of the vendor driver and check in the rescue system which of them answer |
| Estimate | very large; benefit small |

### Secure world with KeyMint and Gatekeeper

| | |
|---|---|
| Does | keeps keys and counts wrong PINs, with the RPMB of the internal storage |
| Where | partition `tee`, image `tee`, 3.2 MB, by MICROTRUST; in `/vendor`: `teei_daemon`, the KeyMint service, `gatekeeper.beanpod.so`, 15 programs in `thh/ta` |
| Processor | the arm64 CPU, in the secure state |
| Signed | the image yes; the programs unknown. Four of the 15 have a different file format |
| Known | the driver is GPL (`treiber/isee`), with shared memory, interrupt and calls. Android starts with KeyMint and Gatekeeper from there. A PIN works once the driver may write two blocks of the RPMB, which is off by default. `treiber/isee-rpmb` shows every access to the RPMB |
| Open | the protocol between `teei_daemon`, KeyMint and their programs |
| First step | an open replacement for `teei_daemon`: record what it reads and writes at the driver. **Keep the RPMB closed**: what is written there cannot be undone |
| Estimate | `teei_daemon` large, everything very large; benefit medium. OP-TEE cannot replace the signed image |

A simpler way to protect the data today is a long password. See `YUNLUO_TEE` in [BUILDING.md](BUILDING.md#files-from-your-own-tablet).

## Where to start

| You know | Take |
|---|---|
| Linux drivers | `mtk-connsys` and its interface to `btmtkuart` |
| WiFi drivers | review of the MT6789 variant of `mt7615`, removal after a long sleep |
| Serial ports or MediaTek's WMT | [the cut off answer](#the-cut-off-answer-of-the-radios-processor) |
| The same tablet | hotspot, Wi-Fi Direct and Bluetooth headphones |
| Kernel process | one of the series marked "ready for a human review" in the [patch list](patches-yunluo/README.md) |
| Bootloaders | U-Boot as a second stage |
| Microcontrollers | SCP |
| Little time | the list of the BL31 calls |

[HARDWARE.md](HARDWARE.md) lists every part of the tablet. The vendor kernel is at <https://github.com/xiaomi-mt6789-devs/kernel_xiaomi-yunluo>. Open an issue before you start something large, so that nobody does the same work twice.
