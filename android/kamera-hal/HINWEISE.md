# Camera HAL: libcamera with a software ISP

Source: `android/quellen/libcamera/` (libcamera 0.7.2, based on raspberry-vanilla `android-17.0-v0.7.2`).

Way of the picture: sensor → `mt6789-camif` → 10 bit Bayer → pipeline `simple` with the software ISP on the CPU → up to three NV12 streams of their own size → HAL. The HAL makes the JPEG from NV12.

Preview, photos, video and switching between the cameras work on the tablet.

## Integration

| Part | Where |
|---|---|
| libcamera in the source tree | `android/quellen/holen.sh`. The AOSP project `external/libcamera` has modules of the same name and is replaced, `manifest/yunluo_kamera.xml` takes it out of `repo sync`. Another path does not work: `libyaml` is only visible for `//external/libcamera` |
| Device tree | `kamera/*.yaml`, two `prebuilt_etc` in `Android.bp` |
| `device.mk` | `TARGET_CAMERA_PROVIDER_HAL := libcamera` before `inherit-product … mainline_common.mk`. `device/mainline/common` then adds the APEX `com.android.hardware.camera.libcamera` |
| Kernel | `CONFIG_VIDEO_GC08A3=m`, `CONFIG_VIDEO_HI846=m`, `mt6789-camif.ko`; `yunluo-module.sh` loads them before the services |

Changed against the source: `libyuv` of AOSP instead of `libyuv_chromium`, no `libpisp` (Raspberry Pi only), an own entry for `cam`. The IPA `ipa_soft_simple` runs in the process of the HAL; the fork skips the check of its signature.

## Test on the tablet

As root. HAL and `cam` cannot use the camera at the same time:

```
stop vendor.camera.provider-libcamera
cam -l
cam -c 1 -I
cam -c 1 -C5 -s role=raw --file=/data/local/tmp/raw-#.bin
cam -c 1 -C30 -s width=1280,height=720,pixelformat=NV12 --file=/data/local/tmp/picture-#.nv12
start vendor.camera.provider-libcamera
dumpsys media.camera | head -60
```

`cam -l` shows the numbers of the cameras. They change, look before every run. For NV12 `cam` needs the libraries of the APEX, otherwise it only delivers raw pictures:

```
A=/apex/com.android.hardware.camera.libcamera
export LD_LIBRARY_PATH=$A/lib64/libcamera/ipa:$A/lib64 LIBCAMERA_IPA_MODULE_PATH=$A/lib64/libcamera/ipa/ LIBCAMERA_IPA_CONFIG_PATH=$A/etc/libcamera/ipa/
```

## Frame rate

Measured on the tablet:

| Recording | Frames per second |
|---|---|
| rear, 3264x2448 | 29 |
| front, 1632x1224 | 30 |
| front, 3264x2448 | 17 with 60 ms exposure |
| 1080p video with sound, rear and front | 30 |

Outputs up to 1.2 times half the size of the raw picture are computed from half the resolution: 1080p of the rear camera comes from 1632x1224. Larger outputs, that is photos, use all pixels. The front sensor delivers 1632x1224 for preview and video, 1080p is scaled up from that, and 3264x2448 for photos.

Time per picture at half resolution on one core, 3264x2448:

| | 2.0 GHz (small) | 2.2 GHz (big) |
|---|---|---|
| without color matrix | 14.1 ms | 6.6 ms |
| with color matrix | 17.4 ms | 8.3 ms |

That holds for 10 bit data with NEON (`debayer_neon.h`). Other formats use tables, with a color matrix that takes 46.6 ms. Noise reduction, from a gain of 2 on, costs 6 ms per picture of 1632x1224 on two small cores.

## Picture quality

| Part | File in libcamera | Setting |
|---|---|---|
| Black level, white points, color matrices, range of the focus motor | `src/ipa/simple/data/gc08a3.yaml`, `hi846.yaml` | per sensor; the files say where the values come from |
| Autofocus | `src/ipa/simple/algorithms/af.cpp` | continuous, single, one window |
| Exposure | `src/ipa/simple/algorithms/agc.cpp` | up to 60 ms, 16× analog, 4× digital |
| Noise reduction | `src/ipa/simple/algorithms/adjust.cpp` | `kLumaNoise`, `kChromaNoise` |

New values can be tested without a build: change the folder `simple` with all `.yaml` files and overlay it with `android/tablet/schnell.sh datei FOLDER /apex/com.android.hardware.camera.libcamera/etc/libcamera/ipa/simple kamera`.

## Limits

- The colors were not checked with a color chart. The edge of overexposed lamps was only checked with test pictures.
- Autofocus only at the rear, the front camera has no motor. No flash, no manual exposure or focus. Hardware level LIMITED.
- `YUV_420_888` has the range 16 to 235, Android apps expect 0 to 255.
- `device/mainline/common` announces `camera.full` and `camera.raw`, the HAL does not fulfil them.
- In very low light the pictures are dark, those of the front camera more than those of the rear one.
