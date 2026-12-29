# Licenses

The license of a file is the one in its head. `REUSE.toml` names it for files that cannot carry a head. The texts are in `LICENSES/`.

| Path | License | Source |
|---|---|---|
| `patches-yunluo/mainline`, `local` | GPL-2.0-only, new files as in their head; bindings also BSD-2-Clause | for Linux 7.4 (`87b69755cfd3`). Patches of sysretq0: <https://github.com/sysretq0/advan-x1-mainline> |
| `patches-yunluo/android` | GPL-2.0-only | five patches of Google from the [Android common kernel](https://android.googlesource.com/kernel/common), two new |
| `treiber/isee` | GPL-2.0, Copyright (c) 2015-2019 MICROTRUST Incorporated, Linaro, STMicroelectronics, Google | `drivers/tee/teei/400` of the [vendor kernel](https://github.com/xiaomi-mt6789-devs/kernel_xiaomi-yunluo), commit `d92da041e3ad`. 64 of 80 files are unchanged, 16 are adapted to Linux 7.4 or corrected |
| `treiber/isee-rpmb` | GPL-2.0-only | new |
| `treiber/patches` | the license of the changed file: GPL-2.0, or GPL-2.0 OR BSD-3-Clause | for `drivers/connsys` of <https://github.com/sysretq0/advan-x1-mainline>, commit `ba9ac113115d`, driver by MediaTek |
| `android/quellen/ffmpeg` | LGPL-2.1-or-later | for <https://github.com/raspberry-vanilla/android_external_ffmpeg>, commit `914a28f35988`; the control setup is derived from the v4l2-request branch of Kwiboo |
| `android/quellen/ffmpeg_codec2` | Apache-2.0 | for <https://github.com/raspberry-vanilla/android_external_ffmpeg_codec2>, commit `1cb7fcee97f3` |
| `android/quellen/libcamera` | LGPL-2.1-or-later, tuning files CC0-1.0, `Android.bp` and HAL glue as in the source | for <https://github.com/raspberry-vanilla/android_external_libcamera>, commit `9cfde41e57f3` |
| `android/quellen/minigbm-upstream` | BSD-3-Clause | for <https://github.com/LineageOS/android_external_minigbm-upstream>, commit `b9132553f721` |
| `android/quellen/drm_hwcomposer-upstream` | Apache-2.0 | for <https://github.com/LineageOS/android_external_drm_hwcomposer-upstream>, commit `75c1e12adac7` |
| `android/quellen/v4l2_codec2` | BSD-3-Clause | for <https://github.com/LineageOS/android_external_v4l2_codec2>, commit `6685af1c6546` |
| `android/quellen/hardware_interfaces` | Apache-2.0 | for AOSP `hardware/interfaces` |
| `android/quellen/wifi` | Apache-2.0 | for <https://github.com/LineageOS/android_packages_modules_Wifi>, commit `a037b186db71` |
| `android/quellen/updater` | Apache-2.0 | for <https://github.com/LineageOS/android_packages_apps_Updater>, commit `e04a26328ec5` |
| `android/quellen/audio` | Apache-2.0 | for <https://github.com/LineageOS/android_hardware_mainline_common>, commit `6756f5641919` |
| `android/quellen/hostapd` | BSD-3-Clause | for <https://github.com/LineageOS/android_external_wpa_supplicant_8>, commit `4d70ee05` |
| `android/quellen/mesa` | MIT | for <https://github.com/LineageOS/android_external_mesa>, commit `2c12989`; the patch is by lexia lim, from <https://github.com/t70-pro-multi-os/mesa>, branch `t70pro` |
| `android/vulkan/mesa` | MIT | for <https://github.com/t70-pro-multi-os/mesa>, branch `t70pro`, commit `3c20ec70986` |
| `android/f2fs/*.patch` | GPL-2.0-only | for <https://android.googlesource.com/platform/external/f2fs-tools>, commit `c64468cb6397` |
| `android/geraet`, `android/vulkan`, `android/manifest` | Apache-2.0 | new, in the form of the LineageOS device trees; started from <https://github.com/sysretq0/android_device_advan_x1> |
| everything else: scripts, configurations, `qemu/`, `mini-linux/`, `werkzeuge/`, `android/vorstufe/`, documentation | GPL-2.0-only | new |

A patch in `patches-yunluo/` can contain files with other licenses, for example a binding under `GPL-2.0-only OR BSD-2-Clause`. The new file says so itself.

Not in this repository: firmware, images of Xiaomi, closed libraries, data of a device.
