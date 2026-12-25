#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# schnell.sh: gebaute Dateien ohne neues super auf dem laufenden Tablet testen. Nach einem Neustart ist alles wieder weg.
#   datei LOKAL ZIEL [DIENST...]   LOKAL ueber ZIEL einblenden (/vendor, /system, /apex/NAME/...), Dienste neu starten
#                                  LOKAL darf ein Ordner sein, er verdeckt dann den ganzen Zielordner: so gehen auch neue Dateien
#   modul LOKAL.ko... [-- DIENST...]  Kernelmodule tauschen: Dienste anhalten, alte entladen, neue laden, Dienste starten
#   zurueck [ZIEL|MODUL.ko...] [-- DIENST...]  zuruecknehmen, ohne Angabe alles; mehrere Module in Ladereihenfolge nennen
#   liste                          was gerade eingeblendet oder getauscht ist
# Kurznamen der Dienste: kamera, codec (ffmpeg), swcodec (Androids Software-Codecs)
set -e
A=/data/local/schnell
sh_() { adb shell "$@" </dev/null; }
dienst() { case $1 in kamera) echo vendor.camera.provider-libcamera;; codec) echo vendor.media.c2.ffmpeg;; swcodec) echo media.swcodec;; *) echo "$1";; esac; }
dienste() { local a=$1 d; shift; for d; do sh_ "setprop ctl.$a $(dienst "$d")"; done; [ $a = stop ] || [ $# = 0 ] || sleep 2
	[ $a = stop ] || for d; do d=$(dienst "$d"); echo "$d: $(sh_ getprop init.svc.$d)"; done; }
liste() { sh_ "grep ' /' /proc/self/mountinfo | grep '/local/schnell/' | cut -d' ' -f5; cat $A/module 2>/dev/null || true"; }
weg() { # ZIEL: alle Einblendungen darauf loesen; ein laufender Dienst haelt die alte Datei bis zum Neustart offen
	sh_ "while grep -q '/local/schnell/[^ ]* $1 ' /proc/self/mountinfo; do umount -l '$1' || exit 1; done; rm -rf '$A/$(echo "$1" | tr / _)'"; }
entladen() { local n r=; for n; do n=$(basename "$n" .ko); r="${n//-/_} $r"; done # umgekehrt zur Ladereihenfolge
	sh_ "for m in $r; do ! grep -q \"^\$m \" /proc/modules || rmmod \$m || exit 1; done"; }
laden() { sh_ "for p in $*; do insmod \$p || exit 1; done"; }
adb root >/dev/null; adb wait-for-device
b=$1; [ $# = 0 ] || shift
arg=(); while [ $# -gt 0 ] && [ "$1" != -- ]; do arg+=("$1"); shift; done; [ "$1" != -- ] || shift
case $b in
datei)
	l=${arg[0]} z=${arg[1]}; k=$A/$(echo "$z" | tr / _)
	t=f; [ ! -d "$l" ] || t=d
	sh_ "test -$t '$z'" || { echo "$z gibt es auf dem Tablet nicht"; exit 1; }
	weg "$z"; sh_ "mkdir -p $A; chmod 755 $A"; [ $t = f ] || sh_ "rm -rf '$k'"; adb push "$l" "$k" >/dev/null
	sh_ "chown -R \$(stat -c %u:%g '$z') '$k'; chmod -R u=rwX,go=rX '$k'; chmod \$(stat -c %a '$z') '$k'; chcon -R \$(stat -c %C '$z') '$k'; mount --bind '$k' '$z'"
	summe="find . -type f | sort | xargs sha256sum"
	if [ $t = d ]; then a=$(sh_ "cd '$z' && $summe") b=$(cd "$l" && eval "$summe"); else a=$(sh_ "sha256sum <'$z'") b=$(sha256sum <"$l"); fi
	[ "$a" = "$b" ] || { echo "Einblendung stimmt nicht"; exit 1; }
	echo "eingeblendet: $z"; dienste restart "${arg[@]:2}" "$@" ;;
modul)
	# $A/module: getauschte Module in Ladereihenfolge
	sh_ "mkdir -p $A; touch $A/module"; p=(); for l in "${arg[@]}"; do n=$(basename "$l"); adb push "$l" $A/ >/dev/null; p+=("$A/$n"); done
	dienste stop "$@"; [ $# = 0 ] || sleep 1; entladen "${p[@]}" || { echo "Modul in Benutzung: Dienst angeben (-- kamera)"; exit 1; }
	laden "${p[@]}"; for l in "${p[@]}"; do n=${l##*/}; sh_ "sed -i /^$n\$/d $A/module; echo $n >>$A/module"; done; dienste start "$@" ;;
zurueck)
	[ ${#arg[@]} -gt 0 ] || mapfile -t arg < <(liste)
	dienste stop "$@"; [ $# = 0 ] || sleep 1; ko=() p=()
	for z in "${arg[@]}"; do case $z in *.ko) ko+=("$z") ;; *) weg "$z"; echo "zurueck: $z" ;; esac; done
	if [ ${#ko[@]} -gt 0 ]; then
		entladen "${ko[@]}"
		for z in "${ko[@]}"; do ! sh_ "test -f /vendor/lib/modules/$z" || p+=("/vendor/lib/modules/$z"); sh_ "rm -f $A/$z; sed -i /^$z\$/d $A/module"; done
		laden "${p[@]}"; echo "zurueck: ${ko[*]}"
	fi; dienste start "$@" ;;
liste) liste ;;
*) sed -n 3,10p "$0"; exit 1 ;;
esac
