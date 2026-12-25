# Mainline Linux for the Xiaomi Redmi Pad (yunluo)

Linux 7.4 and LineageOS 24 (Android 17) on the Xiaomi Redmi Pad, codename `yunluo`, with the MediaTek Helio G99 (MT8781 / MT6789) and a Mali-G57 MC2. The kernel is the official one plus the patches in this repository, not Xiaomi's 5.10 vendor kernel.

This repository is for two groups:

- **Kernel developers:** `patches-yunluo/` holds MT6789 support, drivers, fixes and the devicetree as patches on top of v7.4. Start with [For kernel developers](#for-kernel-developers). Nothing has been sent to a mailing list yet. Take what you need.
- **Owners of the tablet:** [BUILDING.md](BUILDING.md) describes how to build the kernel and Android, what to save first, and the way back. There are no finished images.

**Help is welcome**, most of all with the open drivers for WiFi and Bluetooth, which work here and still have to get into Linux. [HELP-WANTED.md](HELP-WANTED.md) lists what still has to get into Linux and every closed part of the tablet, with what is known about it.

## Warning

**Flashing is at your own risk.** You can lose your data and, with a wrong write to the internal storage, the tablet. This is an experiment on one single device, not a finished ROM.

- The bootloader has to be unlocked. That deletes all data.
- The display works only with the panel of vendor number `0x36`. The tablet was built with other panels, too, and those stay as the bootloader set them. The devicetree describes the model with 4 GB of memory.
- Make your own backup of the partitions named in [BUILDING.md](BUILDING.md#save-first) before the first write, and keep it on another computer. The calibration partitions exist only once, nobody can replace them.
- Write only to slot B. Slot A keeps the original system, it is the way back.
- Installing Android on the internal storage deletes the data of the system on slot A, both slots share `/data`. The bootloader changes to slot A by itself after seven failed starts; a system that starts there can make the data of slot B unreadable.
- **Writes to the RPMB cannot be undone and cannot be backed up.** This kernel refuses all of them by default. Only the switch `tee-schreiben` allows some, and the first one deletes the PIN entries of the system on slot A, too. See [BUILDING.md](BUILDING.md#key-store-in-the-tee).

## Status

All results come from one tablet: 4 GB of memory, panel `0x36`. [HARDWARE.md](HARDWARE.md) lists every part.

### Does not work yet

The hardware can do this, the software here cannot:

| What | Today |
|---|---|
| Fast charging | only with 5 V, not with 9 V |
| Camera ISP | both cameras work, but the CPU computes the picture; in very low light it is dark |
| Tap to wake | only the power key turns the display on |
| Step counter | the accelerometer works; its step counter needs a configuration file that is not loaded |
| Hotspot beside a WiFi connection | WiFi disconnects while the hotspot runs and comes back afterwards |
| "Erase all data" in the settings | there is no recovery; a script on the PC does it |
| Memory clock scaling (DVFSRC) | the clock stays as the bootloader set it |
| Crash log in memory (pstore) | empty after a crash; the log is only on the microSD card |

And two limits that can hit you with another tablet or in another country:

- **Other panels** than `0x36` are not driven by this kernel.
- **WiFi with the open driver** transmits only in 31 European countries.

More, with the details: [known problems](BUILDING.md#known-problems).

### Not tested yet

| What | What is known |
|---|---|
| Bluetooth: pairing and sound | finds devices with both drivers |
| Hotspot and Wi-Fi Direct with a second device | both start on 2.4 and 5 GHz with the open driver |
| Volume keys, cover switch | built in |
| Waking up by cover or charger | the power key wakes the tablet up |
| Charger with 5 V and 2 A | 1.5 A at a PC works |
| USB sticks, mice, sound cards | tested in QEMU only |
| Playback with Widevine L3 | the service starts |
| Vulkan (PanVK) | built in, off by default |
| Daily version with hardened kernel | built; only the development version ran on the tablet |

### Works, tested on the tablet

| Area | What |
|---|---|
| Display | 90 and 60 Hz, backlight, touch, power key, rotation and light sensor |
| Speed | GPU with panfrost, clock of CPU and GPU follows the load, throttling |
| Storage | internal storage (UFS), microSD, encrypted `/data` with metadata |
| WiFi | 5 GHz with WPA3, with the open driver or MediaTek's |
| Sound | speakers, both microphones |
| Video | decoder for H.264, HEVC and VP9, encoder for H.264 up to 1080p30, both in hardware |
| Cameras | both, autofocus on the rear |
| Battery | gauge, charging at a PC, about 10 mA in standby, Android's thermal service |
| USB | adb, MTP; standby with USB |
| Key store in the TEE | off by default. A PIN works, also after a restart; needs writes to the RPMB |

### Tests

**Which state was tested:** the whole series, as the development version with the open radio drivers and the key store in the TEE. The kernel of the test differs from the patches here only in a comment, a help text and one assignment without effect. The long test on 25 December 2026 took under three hours and had no crash:

| Test | Result |
|---|---|
| 20 restarts in a row | all came up, with picture, WiFi, Bluetooth and all temperature sensors, 24 s until Android is ready. One PIN entry was lost: the tablet lay on its display, and Android turns the display off then |
| Standby for one hour | 9.9 mA, 26 MHz oscillator off 91 % of the time, WiFi stayed connected |
| Video decoding and recording in turns, 20 minutes | no crash, no restart of a service |
| WiFi throughput, 10 minutes in each direction | 322 Mbit/s to the tablet, 220 from it, no pause |
| Camera recordings of both cameras | 30 pictures per second, none missing in the file, at most 49 °C |
| 100 keys in the TEE, right and wrong PIN | as expected, only the two allowed blocks of the RPMB are used |
| Three failed starts | the fourth stops in the bootloader, the logs are on the microSD card |

Some results under "Works" come from earlier versions; the [patch list](patches-yunluo/README.md) and the patches say which.

**Two sets of radio drivers:** the system contains the open drivers (`mt7615e`, `btmtkuart`) and MediaTek's. The boot image picks one of them, the open ones are the default. The open ones transmit only in 31 European countries. See [BUILDING.md](BUILDING.md#open-drivers-for-wifi-and-bluetooth).

## For kernel developers

199 patches on v7.4 (`87b69755cfd3`): 179 in `mainline/`, 16 in `local/` with workarounds that stay out, 4 in `android/`. The [patch list](patches-yunluo/README.md) names author, status, mailing lists and open questions of every group.

| Group | Patches in `mainline/` | State |
|---|---|---|
| Fixes and small changes, useful without the MT6789 | `0001`–`0040` | each group applies to v7.4 alone; most are ready for a human review. `0001` and `0003` were posted by others, do not send them |
| Base of the MT6789: clocks, pins, power domains, PMIC wrapper, buses, IOMMU, GPU, fuses, thermal, timer, random numbers | `0041`–`0086` | mostly by sysretq0; clocks, PMIC wrapper and SPI overlap with posted work |
| USB: PHY, host mode, sleep | `0087`–`0098` | host mode ran only with simulated chips |
| Display and touch | `0099`–`0122` | the pipeline is by sysretq0; C-PHY, panel and touch are new |
| Video decoder and encoder | `0123`–`0128` | stateless V4L2 drivers, need reports of `v4l2-compliance` and `fluster` |
| Charger, battery, sound, cameras, sensors, clock | `0129`–`0154` | one driver or property each |
| Deep sleep of the SoC | `0155`, `0156` | needs the idle states `0176`–`0178` |
| WiFi and Bluetooth | `0157`–`0173` | start of the radio `0157`–`0162`, Bluetooth `0163`, `0164`, WiFi `0165`–`0173`. Each works only with those before it |
| Devicetree | `0174`–`0179` | comes last, needs all bindings |

**To take only some of them:** every group applies to v7.4 and builds there without the rest. If it needs patches of another group, the patch list names them under `Apply first`. A fault is corrected in the patch that brought it in, so no patch of `mainline/` repairs an earlier one.

- **Authors:** 61 patches in `mainline/` and one in `local/` are by sysretq0 and carry their `Signed-off-by`. Our corrections to them are folded in and named behind it. 118 and 15 are by damnms, written with Claude Code. Three in `android/` are by Google.
- **`Signed-off-by` of damnms is missing** on all of these patches. The code is GPL-2.0, but nobody can send the patches as they are: whoever does has to understand them and answer for them.
- **Tested on the tablet:** every own patch with code says in its description what ran on the tablet, and whether it changed afterwards. "Only built" and "tested in QEMU" are named as such.
- **Checked on the PC:** each of the 199 states builds alone with `W=1`; `dt_binding_check` reports nothing.
- **Open questions:** in the status line of each group in the patch list, and for the radio in [HELP-WANTED.md](HELP-WANTED.md#wifi-and-bluetooth).

## Layout

| Path | Content |
|---|---|
| `patches-yunluo/` | kernel patches in three series: `mainline`, `local`, `android` |
| `bau/` | kernel configurations and build scripts; `bau/pruefung/` holds simulated hardware and KUnit tests |
| `treiber/` | patches for MediaTek's WiFi and Bluetooth driver, driver of the secure world (TEE). The open radio drivers are part of `patches-yunluo/` |
| `android/` | LineageOS device tree `yunluo_mainline`, patches for Android projects, first boot stage, scripts for the tablet |
| `mini-linux/` | small rescue and test system that runs from memory |
| `qemu/` | tests of drivers, boot stage and kernel configuration in QEMU |
| `werkzeuge/` | tools: serial console, transfer over USB, check of the patch series and of the SELinux rules |
| `grafik/`, `funk/`, `images/` | packing of test programs and boot images |

The project was written in German: names of scripts and options, their messages and most comments outside of the kernel patches are German. The patches, their descriptions and this documentation are English. [BUILDING.md](BUILDING.md#german-names) has a short glossary.

## What is not included

Firmware, images of Xiaomi, closed libraries (Widevine, TEE) and calibration data are not in this repository and must not be added. They come from your own tablet, see [BUILDING.md](BUILDING.md#files-from-your-own-tablet). [HELP-WANTED.md](HELP-WANTED.md#closed-parts) says what each closed part does.

## Who wrote this

- **sysretq0** did the MT6789 groundwork for the Advan X1, a tablet with the same SoC: clocks, power domains, pin control, display and more. These patches come from <https://github.com/sysretq0/advan-x1-mainline> and keep author and `Signed-off-by`. MediaTek's WiFi and Bluetooth driver is taken from there, too, and the Android device tree started from sysretq0's `android_device_advan_x1`.
- **MediaTek, Xiaomi, MICROTRUST and Linaro** wrote the GPL drivers that parts are based on. The patches and files name their sources.
- **LineageOS** and **raspberry-vanilla** maintain the mainline device tree, ffmpeg, libcamera and Codec2 projects the Android part uses. The H.264, HEVC and VP9 support in ffmpeg follows the V4L2 request work of **Kwiboo**.
- **Google:** three patches of the Android common kernel.
- **damnms** did the rest, on the own tablet, **mostly with Claude Code** (Anthropic): it wrote most of the code, the patch descriptions and this documentation. The patches say so. No kernel developer has reviewed this code. Treat it accordingly.

Not affiliated with Xiaomi, MediaTek, Google or LineageOS.

## License

Every file names its license or is listed in `REUSE.toml`: GPL-2.0-only for kernel patches, drivers, scripts and tools, Apache-2.0 for the Android device tree, and the license of the changed project for the patches in `android/quellen/`. See [LICENSING.md](LICENSING.md).

## Contact

Please open an issue in this repository. Name the memory size and the build, and attach the kernel log. With an unsupported panel it says `panel vendor 0x… is not supported`. Remove serial number, MAC addresses and network names first: `werkzeuge/schwaerzen.py LOG CLEANED` replaces addresses and network names, check the result yourself.
