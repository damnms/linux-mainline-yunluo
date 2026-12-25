#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# vergleich.sh [h264] [hevc] [vp9]: Videodecoder pruefen, ohne Angabe alle drei. Erzeugt Clips mit je einem Merkmal, decodiert sie auf dem
# Tablet in Hardware und in Software (h264_request_test) und vergleicht die MD5 jedes Bildes. Braucht adb, ffmpeg mit libx264, libx265 und libvpx.
set -eu
hier=$(cd "$(dirname "$0")" && pwd); export TMPDIR="$hier/../../tmp"; mkdir -p "$TMPDIR"; t=$(mktemp -d); trap 'rm -rf "$t"' EXIT; mkdir "$t/clips"
[ $# -gt 0 ] || set -- h264 hevc vp9
mkdir -p "$hier/test" # Testbild mit Rauschen: 300 Bilder in 720p und 1080p, bleibt fuer den naechsten Lauf liegen
for g in 1280x720 1920x1080; do d=$hier/test/test-${g#*x}p.h264; [ -s "$d" ] || ffmpeg -v error -f lavfi -i "testsrc2=size=$g:rate=30" \
	-vf noise=alls=12:allf=t,format=yuv420p -frames:v 300 -c:v libx264 -profile:v high -b:v 4M -f h264 "$d"; done
clip() { ffmpeg -v error -i "$hier/test/test-720p.h264" -vf scale=640:368 -frames:v 24 -c:v libx264 -qp 26 \
	-x264-params "scenecut=0:b-adapt=0:keyint=250:$2" -f h264 "$t/clips/$1.h264" & }
h264() {
	clip i keyint=1; clip p1 bframes=0:ref=1:weightp=0; clip p4 bframes=0:ref=4:weightp=0; clip p4w bframes=0:ref=4:weightp=2
	clip cavlc cabac=0:bframes=2:ref=2; clip ohnefilter no-deblock=1; clip pyramide bframes=3:b-pyramid=normal:ref=4; clip gewichtet bframes=3:weightb=1:ref=4
	wait
	for d in none spatial temporal; do for b in 1 3; do for r in 1 2 4; do clip "b-$d-$b-$r" "direct=$d:bframes=$b:ref=$r:b-pyramid=none:weightb=0:weightp=0"; done; done; wait; done
	cp "$hier"/test/*.h264 "$t/clips/"
}
# NAME GROESSE FORMAT PARAMETER
hclip() { ffmpeg -v error -i "$hier/test/test-720p.h264" -vf "scale=$2,format=$3" -frames:v 24 -c:v libx265 -preset medium \
	-x265-params "log-level=none:$4" -f hevc "$t/clips/$1.h265" & }
hevc() {
	g=640x368 a=yuv420p z=yuv420p10le
	hclip h-i $g $a keyint=1; hclip h-p $g $a bframes=0:ref=4; hclip h-pyramide $g $a bframes=4:b-pyramid=1:ref=4; hclip h-gewichtet $g $a bframes=3:weightb=1:weightp=1
	wait
	hclip h-ctu16 $g $a ctu=16; hclip h-ctu32 $g $a ctu=32; hclip h-amp $g $a amp=1:rect=1:tu-inter-depth=3:tu-intra-depth=3; hclip h-skalierung $g $a scaling-list=default
	wait
	hclip h-tskip $g $a tskip=1:cu-lossless=1; hclip h-verlustfrei $g $a lossless=1; hclip h-ohnefilter $g $a deblock=0:sao=0; hclip h-slices $g $a slices=4
	wait
	hclip h-10bit $g $z bframes=3:ref=3; hclip h-10bit-i $g $z keyint=1; hclip h-ungerade 854x482 $a bframes=2; hclip h-1080p 1920x1080 $a bframes=3
	wait; hclip h-1080p-10bit 1920x1080 $z bframes=3; hclip h-1440p 2560x1440 $a bframes=2; wait
}
# NAME GROESSE FORMAT SCHALTER...
vclip() { n=$1 v=$2 f=$3; shift 3; ffmpeg -v error -i "$hier/test/test-720p.h264" -vf "scale=$v,format=$f" -frames:v 24 -c:v libvpx-vp9 \
	-cpu-used 5 -b:v 1500k -threads 4 "$@" -f ivf "$t/clips/$n.ivf" & }
vp9() {
	g=640x368 a=yuv420p z=yuv420p10le
	vclip v-i $g $a -g 1; vclip v-p $g $a -lag-in-frames 0; vclip v-altref $g $a -auto-alt-ref 1 -lag-in-frames 12; vclip v-resilient $g $a -error-resilient 1
	wait
	vclip v-parallel $g $a -frame-parallel 1; vclip v-segmente $g $a -aq-mode 2; vclip v-zyklisch $g $a -aq-mode 3 -deadline realtime -lag-in-frames 0
	vclip v-verlustfrei $g $a -lossless 1; wait
	vclip v-klein 208x120 $a; vclip v-ungerade 325x243 $a; vclip v-hoch 368x640 $a; vclip v-grob $g $a -crf 60 -b:v 0
	wait
	vclip v-10bit $g $z -lag-in-frames 12; vclip v-10bit-i $g $z -g 1; vclip v-1080p 1920x1080 $a -tile-columns 2 -tile-rows 1; vclip v-1080p-10bit 1920x1080 $z
	wait; vclip v-1440p 2560x1440 $a -tile-columns 2; wait
}
for c; do case $c in h264|hevc|vp9) $c ;; *) sed -n 3,4p "$0"; exit 1 ;; esac; done
adb shell 'rm -rf /data/local/tmp/vergleich'; adb push "$t/clips" /data/local/tmp/vergleich >/dev/null
adb shell 'cd /data/local/tmp/vergleich; p=$(command -v h264_request_test || echo ../h264test); b() { grep -E "^ *[0-9]+ [0-9a-f]{32}"; }; s=0 k=0
for f in *.*; do $p -f $f 2>/dev/null | b >h; $p -s -f $f 2>/dev/null | b >w; n=$(cmp -s h w && echo 0 || grep -vxFf w h | wc -l); z=$(wc -l <h)
if [ -s h ] && cmp -s h w; then k=$((k + 1)); else s=1; fi
echo "${f%.*}: $z Bilder, $n abweichend"; done; echo "$k Clips gleich"; [ $s = 0 ] && echo BESTANDEN || echo FEHLER; rm -rf /data/local/tmp/vergleich'
