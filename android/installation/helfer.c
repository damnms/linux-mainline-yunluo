// SPDX-License-Identifier: GPL-2.0-only
// helfer lage SUPER NAME=BYTES...             Platz fuer Slot B suchen, "NAME MIB BYTES" je Partition ausgeben. Schreibt nichts
// helfer tabelle SUPER NAME=BYTES...          die Tabelle von Slot B samt Kopie schreiben, passend zu "lage"
// helfer startet MISC                         den laufenden Slot ausgeben: a oder b, dazu ob er als erfolgreich eingetragen ist
// helfer slot MISC a|b                        diesen Slot beim naechsten Start nehmen, wie "fastboot set_active"
// helfer schreibe GERAET MIB                  die Standardeingabe ab dieser Stelle auf ein Blockgeraet schreiben, danach alles auf den Speicher bringen
// Laeuft im Recovery von LineageOS, statisch gebunden. Dieselbe Tabelle wie werkzeuge/super-slot-b.py, die Pruefung vergleicht beide.
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <unistd.h>

#define KOPF (1 << 20)	// Anfang von super, darin alle Tabellen
#define SEKTOR 512
#define MIB 2048	// Sektoren
#define AB_ORT 2048	// bootloader_control in misc

static uint8_t roh[KOPF];

static void ende(const char *t)
{
	fprintf(stderr, "%s\n", t);
	exit(1);
}

static uint32_t r32(const uint8_t *p) { return p[0] | p[1] << 8 | p[2] << 16 | (uint32_t)p[3] << 24; }
static uint64_t r64(const uint8_t *p) { return r32(p) | (uint64_t)r32(p + 4) << 32; }
static void w16(uint8_t *p, uint16_t v) { p[0] = v; p[1] = v >> 8; }
static void w32(uint8_t *p, uint32_t v) { w16(p, v); w16(p + 2, v >> 16); }
static void w64(uint8_t *p, uint64_t v) { w32(p, v); w32(p + 4, v >> 32); }

// SHA-256 nach FIPS 180-4
static void sha256(const uint8_t *d, size_t n, uint8_t aus[32])
{
	static const uint32_t k[64] = {
		0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
		0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
		0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
		0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
		0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
		0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
		0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
		0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
	};
	uint32_t h[8] = { 0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19 };
	size_t voll = (n + 9 + 63) / 64 * 64;

	for (size_t o = 0; o < voll; o += 64) {
		uint32_t w[64], v[8];

		for (int i = 0; i < 16; i++) {
			w[i] = 0;
			for (int j = 0; j < 4; j++) {
				size_t s = o + i * 4 + j;
				uint8_t b = s < n ? d[s] : s == n ? 0x80 : s >= voll - 8 ? (uint64_t)n * 8 >> (voll - 1 - s) * 8 : 0;

				w[i] = w[i] << 8 | b;
			}
		}
#define R(x, c) ((x) >> (c) | (x) << (32 - (c)))
		for (int i = 16; i < 64; i++)
			w[i] = w[i - 16] + w[i - 7] + (R(w[i - 15], 7) ^ R(w[i - 15], 18) ^ w[i - 15] >> 3) +
			       (R(w[i - 2], 17) ^ R(w[i - 2], 19) ^ w[i - 2] >> 10);
		memcpy(v, h, sizeof(v));
		for (int i = 0; i < 64; i++) {
			uint32_t a = v[7] + (R(v[4], 6) ^ R(v[4], 11) ^ R(v[4], 25)) + ((v[4] & v[5]) ^ (~v[4] & v[6])) + k[i] + w[i];
			uint32_t b = (R(v[0], 2) ^ R(v[0], 13) ^ R(v[0], 22)) + ((v[0] & v[1]) ^ (v[0] & v[2]) ^ (v[1] & v[2]));

			memmove(v + 1, v, 28);
			v[4] += a;
			v[0] = a + b;
		}
		for (int i = 0; i < 8; i++)
			h[i] += v[i];
	}
	for (int i = 0; i < 32; i++)
		aus[i] = h[i / 4] >> (24 - i % 4 * 8);
}

static uint32_t crc32(const uint8_t *p, int n)
{
	uint32_t c = ~0u;

	while (n--) {
		c ^= *p++;
		for (int i = 0; i < 8; i++)
			c = c >> 1 ^ (c & 1 ? 0xedb88320 : 0);
	}
	return ~c;
}

// Aufbau: system/core/fs_mgr/liblp/include/liblp/metadata_format.h
static uint32_t groesste, slots;

static uint32_t ort(int slot, int kopie) { return 4096 * 3 + groesste * (slot + slots * kopie); }

