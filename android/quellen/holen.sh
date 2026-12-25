#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# holen.sh: ffmpeg, dessen Codec2-Dienst und libcamera fuer Android holen, die Patches von hier anwenden und in den LineageOS-Baum legen,
# dazu minigbm-upstream, drm_hwcomposer-upstream und v4l2_codec2 patchen.
# Vorhandene Klone unter quellen/ bleiben, wie sie sind. libcamera ersetzt das gleichnamige Projekt von AOSP (manifest/yunluo_kamera.xml).
# LINEAGE=ORDNER: LineageOS-Baum, ERSETZT=ORDNER: dorthin kommen die ersetzten AOSP-Projekte. Vorgabe: beide neben dem Projektordner.
set -eu
hier=$(cd "$(dirname "$0")" && pwd); q=$hier/../../quellen; neben=$(cd "$hier/../../.." && pwd); baum=${LINEAGE:-$neben/lineage}; alt=${ERSETZT:-$neben/lineage-ersetzt}
hole() { # ZIEL REPO ZWEIG BASIS
	k=$q/${2#android_external_}; k=$(echo "$k" | tr _ -)-android
	if [ ! -d "$k" ]; then
		git clone -q -b "$3" "https://github.com/raspberry-vanilla/$2" "$k"
		git -C "$k" checkout -q -b yunluo "$4"; git -C "$k" am -q "$hier/$1"/*.patch
	fi
	if [ -d "$baum/external/$1/.git" ] || [ -L "$baum/external/$1/.git" ]; then mkdir -p "$alt"; mv "$baum/external/$1" "$alt/$1-aosp"; fi
	rsync -rlp --checksum --delete --exclude=/.git "$k/" "$baum/external/$1/"
}
hole ffmpeg android_external_ffmpeg android-17.0-9.0 914a28f35988a9adf49394aaaa142606f3296d14
hole ffmpeg_codec2 android_external_ffmpeg_codec2 android-17.0 1cb7fcee97f3cedd46857f3cd8354777bed307b2
cp "$hier/../manifest/yunluo_kamera.xml" "$baum/.repo/local_manifests/"
hole libcamera android_external_libcamera android-17.0-v0.7.2 9cfde41e57f3692f2e60f65cfc0bd403fd56391d
# minigbm-upstream und drm_hwcomposer-upstream bleiben die Projekte von LineageOS, die Patches liegen nur im Baum
for n in minigbm-upstream drm_hwcomposer-upstream; do m=$baum/external/$n; for p in "$hier/$n"/*.patch; do
	git -C "$m" apply -R --check "$p" 2>/dev/null || git -C "$m" apply "$p"
done; done
# v4l2_codec2 ebenso. Die Patches bauen aufeinander auf: Passt der letzte rueckwaerts, sind alle drin
m=$baum/external/v4l2_codec2; for p in "$hier"/v4l2_codec2/*.patch; do :; done
git -C "$m" apply -R --check "$p" 2>/dev/null || git -C "$m" apply "$hier"/v4l2_codec2/*.patch
