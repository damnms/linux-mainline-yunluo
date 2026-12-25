#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# modulschluessel.sh: einmal den Schluessel anlegen, mit dem die Module der Alltagsversion signiert werden. Er bleibt auf dem PC.
# Der Kernel laedt nur Module mit dieser Signatur. Geht der Schluessel verloren: neu anlegen, Kernel, Module und System neu bauen.
set -eu
k=$(cd "$(dirname "$0")" && pwd)/modulschluessel.pem; [ ! -s "$k" ] || exit 0
umask 077; export TMPDIR="${k%/*}/../tmp"; mkdir -p "$TMPDIR"; t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
openssl req -new -nodes -utf8 -sha256 -days 36500 -batch -x509 -newkey rsa:4096 -subj "/CN=yunluo module" -addext "basicConstraints=critical,CA:FALSE" \
	-addext "keyUsage=digitalSignature" -outform PEM -out "$t/crt" -keyout "$t/key" 2>/dev/null
cat "$t/key" "$t/crt" >"$k"
