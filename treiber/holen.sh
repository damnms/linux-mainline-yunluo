#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# holen.sh: treiber/connsys aus der Advan-Quelle (GPL, MediaTek) anlegen und treiber/patches anwenden.
# connsys ist ein eigenes Wegwerf-Git: Aenderungen dort committen, danach "holen.sh ausgeben" schreibt die Patches neu.
set -eu
cd "$(dirname "$0")"
quelle=../quellen/advan-x1-mainline stand=ba9ac11
if [ "${1:-}" = ausgeben ]; then
	rm -f patches/*.patch
	git -C connsys format-patch -q -N --zero-commit --no-signature -o ../patches "$(git -C connsys rev-list --max-parents=0 HEAD)"
	ls patches; exit 0
fi
[ -d "$quelle" ] || git clone -q https://github.com/sysretq0/advan-x1-mainline "$quelle"
[ ! -e connsys ] || { echo "treiber/connsys gibt es schon"; exit 1; }
mkdir connsys
git -C "$quelle" archive "$stand:drivers/connsys" | tar x -C connsys
g="git -C connsys -c user.name=damnms -c user.email=40913090+damnms@users.noreply.github.com -c commit.gpgsign=false"
$g init -q -b yunluo; $g add -A; $g commit -q -m "import: advan-x1-mainline drivers/connsys at $stand"
$g am -q "$PWD"/patches/*.patch
