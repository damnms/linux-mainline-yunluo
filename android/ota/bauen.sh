#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# bauen.sh PAKET STARTBILD ZIEL.zip [ADRESSE]: Update-Paket fuer die Updater-App, ein ganzes System fuer den Slot, der gerade nicht laeuft.
# PAKET: Ordner mit system.img, system_ext.img, product.img, vendor.img. STARTBILD: boot_b*.img aus android-start.sh mit "tee-schreiben" aus demselben Bau,
# es passt auf beide Slots. Bootloader und Firmware sind nicht dabei: Nach dem Installations-ZIP sind sie in beiden Slots gleich.
# LINEAGE=Quellbaum nach android/bauen.sh mit den Zielen delta_generator signapk aprotoc dazu, WERKZEUGE=anderer Ordner host/linux-x86. SCHLUESSEL=PFAD ohne Endung (.pk8, .x509.pem): Das laufende System nimmt nur Pakete mit dem Schluessel, mit dem es selbst gebaut ist.
# ZEIT=Sekunden seit 1970, nur fuer Tests: Bauzeit, die das Paket nennt. Vorgabe ist die des Systems. Ein aelteres Paket lehnt das Tablet ab.
# DAZU=ORDNER: auch alle anderen Abbilder dieses Ordners einpacken (Firmware, vendor_boot, vbmeta), fuer installation/bauen.sh.
# Mit ADRESSE (URL des ZIP) entsteht daneben ZIEL.zip.json, der Eintrag fuer die Liste der Updates (lineage.updater.uri in android/geraet/system_ext.prop).
set -euo pipefail
[ $# -ge 3 ] || { sed -n 3,10p "$0"; exit 1; }
hier=$(cd "$(dirname "$0")" && pwd); p=$(realpath "$1"); b=$(realpath "$2"); z=$(realpath -m "$3"); adresse=${4:-}
L=${LINEAGE:?LINEAGE fehlt}; k=${SCHLUESSEL:?SCHLUESSEL fehlt}; h=${WERKZEUGE:-$L/out-mainline/host/linux-x86}; export LD_LIBRARY_PATH="$h/lib64"
t=$(mktemp -d "$(realpath "$hier/../../..")/ota-XXXX"); trap 'rm -rf "$t"' EXIT; mkdir -p "$t/z/META-INF/com/android"
teile="system system_ext product vendor"
eigen() { /usr/sbin/debugfs -R 'cat /system/build.prop' "$p/system.img" 2>/dev/null | sed -n "s/^$1=//p" | head -n1; }
zeit=${ZEIT:-$(eigen ro.build.date.utc)}; sdk=$(eigen ro.build.version.sdk); spl=$(eigen ro.build.version.security_patch); inc=$(eigen ro.build.version.incremental)
fp=$(eigen ro.system.build.fingerprint); version=$(eigen ro.lineage.build.version); [ -n "$version" ] || version=$(/usr/sbin/debugfs -R 'cat /etc/build.prop' "$p/product.img" 2>/dev/null | sed -n 's/^ro.lineage.build.version=//p')
for x in "$zeit" "$sdk" "$spl" "$inc" "$fp" "$version"; do [ -n "$x" ] || { echo "Angaben im System fehlen: $zeit $sdk $spl $inc $fp $version"; exit 1; }; done
# Beide Slots teilen sich super (9126805504 Bytes), jeder bekommt weniger als die Haelfte, wie in BoardConfig.mk
cat >"$t/dynamisch" <<D
super_partition_groups=main
super_main_group_size=4290772992
super_main_partition_list=$teile
D
# Nach dem Schreiben bindet update_engine das neue System ein. Dabei kopiert backuptool_ab von LineageOS, was addon.d nennt (Google-Apps),
# aber nur in userdebug und nur, wenn jemand system im Recovery beschrieben hat. Danach laeuft otapreopt_script wie im normalen ROM.
# Nicht im Installations-ZIP: Im Recovery laeuft backuptool_ab nie
cat >"$t/danach" <<D
RUN_POSTINSTALL_system=true
POSTINSTALL_PATH_system=system/bin/otapreopt_script
FILESYSTEM_TYPE_system=ext4
POSTINSTALL_OPTIONAL_system=true
D
danach=; [ -n "${DAZU:-}" ] || danach=--new_postinstall_config_file=$t/danach
namen=boot; bilder=$b; for n in $teile; do namen=$namen:$n; bilder=$bilder:$p/$n.img; done
[ -z "${DAZU:-}" ] || for f in "$DAZU"/*.img; do n=${f##*/}; namen=$namen:${n%.img}; bilder=$bilder:$f; done
g() { "$h/bin/delta_generator" "$@" >>"$t/log" 2>&1 || { tail -20 "$t/log"; exit 1; }; }
g --partition_names="$namen" --new_partitions="$bilder" --dynamic_partition_info_file="$t/dynamisch" --max_timestamp="$zeit" ${danach:+"$danach"} --out_file="$t/roh"
# Der Schluessel hat 2048 Bit, die Unterschrift 256 Bytes
g --in_file="$t/roh" --signature_size=256 --out_hash_file="$t/h" --out_metadata_hash_file="$t/mh"
openssl pkcs8 -in "$k.pk8" -inform DER -nocrypt -out "$t/pem"
for x in h mh; do openssl pkeyutl -sign -inkey "$t/pem" -pkeyopt digest:sha256 -in "$t/$x" -out "$t/$x.sig"; done; rm "$t/pem"
g --in_file="$t/roh" --signature_size=256 --payload_signature_file="$t/h.sig" --metadata_signature_file="$t/mh.sig" --out_file="$t/z/payload.bin"; rm "$t/roh"
openssl x509 -in "$k.x509.pem" -pubkey -noout >"$t/pub"; g --in_file="$t/z/payload.bin" --public_key="$t/pub"
g --in_file="$t/z/payload.bin" --properties_file="$t/z/payload_properties.txt"
printf '%s\n' ota-required-cache=0 ota-type=AB "post-build=$fp" "post-build-incremental=$inc" "post-sdk-level=$sdk" "post-security-patch-level=$spl" "post-timestamp=$zeit" pre-device=yunluo_mainline >"$t/z/META-INF/com/android/metadata"
printf 'type: AB\nprecondition { device: "yunluo_mainline" }\npostcondition { device: "yunluo_mainline" build: "%s" build_incremental: "%s" timestamp: %s sdk_level: "%s" security_patch_level: "%s" }\n' "$fp" "$inc" "$zeit" "$sdk" "$spl" |
	"$h/bin/aprotoc" --encode=build.tools.releasetools.OtaMetadata -I"$L/build/make/tools/releasetools" ota_metadata.proto >"$t/z/META-INF/com/android/metadata.pb"
