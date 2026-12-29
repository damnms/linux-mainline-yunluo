# Help wanted: open drivers and closed firmware

This tablet should run with Linux for as long as the hardware lives. Two things stand in the way: drivers that are open but not in Linux, and programs that exist only as binaries. This page lists both, for people who want to take one of them on.

State: 29 December 2026, one tablet with 4 GB of memory. "Unknown" means that nobody here has checked it. Effort and "what it would bring" are estimates.

## Rules for contributions

- Work from public documentation, from GPL source code, and from what you observe yourself at the interface between Linux and the part: registers, messages, timing. Name the source of every value.
- **Leaked source code or documents are not accepted**, nor is anything derived from them.
- Do not add firmware, excerpts of its code, keys, serial numbers or calibration data to this repository, to issues or to pull requests.
- Whether you may analyse a binary depends on the law where you live. Check that first.
- This project does not look for ways around signature checks or copy protection. Where a part is signed, the way forward is an open program at a place that is not signed, or the documented interface to the part.
- **A write to the bootloader partitions can destroy the tablet.** Nothing on this page needs one as a first step.

## Open software that has to get into Linux

The source code is there, GPL or better. No reverse engineering is needed.

| Part | Today | Way into Linux | Effort | What it would bring |
|---|---|---|---|---|
| WiFi | `mt76/mt7615` works and is the default, `mainline/0177` to `0185` | tests with a second device, close the gaps, review, see [below](#wifi-and-bluetooth) | medium | WiFi works with a plain Linux kernel and stays maintained there |
| Bluetooth | `btmtkuart` works with a headset and a mouse, `mainline/0175` and `0176` | test a keyboard, voice for calls, review, see [below](#wifi-and-bluetooth) | small to medium | the same for Bluetooth |
| Power and start of the radio | `mtk-connsys`, `mainline/0169` to `0174` | an agreement about the interface to the Bluetooth driver, see [below](#wifi-and-bluetooth) | medium | WiFi and Bluetooth both need it |
| Drivers and MT6789 support in `patches-yunluo/mainline` | 233 patches, nothing sent | review, own `Signed-off-by`, posting; the [README](patches-yunluo/README.md) names the gaps of each series | small to medium for each series | the tablet, and others with this SoC, run without a patched kernel |
| Devicetree of the bootloader, `local/0001` | our devicetree is built into the kernel image | a bootloader that loads ours, see [LK](#bootloader-lk) | medium | one kernel image for several devices instead of one for this tablet only |
| Memory and panel of the tablet, `local/0003` | taken over from the bootloader's devicetree. 6 GB and the two panels `0x44` ran only in QEMU | **a tester** with such a tablet; goes away together with `local/0001` | small | certainty that 6 GB and the other panels work |
| Panel power, `local/0014` and `0015` | private interface between the panel and the KTZ8866 | regulators for the bias supply of the KTZ8866 | small | cleaner code, no change in use |
| Deep sleep switches, `local/0010` | all steps on by default, one hour of standby and 20 restarts tested | some weeks of daily use, then drop the switches | small | proof that standby is stable, less code |
| Secure world, `local/0005`, `0019`, `0020`, `treiber/isee` | MICROTRUST's GPL driver as a module | a new driver for the `tee` subsystem; the protocol is not the one of OP-TEE | large | keys and PIN in the TEE with a driver that Linux maintains |
| GPU hangs in Mesa, `android/quellen/mesa` | a patch of lexia lim reports them, WebView blocks WebGL without it; not in Mesa itself | review and a merge request, by its author | small | WebGL in the browser, on every tablet with a Mali before v10 |
| GPU page fault in `panfrost` | once in four tries, after an app was killed while it drew a heavy WebGL picture: `Unhandled Page fault`, `JOB_BUS_FAULT`, a timeout. Everything else went on | find the cause, it is unknown; first repeat it with the kernel log | medium | an app no longer loses its picture in this rare case |
| USB host in `musb` | when a sound card is unplugged while it plays, `musb_h_tx_flush_fifo` waits up to a second for each transfer, with interrupts off. A tester's log shows stalls of up to five seconds, with timeouts of GPU and accelerometer | stop waiting once the device is gone | small | no stall, probably on other devices with this controller, too |
| Command queue (GCE) | missing | MT6789 data for `mtk-cmdq-mailbox` | small | nothing alone, only the scaler needs it |
| Scaler (MDP) | missing. The CPU turns the tiled pictures of the video decoder into lines, 4 % of a big core or 7 to 10 % of a small one at 1080p60 | `mtk-mdp3` needs the GCE and gets its settings for each picture from a firmware in the SCP that exists for Chromebooks only; for this tablet the driver has to compute them itself | large | a little less CPU load when playing video |
| JPEG encoder | missing, `libjpeg-turbo` encodes photos | the registers are those of `mtk_jpeg` (`mediatek,mtk-jpgenc`), so a devicetree node may be enough; then libcamera's Android HAL needs an encoder for V4L2 | medium | less CPU time, only while a photo is stored |
| Analog headphones at USB-C, `mainline/0190` to `0198` | built in, tested without an adapter | **a tester** with an analog adapter, see [below](#analog-headphones-at-usb-c) | small | certainty that such headphones work |
| Proximity sensor at the antennas, `mainline/0199` and `0200` | measures, nothing uses it | a test with a hand, then less transmit power near a body, see [below](#proximity-sensor-at-the-antennas) | medium | less transmit power near a body |
| Step counter | missing | a program that counts from the acceleration, or a file of Bosch with a license if the sensor can count at all, see [below](#step-counter) | small to medium | counts steps |
| Fast charging with 9 V | Quick Charge 2.0 with up to 2.05 A: `local/0012`, `0013`; tested on the tablet with 1.5 A and one charger | **a tester** with a charger with Quick Charge 2.0 or 3.0 and 18 W or more: current, voltage and temperature from below 50 %; then `bq25890` | medium | certainty that 18 W charging works as in the original system |

`local/0002`, `0004`, `0006` to `0009`, `0011` and `0018` are test aids or belong to this one tablet and stay out. `local/0016` and `0017` describe the radio for MediaTek's driver and go away with it; the nodes of `local/0021` then move into the devicetree of the board.

### WiFi and Bluetooth

The radio is a block in the SoC, `soc2_2` in MediaTek's names, with an MT6631 as the analog part: 802.11ac with one antenna, and Bluetooth. It belongs to the first CONNAC generation.

Both work with mainline drivers, `mt76/mt7615` and `btmtkuart`, and with the firmware as it is. The patches are `mainline/0169` to `0185`; nothing of it has been sent. These drivers are the default, [BUILDING.md](BUILDING.md#open-drivers-for-wifi-and-bluetooth) says how to change to MediaTek's.

| Part | What is known |
|---|---|
| Power and start | `mtk-connsys` switches on the supplies, copies the firmware of the radio's processor to reserved memory and releases its reset. The firmware needs a few WMT commands before a radio starts, and these go through the serial port of Bluetooth. WiFi therefore waits for `btmtkuart` |
| WiFi | a variant of `mt7615`, a relative of the MT7663 with one stream. The CPU copies two regions of the firmware to memory, there is no ROM patch, data goes through ring 0 and commands through ring 15. The firmware owns the registers of MAC and PHY |
| Bluetooth | `btmtkuart` over the BTIF, a serial port with extra registers |
| Sleep | the radio's processor sleeps only after a WMT command from Linux, else it keeps the 26 MHz oscillator running, even with both radios off. The driver sends it after 100 ms without traffic and before suspend, and wakes the processor with a line of the BTIF |
| Tested on the tablet | scan, connection on 2.4 and 5 GHz, 240 to 322 Mbit/s to the tablet and 182 to 220 from it, 114 and 164 at -66 dBm, reconnecting with the screen off, a suspend with the connection kept, three minutes of suspend with both radios on at 9.9 mA, start and stop of an access point on 2.4 and 5 GHz, an access point beside a connection on the same and on another channel, a Wi-Fi Direct group on 2.4 and 5 GHz, scan for Bluetooth devices, music to a Bluetooth headset; with a tester also a Bluetooth mouse and a DAC |
| Transmit power | the driver sends the tables and commands of the vendor driver. For Switzerland they were compared in QEMU and are identical. The channels and limits of all 232 countries were compared with the tables of the vendor driver |

What is missing:

| Gap | Kind of work |
|---|---|
| A second device: a client at the hotspot, a peer with Wi-Fi Direct, a Bluetooth keyboard | test on the tablet |
| [The cut off answer](#the-cut-off-answer-of-the-radios-processor) to the sleep command | find the cause |
| Power limits | they are a table in the driver. Upstream will probably ask for the regulatory database and limits in the devicetree |
| Radar detection | missing, these channels are closed for hotspot and Wi-Fi Direct |
| `mt7615e` could not be removed cleanly after a long sleep | cause unknown. The radio then starts only after a reboot. Not tested again since the radio's processor sleeps |
| Standby over hours | without a cable 9.4 mA over 19 h 47 min, the battery went from 100 to 96 %. With the cable, and USB switched off as a wakeup source, 9.9 mA over one hour: the 26 MHz oscillator is off 91 % of the time with both radios on. With WiFi alone it was 97 % over three minutes |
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

First step for the radio as a whole: test with a second device and report the kernel log. After that, `mainline/0170` is useful alone and small. **Do not transmit with other limits, another country table or other calibration data than those of the vendor driver.**

### Analog headphones at USB-C

A switch chip connects the data lines of the port to the headphone output, only as long as the port controller reports an analog adapter. Everything else, also a missing or failing switch, leaves the port on USB. **Nobody here has an adapter, so sound, microphone, buttons, volume and noise are untested.**

| | |
|---|---|
| Tested without an adapter | the switch goes to audio and back to USB, adb works again afterwards. With headphones reported by a test module, Android plays to the headphone output with the speaker amplifiers off, records from the headset, and goes back |
| Tested in QEMU only | the driver with simulated chips, USB host beside it, a missing driver of the switch (`qemu/kopfhoerer-test.py`) |
| The switch | I2C 6, address 0x42, registers like the FSA4480. Its ID register reads `0x49`, the maker is unknown. The vendor kernel knows `0xf1` as DIO4480 and treats every other ID as ET7480 (`0x88`). No data sheet is public, the steps come from `sound/soc/et7480` in the vendor kernel. **Please report the ID of your tablet** |
| Microphone and buttons | the accessory detection in the MT6366. The correction of its ADC by a fuse is left out, Linux has no driver for the fuses of this PMIC |
| Debug UART | in the vendor kernel GPIO 111 is high while headphones are connected, and the names of its two states say that it turns a UART off. So the side pins of the port (SBU) may carry a serial console while it is low. Not measured |
| Clock of the detection | on after every boot, also without the driver (register `0x220c`, bit 0 clear). The vendor driver leaves it on as well. Whether turning it off saves power, and whether the interrupt can then still be cleared, was not tried |

#### How to test

Needed: an adapter from USB-C to 3.5 mm *without* a sound chip of its own (often called passive), headphones without a microphone, a headset with buttons, the normal USB cable, and "Rooted debugging" switched on in the developer options.

1. **Do not wear the headphones yet**, nobody has tried the volume. Android keeps a volume of its own for headphones, so the one set for the speakers does not count.
2. Run `android/tablet/kopfhoerer.sh start 300`, then unplug the cable. adb does not work while the adapter is plugged in.
3. Plug in the adapter with the headphones and set the media volume to the lowest step. Play music, listen from a distance first, then put them on. Unplug after a few seconds. Do it again with the plug of the adapter turned around, and with the headset.
4. Plug in the USB cable after the 300 seconds, then run `android/tablet/kopfhoerer.sh holen`. Without this step the tablet restarts 4 minutes later, that is the way back to USB if something hangs.
5. Plug in a USB stick or a mouse, and charge the tablet: both have to work as before.

| Check | Expected |
|---|---|
| Sound | on both sides, left is left; the speakers are silent |
| Unplugging | sound comes from the speakers again |
| Plug turned around | the same |
| Headset | a recording uses its microphone; the buttons pause and change the volume |
| Headphones pulled out of the adapter and put back | noticed after a few seconds |
| Noise | no loud click when plugging in |

Please report the result of every line, the name of the adapter and the file `logs/kopfhoerer-DATE.txt`. It holds registers of the switch, the kind of the sound output, pressed buttons of the headset and kernel lines of these drivers, no names, addresses or serial numbers. Look through it before you send it.

If USB does not come back: unplug everything and hold the power key until the tablet restarts.

### Proximity sensor at the antennas

| | |
|---|---|
| Chip | Semtech SX9325, I2C 1, address 0x28, ID register `0xfa` reads `0x22`. The registers are those of the SX9324, so its mainline driver runs it, `mainline/0199` and `0200` |
| Purpose | sensors of this kind (SAR) tell the radio to send with less power near a body. That Xiaomi's system does this here was not observed; its firmware for the SCP reads the chip |
| Works | the three electrodes measure, each with values of its own in the registers. The settings of the electrodes are those of the vendor firmware |
| How to read it | `in_proximity0_raw` to `2_raw` hold the difference to a running average, not a distance. A single read gives 0, because the driver lets the chip sleep between two reads and the average starts anew. Write 1 to `events/in_proximity0_thresh_either_en` and the same for `1` and `2`, as root in the folder of the device under `/sys/bus/iio/devices/`: the chip then stays awake and the values move, between -5 and 27 on a tablet that nobody touched. Channel 3 has no electrode |
| Hidden from Android | on purpose: Android expects a proximity sensor at the screen, and apps would turn the screen off with this one. `iio.sx9324.disable = true` in `android/geraet/sensors.conf` |
| WiFi | nothing lowers the transmit power. `mt76` has an interface for it (`set_sar_specs`), but the MT6789 variant turns it off (`sar_capa = NULL`), because this radio gets its limits from tables that go to the firmware. **The tablet therefore sends with the same power near a body as away from it** |
| Unknown | which electrode belongs to which antenna, the thresholds of the vendor, how much less power the vendor uses, whether the interrupt of the chip is connected |
| First step | keep the chip awake as described, and write down the three values while a hand comes near each edge |
| After that | reduced limits for the MT6789 in `mt7615`, and a small service that chooses them. Only ever lower the power, never raise it |

### Step counter

Nothing counts steps here yet. There are two ways: a program that computes them from the acceleration, or the sensor itself. Related Bosch sensors count steps by themselves, also while the CPU sleeps, but only after a configuration file of Bosch was loaded. **No such file with a license is known for this chip**, and whether it can count steps at all is unknown.

| | |
|---|---|
| Chip | Bosch, SPI 2, ID register `0x00` reads `0x10`, 16 bit samples, registers like the BMA422. The exact model is unknown and no data sheet is public. The driver is `bma4xx`, `mainline/0162` |
| Bosch's own code | on 25 December 2026 [Bosch's GitHub](https://github.com/boschsensortec) has, of the BMA4 series, only the BMA400 and the [BMA456](https://github.com/boschsensortec/BMA456_SensorAPI). The files of the BMA456 are under BSD-3-Clause and two of its variants count steps, but its ID is `0x16`. Whether such a file runs on this chip is unknown and was not tried |
| linux-firmware | has nothing for the BMA4 series. It does have the file for another Bosch sensor, the BMI260, under BSD-3-Clause, taken from ChromiumOS. So the way is open once a license is clear |
| Xiaomi's system | a program on the SCP counts the steps (`step_recognition_algo`), from the acceleration and the motion detection of the sensor. Its driver (`bma4xy`) loads a file of Bosch, too, the same one for the IDs `0x10` and `0x12`. **That file does not count steps:** it is 1254 bytes long and offers only "any motion" and "no motion", like the variant `BMA456_AN` of Bosch's public code. This was found by disassembling the driver and by comparing the settings in the file with Bosch's code; the program inside the file was not disassembled. It has no license, do not add it here |
| Without the file | a program on the CPU can count from the acceleration. With the display off the tablet has to wake up for it again and again. An open program for the [SCP](#scp-sensor-hub) would avoid that |
| With the file | `bma4xx` has to load it and offer a channel for the steps. Android's sensor service here already turns such a channel into a step counter |
| First step | ask Bosch which model has the ID `0x10` and whether a configuration file with a step counter exists for it, under the license of the BMA456, best for linux-firmware |

### What the compiler reports

Read from the logs of full builds and from an extra build with `W=1` (Clang, hardened kernel).

| Part | Result |
|---|---|
| Our kernel patches | no compiler warning with `W=1` in the 119 C files the series touches. `kernel-doc` reports badly formatted comments in `net/netfilter/xt_quota2.c`, which comes from the Android common kernel |
| TEE driver `treiber/isee` | no warning with `W=1` |
| MediaTek's radio driver, built with `treiber/holen.sh` and `treiber/bauen.sh`, not the default | about 1200 with `W=1` and without the switches in its makefile that hide some. Nearly all are missing prototypes, unused variables and its own version of `offsetof` |
| Android | hundreds, in unchanged code of AOSP and LineageOS: links in comments, deprecated functions, names in interfaces |

Worth a change:

| Place | What is wrong | Effect | Work |
|---|---|---|---|
| `connsys/.../wlan_service/agent/agent.c:5808` and `5902` | `kstrtol` writes 8 bytes into a variable of 4 | with the largest number of values, 4 bytes behind the array on the stack are overwritten. Only the factory test commands for bandwidth and channel get there | small: `kstrtou32` |
| `connsys/.../common/wlan_lib.c:13411` and `13430` | the result of the conversion is ignored, and the index into the structure has no limit | none, nobody calls `wlanGetTRXInfo` | remove the function |
| `connsys/.../gl_wext_priv.c`, 28 places | functions are cast to another type. The hardened kernel stops at a call through the wrong type (CFI) | the code casts them back before the call, so none is expected | medium: one type for the whole table |
| `connsys/.../common_main/linux/stp_sdio.c:3582` | flushes the work queue of the whole system | none, the radio is not connected with SDIO | leave out the file |

The missing `break` in other places of the radio driver is intended: the cases add up, for example when a failed start is undone step by step.

## Closed parts

**The Linux kernel and all its drivers are open here, also those for WiFi and Bluetooth.** What is closed is firmware: programs that run in a chip of their own or before Linux starts, and a few programs for the key store and for protected video. This is a list of what could be replaced by open software, not of what does not work.

**1. Used by this system.** These files come from the original system, Linux or Android loads them:

| Part | Runs on | Signed | Effort | What it would bring |
|---|---|---|---|---|
| [WiFi firmware](#firmware-of-the-radio) | radio | no check in the driver, 14 of 690 KB encrypted with AES | very large | security fixes without MediaTek, faults can be corrected at their source, no file to take from the tablet. No change in daily use |
| [Bluetooth firmware](#firmware-of-the-radio) | radio | no check in the driver | very large | the same as for WiFi |
| [Firmware of the radio's processor](#firmware-of-the-radio) | radio | no check in the driver | very large | the same as for WiFi |
| [Touch firmware NT36523](#touch-firmware-nt36523) | touch controller | no signature known, checksums | large | other gestures; no file to take from the tablet |
| [Secure world with KeyMint and Gatekeeper](#secure-world-with-keymint-and-gatekeeper) | CPU | the image yes, its programs unknown | very large | the code that guards PIN and keys can be checked and fixed |
| Widevine | CPU | – | – | closed, out of scope |

The key store in the TEE is optional and off by default, the install ZIP in the releases uses it. Its image belongs to group 2, its programs to this one.

**2. Part of every Redmi Pad.** These are loaded before Linux starts, whatever system is installed. This project does not change them, the install ZIP only writes the original files:

| Part | Runs on | Signed | Effort | What it would bring |
|---|---|---|---|---|
| [Preloader](#preloader) | CPU | yes | very large | updates and checks of the first code that runs. Not possible on this tablet, secure boot is on |
| [Bootloader LK](#bootloader-lk) | CPU | yes | medium for a second stage | with a second stage: own devicetree, boot menu, start from the microSD card |
| [Trusted firmware, BL31](#trusted-firmware-bl31) | CPU | yes | very large | security fixes for the highest privilege level. Not possible on this tablet, only on other boards with this SoC |
| [GenieZone, hypervisor](#geniezone-hypervisor) | CPU | yes, probably encrypted | very large | perhaps virtual machines with KVM, nothing noticeable otherwise |
| [SSPM](#sspm) | SoC | yes | large | nothing noticeable is known, Linux works without talking to it |
| [MCUPM](#mcupm) | SoC | yes | large | nothing noticeable, CPU clock and idle states work without it |
| [`pi_img`, "picachu"](#pi_img) | settings for the MCUPM | yes | large | nothing noticeable |
| [SPM](#spm) | SoC | yes | large | perhaps less than the 10 mA the tablet draws in standby |
| [DPM](#dpm) | SoC | yes | very large | nothing noticeable |
| [SCP, sensor hub](#scp-sensor-hub) | SoC | yes | medium | sensors while the CPU sleeps, such as a [step counter](#step-counter) |

**3. Not used by this system.** Open software does the work instead:

| Part | Runs on | Signed | Effort | What it would bring |
|---|---|---|---|---|
| [Camera processor CCU and image processing](#camera-processor-ccu-and-image-processing) | SoC and CPU | no check in the driver | very large | less noise in videos in low light, less CPU load |

"No check in the driver" means that the vendor driver loads the file without checking a signature; whether the chip checks one itself is unknown. "Signed: yes" means that the image carries two certificates; for nearly all of them the boot log also reports a successful check. The preloader has a format of its own, see there. The tablet the log comes from is unlocked and still checks. What happens after a failed check is unknown, and trying it risks the tablet.

Not needed, because the tablet works without them: the video processor VCP (switched off in Xiaomi's devicetree), firmware for the Mali-G57 (`panfrost` loads none) and for the video codecs. No use of an audio DSP was found in the devicetree; the CPU handles the sound. The command queue GCE needs no firmware file in the vendor driver; a mainline driver exists for it.

### Firmware of the radio

| | |
|---|---|
| Does | WiFi: scanning, connection, rates, power saving. Bluetooth: the controller. The third image runs the processor all of them share |
| Files | `WIFI_RAM_CODE_soc2_2_1d_1.bin` and `soc2_2_ram_wifi_1d_1_hdr.bin`, `soc2_2_ram_bt_1d_1_hdr.bin`, `soc2_2_ram_mcu_1d_1_hdr.bin` in `/vendor/firmware` |
| Processor | the drivers call the WiFi core "N9", the name of an Andes core with the instruction set NDS32. [Notes about the WiFi firmware of other MediaTek SoCs](https://github.com/cyrozap/mediatek-wifi-re) also found NDS32 |
| Signed | unknown. The driver checks no signature. Three of the five regions of the WiFi file are marked as encrypted with AES, key 3; they are 14 of 690 KB. The two large regions, which go to the main memory, are not encrypted |
| Known | file formats, load addresses, commands and events: `gen4m`, `wmt` and `mt76` are open. The open drivers of this repository load all four files |
| Open | which commands the firmware supports beyond those `gen4m` sends; the format of the calibration data compared to `mt76` |
| First step | a list of commands and answers, recorded with one of the two open drivers |
| Estimate | An open firmware is very large work, and radio rules apply to it. The open **driver** already brings most of the benefit |

### Touch firmware NT36523

| | |
|---|---|
| Does | turns the measurements of the sensor into finger positions, and recognises gestures such as the double tap |
| File | `novatek_nt36523_L83_fw01.bin` for the panel `0x36`, `novatek_nt36523_L83_fw02.bin` for the panels `0x44`, 192 KB, in `/vendor/firmware`. It is loaded into the RAM of the controller after every reset of the panel |
| Processor | unknown |
| Signed | unknown. The driver writes checksums for two parts, code and data; no signature is known |
| Known | download, checksums, event buffer and the commands for sleep: `mainline/0133`; the double tap: `mainline/0135`. The vendor driver is GPL |
| Gestures | the GPL driver knows 14 numbers: 12 to 14 and 16 to 20 for the letters C, W, V, Z, M, O, e and S, 15 for the double tap, 21 to 24 for swipes up, down, left and right, 25 for a tap with the pen |
| Open | which of these gestures the firmware of this tablet reports; raw data of the sensor (32 × 48); all other commands |
| First step | log the gesture number in the driver of `mainline/0135` and try the gestures. This needs no change of the firmware |
| Estimate | gestures small, open firmware large. Each file only works with its panels and Xiaomi has to provide it |

### SSPM

| | |
|---|---|
| Does | "Secure System Power Manager": power management outside of the CPU, according to [coreboot](https://github.com/coreboot/blobs/blob/main/soc/mediatek/mt8186/README.md) for example CPU clock and thermal control. The vendor kernel sends it requests for GPU, memory bus, PMIC, thermal limits and suspend |
| Where | partition `sspm`, image `tinysys-sspm`; registers at `0x10400000`; 1.5 MiB of reserved memory |
| Processor | unknown |
| Signed | yes |
| Known | mailboxes, message numbers and an SCMI node (`arm,scmi`) with one vendor protocol, `0x80`, with eight features: `qos`, `pmic`, `met`, `gpupm`, `plt`, `smi`, `cm` and `apmcupm`. See `drivers/misc/mediatek/sspm` and `mt6789.dts` in the vendor kernel. Coreboot ships the same kind of firmware for the MT8186, also as a binary |
| Open | what it does without requests. Under this kernel it runs, but nobody talks to it |
| First step | the SCMI base protocol from mainline over a mailbox driver, only reading |
| Estimate | interface medium, open firmware large |

### MCUPM

| | |
|---|---|
| Does | clock, voltage and idle states of the CPU clusters |
| Where | partition `mcupm`, image `tinysys-mcupm-RV33_A`; `0x0c540000`; 1 MiB of reserved memory |
| Processor | "RV33" according to the name of the image, probably RISC-V like the "RV55" of the [SCP](#scp-sensor-hub) |
| Signed | yes |
| Known | eight channels, among them CPU clock, clock hopping, idle, suspend and the voltage calibration, and the mailbox that shows its state: `drivers/misc/mediatek/mcupm` in the vendor kernel. CPU clock and idle states work in mainline without a message to it |
| Open | how it decides, and what the messages would improve |
| First step | describe the mailbox and the state it shows in memory, read-only |
| Estimate | large |

### pi_img

| | |
|---|---|
| Does | passes settings for clocks and voltages to the [MCUPM](#mcupm), according to [coreboot](https://github.com/coreboot/blobs/blob/main/soc/mediatek/mt8196/README.md) for the MT8196. The boot log calls it "picachu" |
| Where | partition `pi_img`, 8 KB |
| Processor | the bootloader reads it; whether it contains code is unknown |
| Signed | yes |
| Known | the bootloader loads it before the kernel starts; Linux does not talk to it |
| Open | the format |
| First step | none that helps this tablet: the CPU clock in mainline works without it |
| Estimate | large |

### SPM

| | |
|---|---|
| Does | puts memory, PLLs and the 26 MHz oscillator to sleep when all CPUs sleep |
| Where | partition `spmfw`, 10 KB; registers at `0x10006000` |
| Processor | a small sequencer inside the power manager; its registers are called `MD32PCM` |
| Signed | yes |
| Known | the calls into BL31 for sleep and for the wakeup sources: `mainline/0168`. **The SPM is nearly the one of the MT8186:** all 443 register names of the vendor kernel (`lpm/modules/include/mt6789/spm_reg.h`) exist in [TF-A's open driver for the MT8186](https://github.com/ARM-software/arm-trusted-firmware/tree/master/plat/mediatek/mt8186/drivers/spm), 417 of them at the same address. Coreboot ships the program for the sequencer of the MT8186 as a binary |
| What keeps it awake | readable, `SRC_REQ_STA_0` to `_4` (from `0x114`) show which part requests power: modem, radio, display, SCP, audio, storage, GCE. `SPM_BK_VTCXO_DUR` (`0x638`) holds how long the oscillator was off. The vendor kernel decodes them in `lpm/modules/debug/mt6789/lpm_logger.c` |
| Open | the instruction set, the voltage of the core in sleep |
| First step | show these registers after a sleep in debugfs, as an addition to `mainline/0168` |
| Estimate | large. About 10 mA in standby are left |

### DPM

| | |
|---|---|
| Does | "DRAM Power Management", low power states of the memory: self-refresh, PLL and DLL off when not in use, according to [coreboot](https://github.com/coreboot/blobs/blob/main/soc/mediatek/mt8188/README.md), which loads such a firmware for the MT8188, MT8192, MT8195 and MT8196 |
| Where | partition `dpm`, images `dpmpm`, `dpmdm`, `dpmpt` |
| Processor | probably MediaTek's MD32: the SPM switches it with a register called `DRAMC_MD32_PWR_CON` |
| Signed | yes |
| Known | `dpmpm` is the program (16 KB), `dpmdm` the data (132 bytes). The bootloader loads both. It loads `dpmpt` (119 KB) only while it writes a crash dump. No parameters are passed, and Linux does not talk to it |
| Open | the instruction set and how it decides |
| First step | none that helps this tablet: it works without anything from Linux |
| Estimate | very large, a mistake corrupts memory |

### SCP, sensor hub

| | |
|---|---|
| Does | reads the sensors while the CPU sleeps, counts steps, listens for a wake word |
| Where | partition `scp`, images `tinysys-scp-RV55_A` and `_dram`; `0x10500000`; 4 MiB of reserved memory |
| Processor | "RV55" according to the name of the image. The open firmware for the MT8188 uses the same name for its RISC-V core (`rv32i`) |
| Signed | yes, as far as the bootloader loads it |
| Known | registers and mailboxes: `drivers/misc/mediatek/scp` in the vendor kernel. The devicetree lists its tasks: sensors, location, wake word, ultrasound and speaker processing. Mainline has `mtk_scp` for the MT8186, MT8188, MT8192 and MT8195, which loads a firmware from Linux. The ChromiumOS EC project has [open firmware](https://chromium.googlesource.com/chromiumos/platform/ec/+/refs/heads/firmware-geralt-15842.B-main/chip/mt_scp/) for the SCP of the MT8188 and others |
| Open | whether Linux may load its own program into the SCP of the MT6789 or whether the secure firmware blocks it |
| First step | in the rescue system, read the control registers of the SCP and compare them with the MT8188 variant of `mtk_scp` |
| Estimate | medium if Linux may load it, else not possible. It would bring a [step counter](#step-counter) without the file of Bosch, and a wake word. **The best candidate for an open firmware on this tablet** |

### Camera processor CCU and image processing

| | |
|---|---|
| Does | exposure, white balance and focus for the camera ISP |
| Files | `lib3a.ccu` in `/vendor/firmware`, 2.6 MB, and many libraries in `/vendor/lib64` (`libcamalgo.*`, `libmtkisp_metadata.so`, tuning per sensor) |
| Processor | the file is an ELF for ARCv2; the libraries are arm64 |
| Signed | the vendor driver copies the parts of the ELF file into the memory of the CCU by itself, without a check and without a call into the secure firmware |
| Known | the vendor kernel has GPL drivers for the ISP and the CCU, but user space fills in most of the registers. The receiver works in mainline, `mainline/0160`, and the scaler of the first ISP stage, `mainline/0231` |
| Open | the statistics of the first stage, and the second stage (DIP) with colours and noise reduction |
| First step | the statistics for exposure and white balance (AAO) of the first stage: its control registers and the format in memory |
| Today | libcamera's software ISP on the CPU takes about a quarter of all cores while recording 1080p30. In low light it merges 8 raw pictures to one photo and smooths videos over time |
| Benefit | small for photos and in good light, the ISP collects no additional light. Videos in low light would gain most, from the noise reduction of the second stage |
| Estimate | very large |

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
| Estimate | very large. With secure boot on, an own preloader cannot replace this one |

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
| Estimate | medium. It would bring an own devicetree, boot menu, a start from the microSD card, and `local/0001` can go |

### Trusted firmware, BL31

| | |
|---|---|
| Does | the highest privilege level: switches CPUs, idle states, deep sleep, protects registers |
| Where | partition `tee`, image `atf`, 192 KB |
| Processor | the arm64 CPU, EL3 |
| Signed | yes |
| Known | PSCI and the calls mainline uses: `mtk_sip_svc.h`, `mainline/0168`. [TF-A](https://www.trustedfirmware.org/projects/tf-a/) is open and has ports for the MT8186 and MT8188. A port for the MT6789 was not found; the closest is the MT8186, see [SPM](#spm) |
| Open | the other calls of the vendor kernel and the setup of the memory protection |
| First step | a list of all calls (`MTK_SIP_*`) in the vendor kernel with arguments and effect, compared with TF-A's MT8186 port |
| Estimate | the list small, a port very large. The signature keeps a port off this tablet, but it would serve boards with the same SoC |

### GenieZone, hypervisor

| | |
|---|---|
| Does | MediaTek's hypervisor; the image `mkp_service` protects the memory of the vendor kernel |
| Where | partition `gz`, images `gz`, `mkp_service`, `unmap2` |
| Processor | the arm64 CPU, probably EL2 |
| Signed | yes. The content looks like random data, so it is probably encrypted |
| Known | Linux starts in EL1, so KVM is not available. The vendor kernel has the open side in `drivers/misc/mediatek/geniezone`: calls in the style of Google's Trusty, numbers in `smcall_mtee.h`. The boot log shows `mkp_service` and `unmap2` as loaded, "nebula" and the partition `rkp` as switched off |
| Open | what stays active under this kernel |
| First step | ask it for its version in the rescue system (`SMC_FC_GZ_API_VERSION`, `SMC_FC_GZ_GET_VERSION_STR`) |
| Estimate | very large |

### Secure world with KeyMint and Gatekeeper

| | |
|---|---|
| Does | keeps keys and counts wrong PINs, with the RPMB of the internal storage |
| Where | partition `tee`, image `tee`, 3.2 MB, by MICROTRUST; in `/vendor`: `teei_daemon`, the KeyMint service, `gatekeeper.beanpod.so`, 15 programs in `thh/ta` |
| Processor | the arm64 CPU, in the secure state |
| Signed | the image yes; the programs unknown. Eleven of the 15 are plain ELF files for arm64; the other four have no ELF header and are probably encrypted |
| Known | the driver is GPL (`treiber/isee`), with shared memory, interrupt and calls. Android starts with KeyMint and Gatekeeper from there. A PIN works once the driver may write two blocks of the RPMB, which is off by default. `treiber/isee-rpmb` shows every access to the RPMB |
| Open | the protocol between `teei_daemon`, KeyMint and their programs |
| First step | an open replacement for `teei_daemon`: record what it reads and writes at the driver. **Keep the RPMB closed**: what is written there cannot be undone |
| Estimate | `teei_daemon` large, everything very large. OP-TEE cannot replace the signed image |

A simpler way to protect the data today is a long password. See `YUNLUO_TEE` in [BUILDING.md](BUILDING.md#files-from-your-own-tablet).

## Where to start

| You know | Take |
|---|---|
| Linux drivers | `mtk-connsys` and its interface to `btmtkuart` |
| WiFi drivers | review of the MT6789 variant of `mt7615`, removal after a long sleep |
| Serial ports or MediaTek's WMT | [the cut off answer](#the-cut-off-answer-of-the-radios-processor) |
| The same tablet | hotspot, Wi-Fi Direct, Bluetooth keyboard, USB sticks and mice; [headphones at USB-C](#analog-headphones-at-usb-c) with an adapter |
| Bosch sensors | [the model and its configuration file](#step-counter) |
| Kernel process | one of the series marked "ready for a human review" in the [patch list](patches-yunluo/README.md) |
| Bootloaders | U-Boot as a second stage |
| Microcontrollers | SCP |
| Little time | the list of the BL31 calls |

[HARDWARE.md](HARDWARE.md) lists every part of the tablet. The vendor kernel is at <https://github.com/xiaomi-mt6789-devs/kernel_xiaomi-yunluo>. Open an issue before you start something large, so that nobody does the same work twice.
