# H.264, HEVC and VP9 in hardware: Codec2 with ffmpeg and the V4L2 request API

The service `android.hardware.media.c2-service-ffmpeg` offers `c2.ffmpeg.h264.decoder`, `c2.ffmpeg.hevc.decoder` and `c2.ffmpeg.vp9.decoder`. ffmpeg talks to the driver `mtk-vdec-mt6789` directly (`/dev/video*`, `/dev/media*`), without libudev. The CPU copies the pictures from MM21 (8 bit) or MT2110T (10 bit) to YV12 with 8 bit in the graphics buffer.

It works on the tablet, `vergleich.sh` compares hardware and software.

## Integration

| Part | Where |
|---|---|
| Sources | `android/quellen/holen.sh` |
| `device.mk` | `TARGET_MEDIA_C2_HAL := ffmpeg` before `inherit-product … mainline_common.mk` |
| `media_codecs_c2.xml` | like the original, but VP9 up to 4096x4096 |
| Kernel | `yunluo-module.sh` loads `v4l2-h264` and `v4l2-vp9` before `mtk-vdec-mt6789` |
| BoardConfig, ueventd, SELinux, seccomp | nothing, `device/mainline/common` and AOSP already allow it |

## Properties

| Property | Default | Effect |
|---|---|---|
| `persist.vendor.ffmpeg_codec2.v4l2request.h264`, `.hevc`, `.vp9` | `1` | `0`: this format with ffmpeg in software |
| `persist.vendor.ffmpeg_codec2.v4l2request.multislice` | `0` | `1`: H.264 pictures with several slices to the hardware, too; HEVC always |
| `persist.vendor.ffmpeg_codec2.components` | `h264,hevc,vp9` | list of the codecs; `av1` is possible, but slower than dav1d |

Restart `vendor.media.c2.ffmpeg` and `media` after a change. ffmpeg has rank 272, Android's codecs 512: ffmpeg is preferred. For AV1 `c2.android.av1-dav1d.decoder` comes first.

In software: interlaced video, H.264 with 10 bit or several slices per picture, 12 bit, 4:2:2 and 4:4:4, more than 2560x2560, VP9 streams that grow without a key frame, a missing device, three errors in a row, 3 s without an answer.

## Test

`vergleich.sh [h264] [hevc] [vp9]` compares picture by picture: 28 clips H.264, 18 HEVC, 17 VP9. It needs adb and ffmpeg on the PC and creates the clips itself. A single file, with `h264_request_test` added to `PRODUCT_PACKAGES`:

```
adb push clip.h264 /data/local/tmp/
adb shell /vendor/bin/h264_request_test /data/local/tmp/clip.h264
```

The ending decides the format: `.h265` and `.hevc` are HEVC, `.ivf` is VP9, everything else H.264. Without a switch only the hardware runs and the MD5 is printed. `-b` measures the speed, `-s` software, `-a` with fallback to software, `-m` several slices with H.264, `-f` MD5 per picture, `-o FILE` writes YUV. Exit code: 0 good, 2 no device, 3 errors or damaged pictures.

## Recording H.264

`android.hardware.media.c2-service-v4l2` (`external/v4l2_codec2`) offers `c2.v4l2.avc.encoder` and talks to the driver `mtk-venc-mt6789`. It runs as instance `default` next to `ffmpeg`. Rank 128: it is used before `c2.android.avc.encoder`.

| Part | Content |
|---|---|
| `quellen/v4l2_codec2/` | patches, `holen.sh` applies them |
| `media_codecs_c2.xml` | 128x128 to 1920x1088, also upright, 30 pictures/s, 20 Mbit/s, 4 at a time |
| `init.yunluo.rc` | sets `ro.vendor.v4l2_codec2.encoder.supported.h264` if the boot image contains `androidboot.yunluo.encoder` |

**`bauen-alles.sh` builds all boot images with `encoder`.** Without that word the service runs but offers no encoder, and the CPU records. `android/tablet/encoder-an.sh` turns it on until the next restart.

The CPU still computes the picture of the camera. With the encoder in hardware its load is so low that its clock drops too far and every 25th picture is missing. Therefore the camera service runs in the group `camera-daemon` with `cpu.uclamp.min` 50 (`init.yunluo.rc`, `quellen/libcamera/0022`).

NV12 of camera and user interface goes to the hardware as dma-buf without a copy. The service converts RGB on the CPU.

`c2.android.avc.encoder` records if the property or the device is missing, and everything below 128 pixels per side. Android does not switch if an error happens during a recording.