static const uint8_t *pruefe_tabelle(uint32_t o)
{
	const uint8_t *h = roh + o;
	uint8_t kopf[256], s[32];
	uint32_t hn = r32(h + 8), tn = r32(h + 44);

	if (r32(h) != 0x414c5030 || hn < 128 || hn > sizeof(kopf) || tn > groesste - hn)
		return NULL;
	memcpy(kopf, h, hn);
	memset(kopf + 12, 0, 32);
	sha256(kopf, hn, s);
	if (memcmp(s, h + 12, 32))
		return NULL;
	sha256(h + hn, tn, s);
	return memcmp(s, h + 48, 32) ? NULL : h;
}

static void lies_super(int f)
{
	uint8_t geo[4096], s[32];
	uint32_t n;

	if (pread(f, roh, KOPF, 0) != KOPF)
		ende("super cannot be read");
	n = r32(roh + 4096 + 4);
	if (r32(roh + 4096) != 0x616c4467 || n < 52 || n > sizeof(geo))
		ende("super has an unknown layout");
	memcpy(geo, roh + 4096, n);
	memset(geo + 8, 0, 32);
	sha256(geo, n, s);
	if (memcmp(s, roh + 4096 + 8, 32))
		ende("super: wrong checksum of the geometry");
	groesste = r32(roh + 4096 + 40);
	slots = r32(roh + 4096 + 44);
	if (slots < 2 || slots > 4 || groesste < 4096 || (uint64_t)ort(0, 2) > KOPF)
		ende("super: the geometry does not fit");
}

struct teil { char name[32]; uint64_t bytes, sektoren, ab; };

static int plane(struct teil *t, char **v, int n, uint64_t *geraet)
{
	const uint8_t *h = pruefe_tabelle(ort(0, 0)), *tab, *p, *e;
	uint64_t belegt = 0, summe = 0, ab;
	uint32_t pn, pg, en, eg;

	if (!h)
		ende("super: the table of slot A is invalid");
	if (n < 1 || n > 8)
		ende("wrong number of partitions");
	tab = h + r32(h + 8);
	p = tab + r32(h + 80), pn = r32(h + 84), pg = r32(h + 88);
	e = tab + r32(h + 92), en = r32(h + 96), eg = r32(h + 100);
	*geraet = r64(tab + r32(h + 116) + 16) / SEKTOR;
	if (pg < 52 || eg < 24 || r32(h + 120) != 1)
		ende("super: the table of slot A has another layout");
	for (uint32_t i = 0; i < pn; i++) {
		const uint8_t *q = p + i * pg;
		int l = strnlen((const char *)q, 36);

		// Rest eines fertigen Updates. Ob wirklich keines offen ist, prueft update-binary in metadata
		if (l > 4 && !memcmp(q + l - 4, "-cow", 4))
			continue;
		// Slot B wird gerade ersetzt. Schrieb ein Update den Slot A, stehen dessen Partitionen auch in dieser Tabelle
		if (l > 2 && !memcmp(q + l - 2, "_b", 2))
			continue;
		for (uint32_t j = r32(q + 40); j < r32(q + 40) + r32(q + 44); j++) {
			const uint8_t *x = e + j * eg;

			if (j >= en)
				ende("super: the table of slot A is broken");
			if (r32(x + 8) == 0 && r64(x + 12) + r64(x) > belegt)
				belegt = r64(x + 12) + r64(x);
		}
	}
	for (int i = 0; i < n; i++) {
		char *g = strchr(v[i], '=');

		if (!g || g - v[i] > 30)
			ende("NAME=BYTES expected");
		memcpy(t[i].name, v[i], g - v[i]);
		t[i].bytes = strtoull(g + 1, NULL, 10);
		if (!t[i].bytes)
			ende("partition without a size");
		t[i].sektoren = (t[i].bytes + 4095) / 4096 * 8;
		summe += (t[i].sektoren + MIB - 1) / MIB * MIB;
	}
	if (summe > *geraet || (ab = (*geraet - summe) / MIB * MIB) < belegt)
		ende("no room in super, slot A takes too much");
	for (int i = 0; i < n; i++) {
		t[i].ab = ab;
		ab += (t[i].sektoren + MIB - 1) / MIB * MIB;
	}
	return n;
}

