#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# encoder-an.sh: Encoder in Hardware (H.264, HEVC) bis zum naechsten Neustart anbieten. Startet Androids Oberflaeche neu.
# Dauerhaft: Startbild mit bau/android-start.sh ... encoder bauen.
set -e; P=ro.vendor.v4l2_codec2.encoder.supported.h264; Q=${P%h264}hevc
adb root >/dev/null; sleep 2; adb wait-for-device
adb shell "[ -n \"\$(getprop $P)\" ] || setprop $P true; [ -n \"\$(getprop $Q)\" ] || setprop $Q true; setprop ctl.restart android-hardware-media-c2-v4l2-hal; sleep 2; stop; start"
adb shell 'for i in $(seq 60); do [ "$(getprop init.svc.bootanim)" = stopped ] && dumpsys media.player >/dev/null 2>&1 && break; sleep 1; done'
n=$(adb shell dumpsys media.player | grep -cE 'Encoder "c2.v4l2.(avc|hevc).encoder"' || true)
[ "$n" = 2 ] && echo "Encoder in Hardware ist an, aus nach dem naechsten Neustart" || { echo "Encoder fehlt: $P=$(adb shell getprop $P), Dienst $(adb shell getprop init.svc.android-hardware-media-c2-v4l2-hal)"; exit 1; }
