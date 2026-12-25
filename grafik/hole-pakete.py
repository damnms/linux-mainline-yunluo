#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""hole-pakete.py PAKET...: loest Abhaengigkeiten fuer ARM64 aus Debians Paketliste auf, laedt und prueft sie, packt sie nach wurzel/ aus.
Fehlt paketliste/Packages, wird sie geholt und ueber die Signatur von Debian geprueft (Paket debian-archive-keyring)."""
import hashlib, lzma, re, subprocess, sys, pathlib
SUITE = 'trixie'
hier = pathlib.Path(__file__).resolve().parent
liste = hier/'paketliste/Packages'
for d in ('paketliste', 'debs', 'wurzel'): (hier/d).mkdir(exist_ok=True)
if not liste.exists():
    def hole(name): return subprocess.run(['curl', '-fsSL', f'https://deb.debian.org/debian/dists/{SUITE}/{name}'], check=True, stdout=subprocess.PIPE).stdout
    schluessel = next((k for e in ('pgp', 'gpg') if (k := pathlib.Path(f'/usr/share/keyrings/debian-archive-keyring.{e}')).exists()), None)
    if not schluessel: sys.exit('Paket debian-archive-keyring fehlt')
    release = subprocess.run(['gpgv', '-q', '--keyring', schluessel, '-o', '-'], input=hole('InRelease'), check=True, stdout=subprocess.PIPE).stdout.decode()
    name = 'main/binary-arm64/Packages.xz'
    summe = re.search(rf'^ ([0-9a-f]{{64}}) +\d+ {name}$', release, re.M)[1]
    daten = hole(name)
    if hashlib.sha256(daten).hexdigest() != summe: sys.exit('Pruefsumme der Paketliste falsch')
    liste.write_bytes(lzma.decompress(daten))
pk, gibt = {}, {}
for abs_ in liste.read_text().split('\n\n'):
    f = dict(re.findall(r'^([A-Za-z0-9-]+): (.*)$', abs_, re.M))
    if 'Package' not in f: continue
    pk[f['Package']] = f
    for p in re.split(r',\s*', f.get('Provides', '')):
        if p: gibt.setdefault(p.split()[0], []).append(f['Package'])
ohne = {'debconf', 'debconf-2.0', 'perl', 'perl-base', 'dpkg', 'init-system-helpers', 'libc-bin'}
fertig, offen = {}, sys.argv[1:]
while offen:
    n = offen.pop()
    if n not in pk: n = (gibt.get(n) or [None])[0]
    if not n or n in fertig or n in ohne: continue
    fertig[n] = pk[n]
    for feld in ('Depends', 'Pre-Depends'):
        for d in re.split(r',\s*', pk[n].get(feld, '')):
            if d:
                alt = [re.split(r'[\s:(]', a.strip())[0] for a in d.split('|')]
                if not any(a in fertig for a in alt): offen.append(alt[0])
summe = 0
for n, f in sorted(fertig.items()):
    z = hier/'debs'/pathlib.Path(f['Filename']).name
    if not z.exists():
        subprocess.run(['curl', '-fsS', '-o', z, 'https://deb.debian.org/debian/' + f['Filename']], check=True)
    if hashlib.sha256(z.read_bytes()).hexdigest() != f['SHA256']: sys.exit('Pruefsumme falsch: ' + n)
    subprocess.run(['dpkg-deb', '-x', z, hier/'wurzel'], check=True)
    summe += int(f['Size']); print(n, f['Version'])
print(len(fertig), 'Pakete', summe >> 20, 'MiB')