static void tabelle(int f, struct teil *t, int n)
{
	const uint8_t *alt = roh + ort(0, 0);
	uint8_t *m = calloc(1, groesste), *x = m + 256;
	uint32_t pl = n * 52, el = n * 24, l = pl + el + 2 * 48 + 64;

	if (!m || 256 + l > groesste)
		ende("the table is too large");
	for (int i = 0; i < n; i++) {
		uint8_t *p = x + i * 52, *e = x + pl + i * 24;

		snprintf((char *)p, 36, "%.31s_b", t[i].name);
		w32(p + 36, 1); w32(p + 40, i); w32(p + 44, 1); w32(p + 48, 1);
		w64(e, t[i].sektoren); w64(e + 12, t[i].ab);
	}
	strcpy((char *)x + pl + el, "default");
	strcpy((char *)x + pl + el + 48, "yunluo_mainline_b");
	memcpy(x + pl + el + 96, alt + r32(alt + 8) + r32(alt + 116), 64);
	w32(m, 0x414c5030); w16(m + 4, 10); w16(m + 6, 2); w32(m + 8, 256); w32(m + 44, l);
	sha256(x, l, m + 48);
	w32(m + 80, 0); w32(m + 84, n); w32(m + 88, 52);
	w32(m + 92, pl); w32(m + 96, n); w32(m + 100, 24);
	w32(m + 104, pl + el); w32(m + 108, 2); w32(m + 112, 48);
	w32(m + 116, pl + el + 96); w32(m + 120, 1); w32(m + 124, 64);
	uint8_t s[32];
	sha256(m, 256, s);
	memcpy(m + 12, s, 32);
	for (int k = 1; k >= 0; k--) {	// zuerst die Kopie
		if (pwrite(f, m, groesste, ort(1, k)) != groesste || fsync(f))
			ende("super: write error in the table");
	}
	lies_super(f);
	if (!pruefe_tabelle(ort(1, 0)) || memcmp(roh + ort(1, 0), roh + ort(1, 1), groesste) || memcmp(roh + ort(1, 0), m, groesste))
		ende("super: the table is wrong after writing");
	free(m);
}

static void lies_ab(int f, uint8_t b[32])
{
	if (pread(f, b, 32, AB_ORT) != 32)
		ende("misc cannot be read");
	if (memcmp(b + 4, "BCAB", 4) || b[8] != 1 || (b[9] & 7) != 2 || r32(b + 28) != crc32(b, 28))
		ende("misc: the entry of the slots is unknown");
}

// dd im Recovery kennt kein iflag=fullblock und nimmt aus einer Pipe halbe Bloecke
static int schreibe(int f, off_t o)
{
	static uint8_t p[4 << 20];
	size_t n = 0;
	ssize_t l;

	do {
		l = read(0, p + n, sizeof(p) - n);
		if (l < 0)
			ende("read error");
		n += l;
		if (n == sizeof(p) || (!l && n)) {
			if (pwrite(f, p, n, o) != (ssize_t)n)
				ende("write error");
			o += n;
			n = 0;
		}
	} while (l);
	// Der Vergleich danach soll vom Speicher lesen, nicht aus dem RAM
	if (fsync(f) || posix_fadvise(f, 0, 0, POSIX_FADV_DONTNEED))
		ende("write error at the end");
	return 0;
}

int main(int argc, char **argv)
{
	int f, schreiben = argc > 2 && (!strcmp(argv[1], "tabelle") || !strcmp(argv[1], "slot") || !strcmp(argv[1], "schreibe"));
	struct teil t[8] = { 0 };
	uint64_t geraet;
	uint8_t b[32];

	if (argc < 3)
		ende("wrong usage");
	f = open(argv[2], (schreiben ? O_RDWR : O_RDONLY) | O_CLOEXEC);
	if (f < 0)
		ende("a partition cannot be opened");
	if (!strcmp(argv[1], "lage") || !strcmp(argv[1], "tabelle")) {
		lies_super(f);
		int n = plane(t, argv + 3, argc - 3, &geraet);

		if (schreiben)
			tabelle(f, t, n);
		for (int i = 0; i < n; i++)
			printf("%s %llu %llu\n", t[i].name, (unsigned long long)t[i].ab / MIB, (unsigned long long)t[i].bytes);
		return 0;
	}
	if (!strcmp(argv[1], "schreibe"))
		return schreibe(f, argc > 3 ? strtoll(argv[3], NULL, 10) << 20 : 0);
	lies_ab(f, b);
	if (!strcmp(argv[1], "startet")) {
		int s = (b[14] & 15) > (b[12] & 15);

		printf("%c %s\n", "ab"[s], b[12 + 2 * s] & 0x80 ? "erfolgreich" : "offen");
		return 0;
	}
	if (strcmp(argv[1], "slot") || argc != 4 || (strcmp(argv[3], "a") && strcmp(argv[3], "b")))
		ende("wrong usage");
	// Je Slot zwei Bytes: Vorrang 4 Bit, Versuche 3 Bit, erfolgreich 1 Bit, dm-verity kaputt 1 Bit.
	// Der Bootloader traegt den gewaehlten Slot mit Vorrang 7 und 6 Versuchen ein, der andere rutscht auf 6
	int s = *argv[3] == 'b', w = 12 + 2 * s, o = 14 - 2 * s;

	b[w] = 0x67; b[w + 1] &= ~1;
	if ((b[o] & 15) > 6)
		b[o] = (b[o] & 0xf0) | 6;
	w32(b + 28, crc32(b, 28));
	uint8_t c[32];
	if (pwrite(f, b, 32, AB_ORT) != 32 || fsync(f))
		ende("misc: write error");
	lies_ab(f, c);
	return memcmp(b, c, 32) != 0;
}
