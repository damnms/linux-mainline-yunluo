# Mainline Linux for the Xiaomi Redmi Pad (yunluo)

Linux 7.4 and LineageOS 24 (Android 17) on the Xiaomi Redmi Pad, codename `yunluo`, with the MediaTek Helio G99 (MT8781 / MT6789) and a Mali-G57 MC2. The kernel is the official one plus the patches in this repository, not Xiaomi's 5.10 vendor kernel.

This repository is for three groups:

- **Kernel developers:** `patches-yunluo/` holds MT6789 support, drivers, fixes and the devicetree as patches on top of v7.4. Start with [For kernel developers](#for-kernel-developers). Nothing has been sent to a mailing list yet. Take what you need.
- **Owners of the tablet:** [BUILDING.md](BUILDING.md) describes how to build the kernel and Android, what to save first, and the way back. If you build it yourself, some files [have to come from your own tablet](#what-you-have-to-add-yourself).
- **Testers:** the [releases](https://github.com/damnms/android_releases_yunluo/releases) have a test ZIP to install by sideload, whatever system is on the tablet. It keeps the data of an older LineageOS 24 of ours; coming from another system they have to be deleted first. It checks the tablet before it writes. Read the notes there first.

**Help is welcome**, most of all with the open drivers for WiFi and Bluetooth, which work here and still have to get into Linux. [HELP-WANTED.md](HELP-WANTED.md) lists what still has to get into Linux and every closed part of the tablet, with what is known about it.

## Warning

**Flashing is at your own risk.** You can lose your data and, with a wrong write to the internal storage, the tablet. This was tested on one single device and is not a finished ROM.

- The bootloader has to be unlocked. That deletes all data.
- The tablet comes with 4 or 6 GB of memory and with one of three panels. The kernel supports all of them, but only 4 GB and the panel of the vendor `0x36` were tested on a tablet. If yours is another one, the screen may stay black: the way back works without a picture.
- Make your own backup of the partitions named in [BUILDING.md](BUILDING.md#save-first) before the first write, and keep it on another computer. The calibration partitions exist only once, nobody can replace them.
- The scripts write only to slot B, slot A keeps the original system. The install ZIP writes to the slot that does not run. The other one is the way back until the first [update](BUILDING.md#updates) with the Updater app overwrites it.
- Both slots share `/data`. Only the [install ZIP](BUILDING.md#install-zip-for-the-recovery) keeps it, and only that of an older LineageOS 24 of ours; the scripts delete it. Without the key store in the TEE a system that starts on slot A can make the data of slot B unreadable, and the bootloader changes to slot A by itself after seven failed starts.
- **Writes to the RPMB cannot be undone and cannot be backed up.** This kernel refuses all of them by default. Only with the switch `tee-schreiben` the TEE may write. **The ZIP in the releases has it on**, without it the data of LineageOS could not be used. On an empty `/data` they also delete the PIN entries of the system in the other slot. See [BUILDING.md](BUILDING.md#key-store-in-the-tee).

## Compared with the normal build

There are two LineageOS 24 builds for this tablet, both on the [releases page](https://github.com/damnms/android_releases_yunluo/releases). The normal one uses Xiaomi's kernel and drivers, this one Linux 7.4.

| | Normal build | This build |
|---|---|---|
| Meant for | daily use | testing |
| Kernel | Xiaomi's 5.10 | Linux 7.4 |
| Drivers for GPU, WiFi, Bluetooth, cameras, video | mostly closed, made for Android 14 | open source, only firmware is closed |
| HEVC and VP9 in hardware | 8 bit | 8 and 10 bit |
| Recording in hardware | H.264 and HEVC | H.264 and HEVC, up to 1080p at 30 fps |
| Vulkan | 1.1 | 1.4, off by default, not certified |
| Cameras | Xiaomi's image processing | computed by the CPU, photos lose detail and videos stay dark in low light |
| Step counter | yes | only while an app asks and the tablet is awake, not tested by walking |

**Change if** you want a current kernel, open drivers or 10 bit video in hardware. **Stay if** the tablet has to be reliable or if you take pictures in low light. Battery life and speed of the two were not compared.

## What you have to add yourself

**A clone of this repository does not build a complete system on its own.** The patches apply to Linux 7.4 as they are and the kernel builds without anything else, but the running tablet needs files that are not here:

| Part | Why it is not here | Where it comes from | Without it |
|---|---|---|---|
| Touch firmware, `novatek_nt36523_L83_fw01.bin` and `_fw02.bin` | **closed source**, belongs to Novatek and Xiaomi | your own tablet, `/vendor/firmware` | no touch |
| Firmware of WiFi and Bluetooth, `WIFI_RAM_CODE_soc2_2_1d_1.bin` and `soc2_2_ram_*` | **closed source**, belongs to MediaTek | your own tablet, `/vendor/firmware` | no WiFi, no Bluetooth, and the build scripts stop |
| Widevine | **closed source**, belongs to Google | your own tablet, `vendor` partition; optional | no protected video |
| Programs of the TEE | **closed source**, belong to MICROTRUST and Xiaomi | your own tablet, `vendor` partition; optional | no key store in the TEE |
| WiFi calibration, file `WIFI` | **unique to each tablet**, measured in the factory | your own tablet, partition `nvdata`; Android reads it there by itself | no WiFi |
| Bluetooth address, file `BT_Addr` | **unique to each tablet** | your own tablet, partition `nvdata`; Android reads it there by itself | no Bluetooth |
| Linux 7.4, LineageOS 24, BusyBox | open source, but large and maintained elsewhere | public downloads | |
| PanVK library (Vulkan) | open source, built separately | Mesa; optional | no Vulkan; it is off until the switch in the display settings turns it on |

- **Closed source:** there is no license that allows to pass these files on. They are the same on every tablet of this model.
- **Unique to each tablet:** the files of another tablet do not fit. The calibration would give wrong radio power, the address would exist twice.

Do not add any of them to this repository. The install ZIP in the releases does contain the closed files, unchanged, because the system does not work without them; since TEST6 also the bootloader and the firmware of the SoC. The license of this repository does not cover them, and no license of their owners is known. It contains nothing that is unique to a tablet: calibration and address are read from the tablet it runs on.

[BUILDING.md](BUILDING.md#files-from-your-own-tablet) names every file, its place and its checksum. Display, GPU, storage, USB, sound, cameras, sensors and the video codecs need no firmware. [HELP-WANTED.md](HELP-WANTED.md#closed-parts) says what each closed part does.

## Status

All results come from one tablet: 4 GB of memory, panel `0x36`. [HARDWARE.md](HARDWARE.md) lists every part.

### Does not work yet

The hardware can do this, the software here cannot:

| What | Today |
|---|---|
| Camera ISP | its first stage works and can scale pictures; the CPU computes the colours of all pictures and reduces their noise. Videos in very low light stay dark, see [HELP-WANTED.md](HELP-WANTED.md#camera-processor-ccu-and-image-processing) |
| Less transmit power near a body | the sensor at the antennas measures and Android shows its values, but nothing lowers the power with it, see [HELP-WANTED.md](HELP-WANTED.md#proximity-sensor-at-the-antennas) |

More, with the details: [known problems](BUILDING.md#known-problems).

### Not tested yet

| What | What is known |
|---|---|
| Bluetooth keyboard | switched on since TEST9, a mouse works |
| WiFi connection with a random address | each network sees another address, scanning works with it |
| Hotspot and Wi-Fi Direct with a second device | both start on 2.4 and 5 GHz with the open driver, the hotspot also beside a WiFi connection |
| Cover switch | built in |
| Waking up by cover or charger | the power key and the USB cable of a computer wake the tablet up |
| USB sticks, mice | tested in QEMU only |
| USB network adapters | built in: Realtek, ASIX, Aquantia and adapters that follow the CDC standard |
| Analog headphones and headsets at USB-C | built in; needs somebody with an adapter, see [the instructions](HELP-WANTED.md#analog-headphones-at-usb-c) |
| Playback with Widevine L3 | the service starts |
| Charging with the full 2.05 A at 9 V | tested with a simulated charger; on the tablet 1.5 A with one charger |

### Works, tested on the tablet

| Area | What |
|---|---|
| Display | 90 and 60 Hz, brightness as with Xiaomi's kernel, dimming when the case is warm, touch, power key, tap to wake (off by default), rotation and light sensor |
| Speed | GPU with panfrost, 390 to 1003 MHz; the clocks of CPU, GPU and memory follow the load, throttling |
| Power saving | about 46 mA with the screen off and the system awake. The core voltage follows the load, and the clocks of the internal storage stop when it has nothing to do |
| Vulkan | PanVK, off by default, the switch is in Settings → Display. 1650 of the 1654 tests that apply passed; it is not certified |
| 3D in the browser | WebGL 1 and 2 in the built-in browser and in apps that use WebView; after a GPU hang only the page loses its picture |
| Storage | internal storage (UFS), microSD, `/data` and its metadata encrypted by the UFS controller: 1 GB is read at 940 MB/s and written at 280 MB/s |
| WiFi | 5 GHz with WPA3, with the open driver or MediaTek's; with the open one the connection stays while the hotspot runs |
| Sound | speakers, both microphones |
| Bluetooth | a headset connects by itself and gets music with LDAC at 990 kbit/s, no packet lost. A mouse and a DAC work for a tester. Calls use the microphone and the sound of the headset, see [HARDWARE.md](HARDWARE.md) |
| Video | decoder for H.264, HEVC and VP9, encoder for H.264 and HEVC up to 1080p30 and for HEIC pictures, all in hardware |
| Installation | one ZIP for the recovery, whatever system was there before; the data of an older LineageOS 24 of ours stays |
| Updates | with the Updater app to the other slot, back by itself if the new system does not start |
| Cameras | both, autofocus on the rear, videos with 1080p30, 20 Mbit/s and stereo sound; in low light 8 pictures are merged to one photo |
| Battery | gauge, charging at a PC and from chargers with 5 and 9 V (one charger tried), about 10 mA in standby, 3 more with tap to wake, Android's thermal service; CPU and GPU slow down when the battery is weak |
| USB | adb, MTP; standby with USB. Sound cards play for a tester, see the [known problems](BUILDING.md#known-problems) with them |
| Recovery | the one of LineageOS 24 with this kernel, in the boot image: sideload of the install ZIP and of updates |
| Settings | "Erase all data": the first stage of the boot image does it |
| Key store in the TEE | off by default, on in the install ZIP. A PIN works, also after a restart; needs writes to the RPMB |
| Protection | hardened kernel. Root only after "Rooted debugging" is switched on in the developer options, or with Magisk |

### Tests

**Which state was tested:** the current release is TEST16 with the kernel `yunluo-7.4-v45`, the one of the patches here. Tests of older builds were repeated only where something had changed. Tested on 2 January 2027 with TEST16. GPU, display, hotspot and sleep ran on a build of the same night before the release, the changes between them are the accessory mode and the codecs:

| Test | Result |
|---|---|
| Every codec, decoding a file or encoding 45 pictures; those without a test file only started and stopped | all right, also ALAC, AC-3, MP2, ADPCM, MPEG-2 and the HEVC encoder |
| HEVC encoder, 1080p with 12 Mbit/s, test pattern | about 50 dB |
| HEIC picture with 2448 × 1836 through the HEVC encoder | 0.25 s; 45 dB with quality 50, 56 dB with quality 90 |
| Camera app, both cameras, photos and a video of 36 s | 30.00 pictures per second, none lost |
| OpenGL ES, 2894 ordinary cases against the driver of TEST15 | the same results, the speed within about 4 % |
| Geometry and tessellation shaders, extension pack | of 1653 cases 1609 passed, 40 are not supported, 4 failed: `layer_provoking_vertex` |
| Display off and on, 20 times | no error |
| Brighter dark areas, simulated light | off at 7999 lx, on at 11000 lx |
| Accessory mode, a PC as the accessory | Android shows its question for the accessory |
| WiFi and Bluetooth off and on, MTP, rotation, charging, installing an app | all right |
| Hotspot on 2.4 and 5 GHz beside a WiFi connection | the WiFi stayed connected |
| Sleep | 58.9 of 60 s asleep |
| Install ZIP, written over a build of the same night, with its data | written in 4 min, Android starts, data and PIN stayed |
| Update package, written over the running TEST16 | written in 112 s, Android starts from the other slot, data and PIN stayed |

With TEST15:

| Test | Result |
|---|---|
| Install ZIP from the normal build 20261220-3, with its data | written in 3 min, Android starts, data and PIN stayed |
| Old camera API, both cameras: preview, autofocus, photo | all right, the rear camera always has the number 0 |
| QR code scanner in the WiFi settings | live picture of the rear camera; a real code was read before the release build, with the same library |
| Camera app, photo | saved |
| Camera in Google Translate with the Google app, also before the release build | opens with a live picture; translating a text was not tried |
| PIN and pattern, right and wrong | right ones open the lock screen, wrong ones are refused |
| Update package, written over the running TEST15 | written in 108 s, Android starts from the other slot, data and PIN stayed |

With TEST14:

| Test | Result |
|---|---|
| Call through a Bluetooth headset (Sony WH-1000XM3), 25 s, microphone and sound | both directions without a gap, afterwards music plays again |
| The same with CVSD, 30 s, with the same driver before the release build | no gap |
| Switching Bluetooth off during a call, also before the release build | speaker and microphone of the tablet take over without a gap |
| PIN and pattern, right and wrong, the PIN also after two restarts | right ones open the lock screen, wrong ones are refused; the TEE wrote 124 times, no write refused |
| Update package from TEST13 | written in 98 s, Android starts, data and PIN stayed |
| WiFi, Bluetooth, sound, USB roles, installing an app | all good, 213 Mbit/s to the tablet at -71 dBm |

With the kernel of TEST13:

| Test | Result |
|---|---|
| Seven downloads at once for 40 s, twice | 220 Mbit/s, no gap; before, the memory of the WiFi core ran full and the throughput fell to 15 Mbit/s |
| Hotspot on 5 GHz beside a WiFi connection, WiFi after sleep | good |
| USB host, transfers cancelled from two CPUs at once, 122000 rounds | no error; the kernel of TEST12 restarts within seconds |
| Update package from TEST12 | written in 100 s, Android starts, data stayed |

With TEST12:

| Test | Result |
|---|---|
| Update package from TEST11 | written in 97 s, Android starts, data stayed |
| Missing packets of a simulated USB sound card, high speed, 8000 per second, under load on all CPUs | none of 47360 with the queue, 151 of 47209 with the FIFO |
| The same with the CPUs asleep, the queue filled every 28 ms, 15 s | none of 119360 |
| Host mode without a device, three times: start, fill and stop the queue, then back to the device role | no error, the computer sees the tablet again; nothing is sent without a device |
| WiFi, Bluetooth, sound, a file of 20 MB over USB, installing an app | all good |
| Deep sleep three times for 6 s | wakes up on time by itself, a computer sees it again after 2 s |

With TEST10:

| Test | Result |
|---|---|
| Update package from TEST9 | written in 97 s, Android starts, data stayed |
| Two recordings at the same time, one of them like a hotword detector | both get sound, in either order; with TEST9 the second one got nothing |
| Unplugging a USB device with five transfers running, simulated on the real controller | done after 18 ms, 9 s with the kernel before |
| USB PHY | holds the three values of the stock system |
| WiFi off and on 8 times with a dark screen, a WPA2 and a WPA3 access point of the same name | connected every time, after 1 s or 19 s; both access points can be chosen |
| Deep sleep three times for 6 s | wakes up on time by itself, a computer sees it again after 2 to 3 s |
| Cameras, video, hotspot, sensors, display off and on 40 times | all right |

With TEST9:

| Test | Result |
|---|---|
| Update package from TEST8 | 2 minutes, Android starts, the paired headset stayed and connects by itself |
| Install ZIP over itself, by sideload in the recovery | 4 minutes, data stayed. A first try stopped at about 44 % with a lost USB connection, cause unknown; the tablet started the old system, and the second try went through |
| Music to a Bluetooth headset, 12 s | LDAC, no packet dropped, no gap |
| Call mode with that headset | sound comes from the speaker, the microphone of the tablet records |
| Bluetooth mouse, simulated through `/dev/uhid` | Android sees it and gets its movements |
| Cameras, video, WiFi, hotspot, sensors, display off and on 40 times, deep sleep, Magisk 31.1 | all right |

With TEST8:

| Test | Result |
|---|---|
| Installation on erased data, and as an update from TEST7 | both start, the update kept the Google apps package |
| MindTheGapps for Android 17, microG | install and start; nobody signed in with an account, see [BUILDING.md](BUILDING.md#google-apps-and-microg) |
| USB cable plugged in during the deep sleep | the tablet wakes up, charges and is seen by the computer |
| WiFi off and on 20 times with a dark screen | connected again every time, after 1 s, or after 19 s if the first scan found nothing |
| Start as after "Format data" | one more restart by itself, then deep sleep works |
| Magisk 31.1 | root, a module, Zygisk; after two failed starts the system starts without it |
| Both cameras: 6 photos, two videos with 1080p30 | all files right, no lost picture |
| WiFi and Bluetooth off and on, file transfer over USB, installing an app, hotspot, display off and on 40 times | all right |
| Kernel log | no crash, no CFI failure, no fault of the IOMMU |

With `yunluo-7.4-v31` to `v33` on 28 December 2026:

| Test | Result |
|---|---|
| Install ZIP over TEST6 and over itself, by sideload in the recovery of this system | 4 minutes, the recovery is ready 14 s after the restart, Android 21 s after the next one. Apps, files and PIN stayed |
| Update package, by sideload in the recovery | 4 minutes, Android 22 s after the restart, apps stayed |
| Standby without a cable, TEST7 lying unused for 19 h 47 min | the battery went from 100 to 96 %, 9.4 mA, asleep 99.6 % of the time, no crash (`yunluo-7.4-v33`) |
| Internal storage with its clocks stopping, four writers and many pauses for 2 minutes | 48 files read back right, 274 MB/s written, 969 MB/s read |
| New installation after "Format data": setup, WiFi, both cameras | 4 minutes, all right |
| microSD card | formatted by Android, 256 MB written and read back right |
| Hotspot at 5 and 2.4 GHz next to a connected WiFi | the connection stays. Once the router did not answer right after the connection came up, not in the second run |

With `yunluo-7.4-v29` on 27 December 2026, not repeated since:

| Test | Result |
|---|---|
| Video 1080p for 20 minutes, two CPU cores at full load | 34,885 pictures, 30.00 per second, no gap over 33 ms; CPU at most 82 °C, case 33 °C, battery 28 °C |
| Install ZIP over LineageOS 24 `20261220-3`, from slot B to A | data and PIN stayed |
| Install ZIP on erased data | the first start takes about 45 s, a new PIN works. With the data of another system still there, the ZIP stopped before it wrote |
| Normal LineageOS 24 `20261220-3` over the test system, by sideload in its recovery | the way back works, data and PIN stayed |
| "Erase all data" at a restart | the setup starts again, the old files are gone |
| HEVC video, Vulkan on and off | all right |

Not tested: the notification of the Updater app.

The long test ran on 25 December 2026 with an earlier build and `yunluo-7.4-v18`, with the open radio drivers, the key store in the TEE and tap to wake switched on. It took under three hours and had no crash. The tests of brightness and dimming ran with `yunluo-7.4-v19`:

| Test | Result |
|---|---|
| 20 restarts in a row | all came up, with picture, WiFi, Bluetooth and all temperature sensors, 24 s until Android is ready |
| Standby for one hour, with USB switched off as a wakeup source | 12.3 mA with tap to wake, 26 MHz oscillator off 91 % of the time, WiFi stayed connected. Tap to wake is off by default; `yunluo-7.4-v13`, which did not have it, needed 9.9 mA |
| Video decoding and recording in turns, 20 minutes | no crash, no restart of a service, at most 52 °C |
| WiFi throughput, 10 minutes in each direction | 114 Mbit/s to the tablet, 164 from it, no pause, at -66 dBm. `yunluo-7.4-v13` with the same drivers at -59 dBm: 322 and 220 |
| Camera recordings of both cameras | 30 pictures per second, none missing in the file, at most 52 °C |
| 100 keys in the TEE, right and wrong PIN | as expected; of the RPMB only a block that is allowed has changed, read again with `yunluo-7.4-v19` |
| Three failed starts | the fourth stops in the bootloader. The rescue system reads the storage, and the tablet goes back to Android with its data |
| Change from LineageOS 24 and back, `yunluo-7.4-v20` | data, PIN and a key in the TEE stayed in both directions |
| Update with the Updater app, `yunluo-7.4-v24` and `v25` | written in 80 s, Android up 33 s after the restart, in both directions between the slots; data and PIN stayed. An update stopped halfway left the running system alone |
| Update that cannot start | back on the previous system by itself after 2 minutes, with data and PIN |
| Update that hangs during the start | back after three times 10 minutes, with data and PIN |
| Four writers on the storage for 35 s, `yunluo-7.4-v20` | no wrong file, 203 MB/s written and 413 MB/s read afterwards, with the encryption on the CPU |
| Video at full brightness on battery, 15 minutes | 4.2 W for the whole tablet, case 32 °C, no dimming. The home screen takes 1.0 W at the lowest brightness and 3.3 W at the highest |

Some results under "Works" come from earlier versions; the [patch list](patches-yunluo/README.md) and the patches say which.

### Messages that stay in the kernel log

Photo, video, playback, browser and settings bring no warning. The start brings these, standby the last one, all of them harmless:

| Message | Cause |
|---|---|
| `Unprivileged eBPF is enabled` | Android switches it on |
| irc and pptp conntrack helper, PFKEY, tracing in debugfs | Android needs these old interfaces |
| `bcdVersion must be 0x0100` | adbd, with USB debugging only |
| `loading out-of-tree module taints kernel` | driver of the TEE |
| `IOMMU driver was not able to establish FW requested direct mapping` | the driver builds its page tables only when a device is attached; the kernel maps the picture of the bootloader right after that |
| `broken local ext features page 2` | firmware of the Bluetooth chip |
| `SYS_ID_AA64PFR1_EL1[11:8]: forced to 0` | the bootloader passes `arm64.nomte`, which switches off memory tagging |
| `usb_phy_generic: dummy supplies not allowed` | the PHY has no supply of its own |
| `tz_vfs_read ... wait_for_completion was interrupt` | with the TEE only, once for each standby: the service of the TEE waits for work, standby interrupts the waiting |

**Two sets of radio drivers:** the system contains the open drivers (`mt7615e`, `btmtkuart`) and MediaTek's. The boot image picks one of them, the open ones are the default. Both follow the country that Android sets. See [BUILDING.md](BUILDING.md#open-drivers-for-wifi-and-bluetooth).

## For kernel developers

276 patches on v7.4 (`87b69755cfd3`): 243 in `mainline/`, 25 in `local/` with workarounds that stay out, 8 in `android/`. The [patch list](patches-yunluo/README.md) names author, status, mailing lists and open questions of every group.

| Group | Patches in `mainline/` | State |
|---|---|---|
| Fixes and small changes, useful without the MT6789 | `0001`–`0051` | each group applies to v7.4 alone; most are ready for a human review. `0001` and `0003` were posted by others, do not send them |
| Base of the MT6789: clocks, pins, power domains, PMIC wrapper, buses, IOMMU, GPU, fuses, thermal, timer, random numbers | `0052`–`0097` | mostly by sysretq0; clocks, PMIC wrapper and SPI overlap with posted work |
| USB: PHY, host mode, sleep | `0098`–`0112` | host mode works with a USB sound card of a tester; the way back to the device role ran only with simulated chips |
| Display and touch | `0113`–`0136` | the pipeline is by sysretq0; C-PHY, panel and touch are new |
| Video decoder and encoder | `0137`–`0142`, `0241` | stateless V4L2 drivers, need reports of `v4l2-compliance` and `fluster` |
| Charger, battery, sound, cameras, sensors, clock | `0143`–`0167` | one driver or property each |
| Deep sleep of the SoC | `0168`, `0169` | needs the idle states `0190` |
| WiFi and Bluetooth | `0170`–`0187`, `0239`, `0240` | start of the radio `0170`–`0175`, Bluetooth `0176`, `0177`, its voice `0239`, `0240`, WiFi `0178`–`0187`. Each works only with those before it |
| Devicetree | `0188`–`0191` | needs all bindings before it |
| Headphones at USB-C | `0192`–`0200` | not tested with an adapter; `0192` to `0194`, the switch at the port, are useful for other devices, too |
| Proximity sensor | `0201`, `0202` | one ID for an existing driver, and its node |
| Core voltage and memory rate follow the load | `0203`–`0218` | DVFSRC, interconnect and the requests of display, codecs, cameras, microSD and CPU. `0203` and `0204` are fixes that help other SoCs, too |
| Weak battery | `0219`–`0223` | the PMIC reports a low voltage or a high current, CPU and GPU slow down |
| GPU up to 1003 MHz | `0224`–`0228` | the SRAM voltage follows the GPU, each rate asks for memory bandwidth |
| Encryption in the UFS controller | `0229` | a fix for every host driver that can lose its crypto engine |
| Image signal processor | `0230`–`0235` | the scaler of the first stage; no driver for the rest of the ISP |
| USB host fix | `0236` | a bug of `musb` in Linux 7.4: use after free and a crash when a sound card stops |
| USB sound without gaps | `0237`, `0238` | the queue of the controller sends the packets, not the CPU; a tester plays 192 kHz with it |
| Picture improvement of the display | `0242`, `0243` | colours and brighter dark areas, the values come from measurements on the stock system |

**To take only some of them:** every group applies to v7.4 and builds there without the rest. If it needs patches of another group, the patch list names them under `Apply first`. A fault is corrected in the patch that brought it in, so no patch of `mainline/` repairs an earlier one.

- **Authors:** 61 patches in `mainline/` and one in `local/` are by sysretq0 and carry their `Signed-off-by`. Our corrections to them are folded in and named behind it. 182, 24 and two in `android/` are by damnms, written with Claude Code. The other six in `android/` are from the Android common kernel.
- **`Signed-off-by`:** the patches by damnms carry it, with the name and address damnms signs with. Nothing has been sent; whoever sends a patch has to understand it and answer for it.
- **Tested on the tablet:** every own patch with code says in its description what ran on the tablet, and whether it changed afterwards. "Only built" and "tested in QEMU" are named as such.
- **Checked on the PC:** each state builds alone with `W=1`, the [patch list](patches-yunluo/README.md) says how; `dt_binding_check` reports nothing.
- **Open questions:** in the status line of each group in the patch list, and for the radio in [HELP-WANTED.md](HELP-WANTED.md#wifi-and-bluetooth).

## Layout

| Path | Content |
|---|---|
| `patches-yunluo/` | kernel patches in three series: `mainline`, `local`, `android` |
| `bau/` | kernel configurations and build scripts; `bau/pruefung/` holds simulated hardware and KUnit tests |
| `treiber/` | patches for MediaTek's WiFi and Bluetooth driver, driver of the secure world (TEE). The open radio drivers are part of `patches-yunluo/` |
| `android/` | LineageOS device tree `yunluo_mainline`, patches for Android projects, first boot stage, recovery, install ZIP and updates, scripts for the tablet |
| `mini-linux/` | small rescue and test system that runs from memory |
| `qemu/` | tests of drivers, boot stage and kernel configuration in QEMU |
| `werkzeuge/` | tools: serial console, transfer over USB, check of the patch series and of the SELinux rules |
| `grafik/`, `funk/`, `images/` | packing of test programs and boot images |

The project was written in German: names of scripts and options, their messages and most comments outside of the kernel patches are German. The patches, their descriptions and this documentation are English. [BUILDING.md](BUILDING.md#german-names) has a short glossary.

## Who wrote this

- **sysretq0** did the MT6789 groundwork for the Advan X1, a tablet with the same SoC: clocks, power domains, pin control, display and more. These patches come from <https://github.com/sysretq0/advan-x1-mainline> and keep author and `Signed-off-by`. MediaTek's WiFi and Bluetooth driver is taken from there, too, and the Android device tree started from sysretq0's `android_device_advan_x1`.
- **MediaTek, Xiaomi, MICROTRUST and Linaro** wrote the GPL drivers that parts are based on. The patches and files name their sources.
- **LineageOS** and **raspberry-vanilla** maintain the mainline device tree, ffmpeg, libcamera and Codec2 projects the Android part uses. The H.264, HEVC and VP9 support in ffmpeg follows the V4L2 request work of **Kwiboo**.
- **Google:** five patches of the Android common kernel.
- **damnms** runs this project: the LineageOS 24 port for this tablet, the decisions on what goes in and how it should behave, the tests on a real tablet, the releases and the support on XDA. Most of the code, the patch descriptions and this documentation were written with the help of **Claude Code** (Anthropic), and the patches say so. No kernel developer has reviewed them yet; reviews are welcome.

Not affiliated with Xiaomi, MediaTek, Google or LineageOS.

## License

Every file names its license or is listed in `REUSE.toml`: GPL-2.0-only for kernel patches, drivers, scripts and tools, Apache-2.0 for the Android device tree, and the license of the changed project for the patches in `android/quellen/`. See [LICENSING.md](LICENSING.md).

## Contact

Please open an issue in this repository. Name the memory size and the build, and attach the kernel log. If the picture is missing, name the panel, too: `ls /sys/bus/mipi-dsi/drivers/*/*.dsi.*` shows it on the old system. Remove serial number, MAC addresses and network names first: `werkzeuge/schwaerzen.py LOG CLEANED` replaces addresses and network names, check the result yourself.