rm -f "$t/roh.zip" "$z"; (cd "$t/z" && zip -q -X -0 -r "$t/roh.zip" payload.bin payload_properties.txt META-INF)
java -Xmx4096m -Djava.library.path="$h/lib64" -jar "$h/framework/signapk.jar" -w "$k.x509.pem" "$k.pk8" "$t/roh.zip" "$z"
(cd "${z%/*}" && sha256sum "${z##*/}" >"${z##*/}.sha256sum")
# Stellen der unverpackten Dateien im ZIP: Damit kann die App ein Update auch beim Herunterladen schreiben
python3 -I - "$z" "$adresse" "$zeit" "$version" "$spl" "$sdk" <<'P'
import json, os, struct, sys, zipfile
z, adresse, zeit, version, spl, sdk = sys.argv[1:]; stelle = {}
with zipfile.ZipFile(z) as f, open(z, 'rb') as r:
    for i in f.infolist():
        r.seek(i.header_offset); k = r.read(30); a = i.header_offset + 30 + sum(struct.unpack('<HH', k[26:30]))
        if i.filename.startswith('payload'): assert i.compress_type == 0, i.filename
        stelle[i.filename.split('/')[-1]] = a, i.file_size
    r.seek(stelle['payload.bin'][0]); k = r.read(24); assert k[:4] == b'CrAU', 'payload.bin'
    # Kopf, Manifest und deren Unterschrift
    stelle['payload_metadata.bin'] = stelle['payload.bin'][0], 24 + struct.unpack('>Q', k[12:20])[0] + struct.unpack('>I', k[20:24])[0]
if adresse:
    n = ('payload_metadata.bin', 'payload.bin', 'payload_properties.txt', 'metadata', 'metadata.pb')
    e = {'filename': z.split('/')[-1], 'sha256': open(z + '.sha256sum').read().split()[0], 'size': os.path.getsize(z), 'url': adresse, 'os_patch_level': spl, 'os_sdk_level': int(sdk),
         'ota_property_files': ','.join(f'{x}:{stelle[x][0]}:{stelle[x][1]}' for x in n)}
    json.dump([{'datetime': int(zeit), 'type': 'unofficial', 'version': version, 'files': [e]}], open(z + '.json', 'w'), indent=2); open(z + '.json', 'a').write('\n')
P
ls -la "$z"
