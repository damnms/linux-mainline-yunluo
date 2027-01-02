# Building, installing and going back

This describes the kernel alone, the rescue system and Android for the Xiaomi Redmi Pad (`yunluo`). **Flashing is at your own risk.** Read [Save first](#save-first) and [Way back](#way-back) before the first write. **You can lose all data and, with a wrong write, the tablet.** The scripts and commands here write only to slot B, slot A is the way back; only the [install ZIP](#install-zip-for-the-recovery) and the [updates](#updates) use both slots.

Only the maintainer has built this so far, on one PC and for one tablet. On 25 December 2026 the commands of [Kernel only](#kernel-only) and [Rescue system](#rescue-system) and 14 of the 24 QEMU tests ran from a copy of this repository, without access to the maintainer's other files except BusyBox and the files from the tablet. Of the other ten, five need an Android build or files from the tablet, and five are newer (`hotspot`, `kopfhoerer`, `modell`, `reset`, `tippen`). Android was only built in the maintainer's own folder.

## What you need

- A Redmi Pad with an unlocked bootloader, with 4 or 6 GB of memory. The kernel takes the size of the memory and the panel from the bootloader. Only 4 GB and the panel of the vendor `0x36` were tested on a tablet.
- Root on the running Android, to save the partitions and to read files.
- A microSD card is optional.
- Debian 13 or a similar system with `gcc-aarch64-linux-gnu`, `make`, `flex`, `bison`, `bc`, `libssl-dev`, `libelf-dev`, `python3`, `cpio`, `rsync`, `openssl`, `adb`, `fastboot`, NetworkManager for the USB network. For the tests: `qemu-system-arm`, `device-tree-compiler`, `python3-cryptography`, `curl`, `gpgv`.
- For the rescue system: a static BusyBox for arm64 as `mini-linux/busybox`, for example `bin/busybox` from Debian's package [busybox-static](https://packages.debian.org/trixie/arm64/busybox-static/download) (`dpkg-deb -x FILE.deb FOLDER`; tested with 1.37.0).
- For Android: `java`, the LineageOS 24 source tree, about 100 GB for its output, at least 30 GB of swap, and Rust from `rustup` with `rust-src` in `~/.cargo`.

## Folders and variables

Large trees lie next to the checkout by default. Every default can be changed:

| Variable | Default | Meaning |
|---|---|---|
| `LINEAGE` | `../lineage` | LineageOS source tree; `mkbootimg`, `avbtool` and clang come from there |
| `ABLAGE` | `../yunluo-intern-sicherung` | saved partitions |
| `ERSETZT` | `../lineage-ersetzt` | AOSP projects that `holen.sh` replaces |
| `WIDEVINE`, `TEE` | `../yunluo-tee/geschlossen/…` | closed files from the own tablet |
| `VULKAN` | `../yunluo-vulkan/ausgabe/vulkan.panfrost.so` | PanVK library |
| `KERNEL` | `../yunluo-linux` | kernel repository, only for `serie.py schreiben` |
| `LAND` | `CH` | WiFi country of the rescue system. **Set your own country** |
| `APK_SCHLUESSEL` | public test key of AOSP | key for the overlays in `vendor-module.sh`, path without `.pk8` and `.x509.pem` |
| `JOBS` | 16 to 28 | parallel jobs |

In Android, Android itself sets the WiFi country, see [open drivers](#open-drivers-for-wifi-and-bluetooth).

## Save first

Save these partitions as root on the running Android, and keep the copies on another computer:

| Partition | Why |
|---|---|
| `boot_a`, `boot_b`, `vendor_boot_a`, `vendor_boot_b` | the way back |
| `nvdata`, `nvram`, `nvcfg`, `protect1`, `protect2`, `persist` | calibration and identity of this one tablet. **Nobody can replace them.** Never publish them |
| `misc`, `metadata`, the first MiB of `super` | written by the installation; `android/intern-schreiben.sh sichern` saves them, too |

For example:

```
adb shell su -c 'dd if=/dev/block/by-name/nvdata' > nvdata.img
adb shell su -c 'sha256sum /dev/block/by-name/nvdata'; sha256sum nvdata.img
```

**These copies are the only way back.** The RPMB of the storage cannot be saved at all, see [below](#key-store-in-the-tee). Compare the checksums of every partition. Those of `nvdata` and `persist` can differ, because Android writes to them.

## Files from your own tablet

None of these files is in this repository. Do not add them: they are closed source, or unique to each tablet.

| File | Kind | Where it goes | Where it comes from | Needed for |
|---|---|---|---|---|
| `novatek_nt36523_L83_fw01.bin` | closed source | `touch/firmware/` | `/vendor/firmware` | touchscreen, panel `0x36` |
| `novatek_nt36523_L83_fw02.bin` | closed source | `touch/firmware/` | `/vendor/firmware` | touchscreen, panels `0x44` |
| `WIFI_RAM_CODE_soc2_2_1d_1.bin`, `soc2_2_ram_wifi_1d_1_hdr.bin`, `soc2_2_ram_mcu_1d_1_hdr.bin`, `soc2_2_ram_bt_1d_1_hdr.bin`, `WMT_SOC.cfg`, `txpowerctrl.cfg`, `wifi.cfg` | closed source | `wlan/firmware/` | `/vendor/firmware` | WiFi, Bluetooth, with both sets of drivers; the build scripts need them |
| `WIFI` (2050 bytes), `BT_Addr` (440 bytes) | **unique to each tablet** | `privat/` | `APCFG/APRDEB/` in the partition `nvdata` | calibration and Bluetooth address, only for the rescue system. Android reads them from `nvdata` at every start |
| Widevine and TEE | closed source | `../yunluo-tee/geschlossen/` | `android/geschlossen-holen.sh` with `QUELLE=` the unpacked `vendor` partition | only with `YUNLUO_WIDEVINE` and `YUNLUO_TEE` |
| `fdt.dtb`, and `fdt.dts` made from it with `dtc` | **unique to each tablet**, contains the serial number | `tablet/` | `/sys/firmware/fdt` under the original kernel | only `qemu/echte-dtb.py` and `qemu/stand-test.py` |
| devicetree of `vendor_boot` | the same on every tablet, taken from an image of Xiaomi | `original/vendor_boot-dtb.img` | `unpack_bootimg.py` on the saved `vendor_boot_b` | only a test image, not flashed |

The files were tested with these versions (start of the sha256):

| File | sha256 |
|---|---|
| `novatek_nt36523_L83_fw01.bin` | `def8335c681eebb6` |
| `novatek_nt36523_L83_fw02.bin` | `fa2f35fb9811355d` |
| `WIFI_RAM_CODE_soc2_2_1d_1.bin` | `4400d29682daee66` |
| `soc2_2_ram_wifi_1d_1_hdr.bin` | `8b5e8b54782568f3` |
| `soc2_2_ram_mcu_1d_1_hdr.bin` | `97c34ee277bb8bf4` |
| `soc2_2_ram_bt_1d_1_hdr.bin` | `3234ab34b2b31f41` |

**Without the closed files** set `YUNLUO_WIDEVINE`, `YUNLUO_TEE` and `YUNLUO_VULKAN` in `android/geraet/schalter.mk` to `false`. The PanVK library is built outside of this repository, from the branch `t70pro` of <https://github.com/t70-pro-multi-os/mesa> at commit `3c20ec70986` with the patches in `android/vulkan/mesa`.

Display, GPU, storage, USB, sound, cameras, sensors and the video codecs need no firmware.

## Kernel only

These commands work without the scripts of this project. `$REPO` is the checkout.

```
git clone --branch v7.4 --depth 1 https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git
cd linux
git am $REPO/patches-yunluo/mainline/*.patch $REPO/patches-yunluo/local/*.patch
```

The series `android/` is only needed for Android. The bootloader hands over the devicetree of the vendor kernel, so the first patch of `local/` builds the right one into the image. The third takes the memory, the reserved areas and the panel over from the bootloader.

Create a directory `ramdisk` next to `linux` with the initramfs. It needs an executable `init` that mounts `/dev` and feeds the watchdog, see [Start](#start-of-a-kernel-from-slot-b). Then:

```
export ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu-
cp $REPO/bau/yunluo.config ../fragment
echo "CONFIG_INITRAMFS_SOURCE=\"$(realpath ../ramdisk)\"" >> ../fragment
make O=out KCONFIG_ALLCONFIG=$(realpath ../fragment) alldefconfig
make O=out -j$(nproc) mediatek/mt8781-xiaomi-yunluo.dtb
make O=out -j$(nproc) Image.gz modules
```

The devicetree has to be built first, the image contains it. Many drivers are modules: copy those you need into the initramfs and build `Image.gz` again. The ramdisk in the boot image stays empty, `mkbootimg.py` and `avbtool.py` come from AOSP:

```
git clone --depth 1 https://android.googlesource.com/platform/system/tools/mkbootimg ../mkbootimg
git clone --depth 1 https://android.googlesource.com/platform/external/avb ../avb
mkdir ../empty && (cd ../empty && echo . | cpio -o -H newc --owner 0:0 | gzip -n9 > ../empty.gz)
python3 ../mkbootimg/mkbootimg.py --header_version 4 --os_version 17.0.0 --os_patch_level 2026-12 \
    --kernel out/arch/arm64/boot/Image.gz --ramdisk ../empty.gz -o boot_b.img
python3 ../avb/avbtool.py add_hash_footer --image boot_b.img --partition_name boot \
    --partition_size 67108864 --algorithm NONE --salt 00
```

The image has to fit into the partition of 64 MiB.

## Rescue system

A small Linux that runs from memory. It is needed to install Android on the internal storage. Put the files for `touch/firmware/` and `wlan/firmware/` and BusyBox in place first. All commands run in the folder of this repository.

`images/bauen.sh` takes `mkbootimg` and `avbtool` from the LineageOS tree. Without one, fetch the two alone:

```
export LINEAGE=$(realpath ..)/boot-tools
git clone --depth 1 https://android.googlesource.com/platform/system/tools/mkbootimg $LINEAGE/system/tools/mkbootimg
git clone --depth 1 https://android.googlesource.com/platform/external/avb $LINEAGE/external/avb
```

`treiber/holen.sh` clones the whole kernel of the Advan X1 if `quellen/advan-x1-mainline` is missing. Only one commit of it is needed:

```
git init -q quellen/advan-x1-mainline
git -C quellen/advan-x1-mainline fetch --depth 1 https://github.com/sysretq0/advan-x1-mainline ba9ac113115d45cbced20d51c66b50f45e84de26
```

Then build. Set your own country for the rescue system:

```
git clone --branch v7.4 --depth 1 https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git bau/linux
werkzeuge/serie.py holen
treiber/holen.sh
LAND=DE bau/bauen.sh out
images/bauen.sh
```

`serie.py holen` applies all three patch series to `bau/linux`. `treiber/holen.sh` takes MediaTek's WiFi driver, which the rescue system uses, and applies `treiber/patches/`. The result is `images/boot_b-test.img`.

The system offers a serial console and a network over USB. `werkzeuge/seriell.py` sends commands to the console, `werkzeuge/stroemen.py` sends commands and data over the network; its head shows how to set the address on the PC. Important commands on the tablet:

| Command | Effect |
|---|---|
| `status` | state of the start, log, charging |
| `bleib` | stay; without it the tablet goes back to the bootloader after 15 minutes |
| `licht aus`, `licht setze 1100` | backlight off, on |
| `laden 2`, then `laden an` | charging |
| `karte 2` | microSD on |
| `speicher` | internal storage, read only |
| `intern` | internal storage writable, only for the partitions of the installation |
| `neustart bootloader` | to the bootloader |

## Android

Set `LINEAGE` to the source tree first, also if you built the rescue system with `boot-tools`: `export LINEAGE=$(realpath ..)/lineage`.

1. Get LineageOS 24 and the projects for mainline devices, in the folder of `LINEAGE`:

   ```
   repo init -u https://github.com/LineageOS/android.git -b lineage-24.0 --git-lfs
   mkdir -p .repo/local_manifests
   cp $REPO/android/manifest/yunluo_mainline.xml $REPO/android/manifest/yunluo_teile.xml .repo/local_manifests/
   repo sync
   ```

2. Fetch and patch ffmpeg, libcamera and the video and graphics services. `android/bauen.sh` repeats this step before every build and stops if a clone does not have all patches. This **changes the LineageOS tree**: `external/ffmpeg`, `external/ffmpeg_codec2` and `external/libcamera` are replaced, the old ones go to `ERSETZT`:

   ```
   android/quellen/holen.sh
   ```

3. Build the kernel. Clang and bindgen come from the LineageOS tree, `rustc` from `rustup`:

   ```
   bau/android.sh
   PATH=$LINEAGE/prebuilts/clang/host/linux-x86/clang-r547379/bin:$PATH treiber/bauen.sh out-android-alltag LLVM=1
   ```

4. Build Android and the boot images. The result is in `images/android-6-alltag*`. This **changes the LineageOS tree** again: it adds the device tree, and patches `packages/modules/Wifi` (`android/quellen/wifi/`: WiFi comes back after the hotspot, hotspot on 5 GHz and beside a WiFi connection), `external/wpa_supplicant_8` (`android/quellen/hostapd/`), `external/mesa` (`android/quellen/mesa/`: reports GPU hangs, WebView blocks WebGL without it; OpenGL ES 3.2 with geometry and tessellation shaders), `packages/apps/Updater` (`android/quellen/updater/`: notifies about the first update, too), `hardware/mainline/common` (`android/quellen/audio/`: apps share the microphone, `sensors/`: step counter and the sensor at the antennas, `usb/`: accessory mode), `vendor/lineage` (`android/quellen/lineage/`: accessory mode) and, for Widevine, `hardware/interfaces`:

   ```
   android/tablet/bauen-alles.sh
   ```

   `android/bauen.sh` runs in a scope of systemd with at most 19 GB of memory.

**Boot image and system always belong together.** Flash `boot_b.img` only with the `super` from the same build, the modules fit to no other kernel.

| Image | Use |
|---|---|
| `android-6-alltag` | normal |
| `android-6-alltag-cfi-melden` | for the first start of a new kernel: a call through the wrong type is reported and does not stop the kernel |
| `android-6-alltag-mediatek` | MediaTek's radio drivers instead of the open ones |

There is one version. It is a `userdebug` build like the normal LineageOS, with a hardened kernel: KASLR, CFI, shadow call stacks, only signed modules, no debugfs. adb needs the approval on the screen. `adb root` works only with "Rooted debugging" in the developer options, which is off by default; most test scripts need it. The key of the modules is created as `bau/modulschluessel.pem` and stays on your PC. After a change of the key delete `certs/signing_key.x509` and `certs/system_certificates.o` in `bau/out-android-alltag` and `bau/out-android-start-intern-alltag`, `make` does not notice an older file.

`bau/android-start.sh RAMDISK TARGET intern [SWITCH...]` builds a single boot image. The most important switches: `encoder` (H.264 in hardware), `cfi-melden`, `ohne-widevine`, `ohne-vulkan`, `funk-offen` ([open radio drivers](#open-drivers-for-wifi-and-bluetooth)), `tee`, and `schlaf-a` to `schlaf-e` for the steps of deep standby. `bauen-alles.sh` turns on A to D. D needs `mainline/0090`, else the temperature sensors of the chip are gone after the first sleep. If the tablet hangs in standby, build an image with `schlaf-a schlaf-b` only, or turn the other steps off until the next restart, as root: `echo a > /sys/module/yunluo_sleep/parameters/stages`. The system hardly ever enters the states of E, leave it off. `ufs-sparen-0` keeps the clocks of the internal storage on. To find out what wakes the tablet, build with `schlaf-melden` and run `android/tablet/auf-tablet/weckgrund.sh` on it without the cable; `standby.sh` measures the current with the cable, but USB cannot wake the system meanwhile. The head of the script explains all of them.

### Open drivers for WiFi and Bluetooth

The system contains the open drivers and MediaTek's. The devicetree in the boot image picks the set; system and vendor stay the same. The images of `bauen-alles.sh` use the open drivers, only `android-6-alltag-mediatek` uses MediaTek's. In a single build with `bau/android-start.sh` the switch `funk-offen` picks the open ones, without it MediaTek's run. To change, flash the other `boot_b.img`.

- **Country:** Android sets it: from the last known one or from the networks around, the one that most of them name. The driver has the channels and power limits of 232 countries from MediaTek's driver, and the rules of Linux (`regulatory.db`) apply on top. As long as the country is not known, and in the 56 countries that `regulatory.db` does not have, the rules for the whole world and the lowest limits of all countries apply.
- **Files:** the same firmware, `WIFI` and `BT_Addr` as for MediaTek's driver.
- **Hotspot:** with the open drivers it runs on `wlan1` beside the WiFi connection and takes its channel. If that channel needs radar detection (52 to 144), the hotspot uses another one of the chosen band and the radio shares its time between both. Wi-Fi Direct is off meanwhile. With MediaTek's drivers the WiFi connection ends while the hotspot runs, and there is no 5 GHz.
- **Wi-Fi Direct:** works only with the open drivers.
- **Sleep:** the radio's processor sleeps, so that the 26 MHz oscillator can go off in standby. That needs boot image and `vendor` from the same build: new modules with an older boot image do not start the radio.
- **Not tested:** a second device at the hotspot or in a Wi-Fi Direct group, a keyboard with Bluetooth.

### Key store in the TEE

By default Android keeps its keys in software. The switches `tee` and `tee-schreiben` use the secure world of the tablet instead. They need the closed files from your own tablet, and no image of `bauen-alles.sh` turns them on:

```
bau/android-start.sh $LINEAGE/out-mainline/target/product/yunluo_mainline/ramdisk.img images/android-6-tee \
    intern encoder schlaf-a schlaf-b schlaf-c schlaf-d funk-offen tee
```

| Switch | Effect |
|---|---|
| `tee` | Android starts with KeyMint and Gatekeeper of the TEE. The gate in `treiber/isee-rpmb` refuses every write to the RPMB, so a PIN cannot be set |
| `tee-schreiben` | the same, and the TEE may write to the RPMB, to any block, as with Xiaomi's kernel. A PIN or pattern works, also after a restart, as does the waiting time after wrong ones |

**Read this before you use `tee-schreiben`:**

- The RPMB is a protected part of the storage chip. **It can be neither saved nor restored**, and every write counts up a counter that never goes back.
- With an empty `/data`, Android deletes all PIN entries before it sets the first PIN, **also those of the system in the other slot**, which shares the RPMB. With the data of that system it keeps them.
- Which blocks Gatekeeper uses differs between tablets: 14011 and 14012 on ours, apparently others on that of a tester. The RPMB only takes writes that the TEE has signed.
- Never write the key of the RPMB. The gate refuses that in every mode.
- Use only the programs of the TEE from your own tablet, never newer ones.
- Every change between images with and without `tee` needs `android/intern-schreiben.sh leeren`. This deletes all data of Android and its key in `metadata`.

### Vulkan

By default everything draws with OpenGL ES. **Settings → Display → Vulkan** turns on PanVK after a restart; some apps of the system, such as the settings, then use it, too. If Android does not start with it, a boot image with the switch `ohne-vulkan` keeps it off.

### Core voltage and memory clock

The kernel sets both by the load. A configuration of your own needs `CONFIG_MTK_DVFSRC`, `CONFIG_REGULATOR_MTK_DVFSRC` and `CONFIG_INTERCONNECT_MTK_DVFSRC_EMI` built in (`=y`), as in `bau/yunluo.config`: without them display and GPU do not start. For a start of the recovery, and so for a factory reset, the bootloader leaves out the firmware for it: both stay at the maximum and the tablet never sleeps deeply. The system therefore restarts once more before Android starts.

### Encryption

The UFS controller encrypts `/data`: `CONFIG_SCSI_UFS_CRYPTO=y` in the kernel, `inlinecrypt` in `fstab.yunluo`. The format is the one the CPU writes, so data of an earlier build stays readable, and a kernel without the engine reads the new data. If the engine is missing at the start, the CPU takes over. `kernel.ufs_mediatek.nocrypto = 1` in the bootconfig forces that.

## Install on the internal storage

Both slots share `/data`. There are two ways:

| Way | Data | Needs |
|---|---|---|
| [Install ZIP](#install-zip-for-the-recovery) | stays if an older LineageOS 24 of ours was installed | a recovery of LineageOS 24, the normal or [this one](#recovery); writes to the RPMB |
| [Scripts](#scripts) | **is deleted**, also that of the system on slot A | the rescue system |

### Install ZIP for the recovery

One ZIP for everybody, by sideload in the recovery of LineageOS 24 or in the one of this system, whatever system was on the tablet before:

- **An older LineageOS 24 of ours is installed:** the data stay, with the same PIN.
- **Any other system:** the data have to be deleted first, with "Format data" in the recovery. The ZIP stops and says so if they are still there.

It needs a boot image with `tee-schreiben`: read [Key store in the TEE](#key-store-in-the-tee) first.

```
bau/android-start.sh RAMDISK IMAGES intern encoder schlaf-a schlaf-b schlaf-c schlaf-d funk-offen tee-schreiben
LINEAGE=SOURCE_TREE android/recovery/bauen.sh RELEASE/vendor_boot.img PACKAGE/vendor.img IMAGES/boot_b.img
LINEAGE=SOURCE_TREE SCHLUESSEL=KEY STAND="my build" \
    android/installation/bauen.sh PACKAGE IMAGES/boot_b.img RELEASE mainline.zip
```

`PACKAGE` holds `system.img`, `system_ext.img`, `product.img` and `vendor.img`. `RELEASE` holds the unpacked images of the normal LineageOS 24 (`ota_extractor`): the bootloader, the firmware, `dtbo`, `logo`, `vendor_boot` and `vbmeta*` of the ZIP come from there. `KEY` is the path of the signing key without `.pk8` and `.x509.pem`. It has to be the key of the recovery, and the data of an older build need the same one.

Without a recovery of LineageOS 24, flash `boot` and `vendor_boot` of the normal build with fastboot, in the release they are `recovery-boot.img` and `recovery-vendor_boot.img`, and start with volume up held. Then:

```
adb reboot sideload
adb sideload mainline.zip
```

Before the first write the ZIP checks the panel, the battery (30 %), whose data are on the tablet, and that no update is waiting. Then `update_engine_sideload` of the recovery writes everything to the slot that does not run, compares it and selects the slot last, the same way as for the normal build. If it stops, the old system starts again. The preloader is part of it, as in the normal build. On a new installation the ZIP then copies the firmware to the other slot as well, because the [updates](#updates) bring none.

If a new installation finds too little room in `super` for two systems, for example beside a large original system, the ZIP removes the old one first and says so. Then there is no old system to go back to: do not restart before the ZIP is done. After a power cut the recovery of this system starts again, with another recovery hold volume up while switching on.

Back to an older LineageOS 24, with the data: `fastboot set_active` with the letter of the old slot, then `fastboot reboot`. This works until the first update.

### Updates

`android/ota/bauen.sh` builds a package for the Updater app. It holds a whole system with its boot image and goes to the slot that does not run. The boot image is the one of the install ZIP, it fits both slots.

```
LINEAGE=SOURCE_TREE android/bauen.sh superimage ramdisk delta_generator signapk aprotoc
LINEAGE=SOURCE_TREE SCHLUESSEL=KEY android/ota/bauen.sh PACKAGE IMAGES/boot_b.img update.zip https://example.org/update.zip
```

- `KEY` has to be the key of the running system, and the build has to be newer.
- With an address the script also writes `update.zip.json`, the entry for the update list. The app reads the list from `lineage.updater.uri` in `android/geraet/system_ext.prop`: put your own address there, or pick the file in the app. It checks once a week in the background and notifies about new builds; the interval is in its settings.

**The first update after the install ZIP overwrites the system in the other slot.** The app says so before it starts. From then on the previous build of this system is in the other slot.

If the new system does not start, the tablet goes back by itself: after three failed starts, or three times 10 minutes without a finished start, the first stage selects the previous slot. `/data` then has the state from before the update.

### Recovery

The recovery is the one of LineageOS 24, with this kernel. `android/recovery/bauen.sh` puts it into the boot image, in the place of the signature, so every installation and every update brings the matching one. Do this with every boot image before you pack the ZIP or the update.

- **Start:** `adb reboot recovery`, "Restart, Recovery" in the power menu if advanced restart is on, or volume up while switching on. **Do not use `fastboot reboot recovery`:** according to the code of the bootloader it also overwrites the state of both slots in `misc`.
- **If it fails or is switched off by force,** the next start is the system. If there is no recovery in `boot`, or a damaged one, the system starts, too.
- **"Format data"** and the install ZIP work as in the normal recovery. "Erase all data" in the settings needs no recovery, the first stage does it.

### Google apps and microG

There is room for a package such as MindTheGapps for Android 17, arm64. Install it before the first start of the system: after the install ZIP choose "Reboot to recovery", so that the recovery of the new system runs, sideload the package and confirm the question about its signature. If the system has started before, erase all data afterwards. Updates with the Updater app keep the package; after an update by sideload install it again before the restart.

Tested with MindTheGapps `17.0.0-arm64-20261127`: it installs, Google's setup starts, the Play Store opens, and the package was still there after an update to TEST8 with `update_engine`, as the Updater app does it. Nobody signed in with an account.

microG needs no package for the recovery. Install its two files, microG Services and the Companion, like any app. LineageOS lets them pass as Google's, and the self-check of version 0.3.19 confirms it.

### Magisk

Tested with Magisk 31.1:

1. Install the Magisk app, copy the boot image of **exactly the installed release** to the tablet and let the app patch it there. A phone may put in the wrong Magisk, this system runs only 64-bit programs. For TEST15 it is `magisk-boot-TEST15.img`, not `recovery-boot.img`, which belongs to the normal build with another kernel
2. In the bootloader: `fastboot flash boot PATCHED_IMAGE`, it goes to the running slot
3. Start, open the app and let it finish its setup. Apps get root in the tab "Superuser", since version 31 there is no question on the screen

- **It does not start any more, for example after a bad module?** After two starts in a row that did not finish, the third one leaves Magisk out by itself. Then remove the module or Magisk in its app.
- **Updates** bring a boot image without Magisk. Install it again afterwards, or before the restart with "Install to inactive slot" in the app; the second way was not tried.
- Magisk changes the ramdisk of the boot image, and the kernel here brings its own. The first stage looks for Magisk there and starts it.
- The recovery stays in the patched image and starts without Magisk.

### Scripts

**This deletes the data of the system on slot A.** Its system partitions stay. The installation writes `boot_b`, `misc`, `metadata`, `userdata` and slot B in `super`.

1. Start the rescue system. The script reboots a running Android into the bootloader, flashes `images/boot_b-test.img` to `boot_b`, starts it and turns on the internal storage:

   ```
   android/tablet/mini.sh
   ```

2. Save the small partitions and check `misc`. This project counts failed starts at 1 MiB in `misc`; the script stops if something else is there:

   ```
   android/intern-schreiben.sh sichern misc
   ```

3. Write the system and empty the data:

   ```
   android/intern-schreiben.sh super metadata leeren
   ```

4. Start Android:

   ```
   android/tablet/start.sh images/android-6-alltag/boot_b.img
   ```

Android reads the calibration of the WiFi from `nvdata` by itself. 

For an update build again and repeat steps 1, 3 and 4 with `super` alone. Only changed blocks are transferred. Data written with a kernel before `yunluo-7.4-v20` has another format and needs `leeren` once.

A change of the kernel alone needs no Android build. Build the kernel and the drivers, put the modules into a copy of `vendor.img`, and build the boot image that belongs to it. The maintainer's tablet was updated this way:

```
LINEAGE=SOURCE_TREE APK_SCHLUESSEL=KEY android/vendor-module.sh OLD_VENDOR.img NEW_VENDOR.img
bau/android-start.sh RAMDISK TARGET intern encoder schlaf-a schlaf-b schlaf-c schlaf-d funk-offen
BILD=FOLDER android/intern-schreiben.sh super
```

Use the same switches as the boot image that runs now. Without `tee-schreiben` the data of an install with the ZIP cannot be opened.

`vendor-module.sh` replaces the kernel modules, `fstab.yunluo`, `yunluo-module.sh`, `yunluo-funk.sh`, the start file of the TEE, `sensors.conf`, the sound profile in `ucm/` and the overlay with the settings of Android's framework, and adds the touch firmware and what the open radio drivers, hotspot and Wi-Fi Direct need in `vendor`. Everything else stays. It needs `java` and always `LINEAGE`. Without `APK_SCHLUESSEL` the overlays carry the public test key of AOSP: any app could replace them, so use that for tests only. The patches for `packages/modules/Wifi` belong to the system and need an Android build. If it reports that `wpa_supplicant.conf` is missing, `OLD_VENDOR.img` is too old: build the system again.

`FOLDER` holds `system.img`, `system_ext.img`, `product.img` and the new file as `vendor.img`.

These steps have not been tested in one go on a tablet with the original system.

**Do not start slot A afterwards if the boot image has no `tee`.** Its Android cannot open the data of slot B and asks for a factory reset; after that `leeren` is needed again. The bootloader also changes the slot by itself, see [below](#start-of-a-kernel-from-slot-b).

## Start of a kernel from slot B

This is for a tablet with the original system in slot A. The [install ZIP](#install-zip-for-the-recovery) and the [updates](#updates) use both slots; look with `fastboot getvar current-slot` first. Write only to slot B.

```
adb reboot bootloader
fastboot getvar current-slot
fastboot flash boot_b boot_b.img
fastboot set_active b
fastboot reboot
```

- The bootloader gives a slot seven starts that nobody marks as good, then it changes to the other one. `fastboot set_active b` starts the count again. Android from the internal storage marks its slot when its first start is finished.
- The kernel arms the watchdog of the SoC with 31 s when it takes its own devicetree. User space has to open `/dev/watchdog0` within 90 s and keep it fed, or the tablet restarts. BusyBox does that with `watchdog -T 30 -t 10 /dev/watchdog0`.
- After three failed starts of Android, or 15 minutes without a finished start, the tablet goes to the bootloader. If the slot has never finished a start and the other one has, the tablet changes to the other slot instead, see [Updates](#updates).

## Way back

Hold volume down and power until fastboot appears.

| Situation | Step |
|---|---|
| Only `boot_b` was flashed | `fastboot flash boot_b boot_b-original.img`, `fastboot set_active a`, `fastboot reboot` |
| Android was installed with the ZIP over an older LineageOS 24 of ours, no update since then | `fastboot set_active` with the other slot, `fastboot reboot`. The data stays |
| Android was installed with the ZIP on erased data | install the old system again the way its developer describes |
| An update was installed | `fastboot set_active` with the other slot starts the previous build |
| Back to the normal LineageOS 24 at any time | flash its `boot` and `vendor_boot`, start with volume up held, sideload its ZIP. Do not format data. Tested with `20261220-3` over TEST6: data and PIN stayed |
| Android was installed with the scripts | as in the first row. The original system then finds data it cannot read and has to be reset to factory settings |
| Android does not start | start the [recovery](#recovery) and install the ZIP again, or flash the rescue system to `boot_b` |
| The slot changed by itself | `fastboot set_active b` |

The way back with a reset of the original system was not tested.

## Protection of the internal storage

The internal storage (UFS) also holds the preloader and the calibration data. A wrong write can make the tablet useless.

- In the rescue system the UFS driver is a module. Nothing touches the storage as long as it is not loaded, and the command line in the devicetree has `scsi_mod.scan=manual`.
- `ufshcd_core.bringup_ro=1` refuses all commands that change data.
- `ufshcd_core.write_lun=2` allows them for LUN 2 only, which holds the Android partitions. The LUNs with the preloader stay closed.
- `android/vorstufe/intern` locks the partitions of the device. Only `misc`, `metadata`, `super` and `userdata` stay writable. For an update Android's `update_engine` opens the boot image of the slot it writes; SELinux allows that to nobody else.
- The recovery of this system locks the same partitions, and its kernel refuses writes to the preloader. The install ZIP unlocks the firmware of the slot it writes. If the ZIP brings another preloader than the one on the tablet, it stops before the first write.
- In the normal recovery of LineageOS the install ZIP runs without these locks.

**The two parameters are off by default.** If you load the driver without the scripts, set one of them and check it in `/sys/module/ufshcd_core/parameters/` before any disk is added.

The RPMB of the storage is a special case: writes to it cannot be undone. `treiber/isee-rpmb` refuses them by default, only `tee-schreiben` lets the TEE write. Read [Key store in the TEE](#key-store-in-the-tee) first.

## Tests

| Command | What it checks |
|---|---|
| `werkzeuge/serie.py` | the patch series give exactly the tree in `bau/linux` |
| `qemu/dts-bauen.py bau/out/arch/arm64/boot/dts/mediatek/mt8781-xiaomi-yunluo.dtb` | devicetrees for QEMU, once, after `bau/bauen.sh out`. The kernel of the next line contains one of them |
| `bau/bauen.sh out-qemu qemu-test.config` | kernel with simulated hardware for the tests below |
| `qemu/*-test.py` | one driver or script each, in QEMU; the head says what. `lpm-test.py` takes the same devicetree as `dts-bauen.py`. `funk-test.py` needs `grafik/hole-pakete.py iw wpasupplicant iperf3 bluez` and `funk/paket.py` first |
| `qemu/android-kernel-test.py` | whether the Android kernel offers what Android needs |
| `werkzeuge/modul-reihenfolge.py bau/out-android-alltag` | `yunluo-module.sh` loads every module after those it needs |
| `werkzeuge/selinux-pruefen.py` | SELinux rules, after an Android build |
| `android/tablet/kopfhoerer.sh ohne` | on the running tablet, one minute: the switch for headphones at USB-C and the change of the output, without an adapter. With one see [HELP-WANTED.md](HELP-WANTED.md#analog-headphones-at-usb-c) |
| `android/tablet/pruefen.sh einbau` | on the running tablet: modules, codecs, cameras, idle states |

The scripts write their logs to `logs/` and temporary files to `tmp/` in the project folder. Git ignores both. Most messages of the drivers are debug messages, and the hardened kernel leaves them out. To see them, set `CONFIG_DYNAMIC_DEBUG=y` in `bau/android-alltag.config`, build the kernel again and, as root, `echo 'module NAME +p' > /proc/dynamic_debug/control`.

## Known problems

- With the deep sleep, the oscillator with 26 MHz is off in system sleep and the tablet draws about 10 mA. The power key, a double tap and the USB cable of a computer wake it up. The volume keys, the cover, a charger and a USB stick were not tested during this sleep.
- WiFi on 2.4 GHz is slow while a USB cable to a computer is connected. The cable disturbs the radio, it is the same with the normal build. Use 5 GHz or pull the cable.
- After an app was killed while it drew a heavy WebGL picture, the GPU driver once reported a page fault and a timeout. Only that app was affected.
- After a long sleep the open WiFi driver could not be removed cleanly, the radio then needed a reboot. Android never removes it.
- Shortly after boot Bluetooth sometimes pauses for about 1 s, and the log shows `MCU does not sleep`. The driver repeats the command, see [HELP-WANTED.md](HELP-WANTED.md#the-cut-off-answer-of-the-radios-processor).
- If the radio does not start, for example without its firmware or with a boot image from another build than `vendor`, Android's Bluetooth service crashes a few times after the start and Bluetooth stays off.
- When the display turned on, the IOMMU sometimes reported one read fault with earlier kernels, the picture was right. It did not appear in the last 120 times.
- If the crypto engine of the UFS controller fails while the system runs, the kernel refuses writes to `/data` until the next restart, instead of writing plain text. This was tested in QEMU only and never seen on the tablet.
- Under load one of the 19 temperature zones once returned no valid value, in 344 queries. The cause is unknown.
- In very low light a photo has the detail of 2 MP. Videos stay darker there than photos and can have a color cast.
- The kernel log of a crash is in `/data/vendor/kernellog/log`, `android/log-holen.py` fetches it as root. A start that ends before `/data` is there leaves no log: a restart is a full reset by the PMIC, so ramoops loses its contents.

[HARDWARE.md](HARDWARE.md) lists every part, `patches-yunluo/README.md` every patch.

## German names

| Word | Meaning |
|---|---|
| `bau`, `bauen` | build |
| `treiber` | driver |
| `werkzeuge` | tools |
| `geraet` | device |
| `holen`, `schreiben`, `senden` | fetch, write, send |
| `prüfen`, `pruefung` | check |
| `karte`, `intern` | microSD card, internal storage |
| `vorstufe`, `rettung` | first boot stage, rescue |
| `licht`, `laden`, `strom`, `schlaf` | backlight, charging, power, sleep |
| `funk`, `offen` | radio, open |
| `land` | country |
| `leeren`, `sichern` | erase, save |
| `alltag` | daily use |
| `schalter`, `stufe` | switch, step |
| `geschlossen` | closed (files) |
| `gut`, `bestanden`, `fehler`, `abbruch` | good, passed, error, aborted |
