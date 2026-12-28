// SPDX-License-Identifier: GPL-2.0-only
// helfer startet MISC         den laufenden Slot ausgeben: a oder b, dazu ob er als erfolgreich eingetragen ist
// helfer stelle ZIP DATEI     wo die unverpackte DATEI im ZIP beginnt, in Bytes
// helfer platz SUPER SLOT     wie viele Bytes in super fuer SLOT (_a, _b) da sind, wenn alles andere bleibt
// helfer leeren SUPER SLOT    das System von SLOT austragen, sein Platz ist danach frei
// Laeuft im Recovery von LineageOS, statisch gebunden.
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define AB_ORT 2048	// bootloader_control in misc

static void ende(const char *t)
{
	fprintf(stderr, "%s\n", t);
	exit(1);
}

static uint16_t r16(const uint8_t *p) { return p[0] | p[1] << 8; }
static uint32_t r32(const uint8_t *p) { return r16(p) | (uint32_t)r16(p + 2) << 16; }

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

static void lies_ab(int f, uint8_t b[32])
{
	if (pread(f, b, 32, AB_ORT) != 32)
		ende("misc cannot be read");
	if (memcmp(b + 4, "BCAB", 4) || b[8] != 1 || (b[9] & 7) != 2 || r32(b + 28) != crc32(b, 28))
		ende("misc: the entry of the slots is unknown");
}

static void lies(int f, void *p, size_t n, off_t o)
{
	if (pread(f, p, n, o) != (ssize_t)n)
		ende("the ZIP cannot be read");
}

// Die Unterschrift des Recovery steht im Kommentar am Ende, darum das Verzeichnis von hinten suchen
static uint32_t stelle(int f, const char *name)
{
	static uint8_t e[65557];
	off_t gross = lseek(f, 0, SEEK_END);
	size_t n = gross < (off_t)sizeof(e) ? gross : (off_t)sizeof(e), l = strlen(name);
	uint8_t *v, *p, *k = NULL, z[30];

	lies(f, e, n, gross - n);
	for (size_t i = n; i-- >= 22 + 1;)
		if (i + 22 <= n && r32(e + i) == 0x06054b50 && i + 22 + r16(e + i + 20) == n) {
			k = e + i;
			break;
		}
	if (!k)
		ende("the ZIP has no directory");
	n = r32(k + 12);
	if (n > 1 << 20 || !(v = malloc(n)))
		ende("the directory of the ZIP is too large");
	lies(f, v, n, r32(k + 16));
	for (p = v; p + 46 <= v + n && r32(p) == 0x02014b50; p += 46 + r16(p + 28) + r16(p + 30) + r16(p + 32)) {
		if (r16(p + 28) != l || p + 46 + l > v + n || memcmp(p + 46, name, l))
			continue;
		if (r16(p + 10))
			ende("the system in the ZIP is compressed");
		lies(f, z, sizeof(z), r32(p + 42));
		if (r32(z) != 0x04034b50)
			break;
		return r32(p + 42) + 30 + r16(z + 26) + r16(z + 28);
	}
	ende("the ZIP holds no system");
	return 0;
}

/* Tabelle der Partitionen in super, system/core/fs_mgr/liblp: Geometrie zweimal, je Slot eine Tabelle, dahinter alle noch einmal */
#define LP_GEOMETRIE 4096
#define LP_TABELLEN (4096 + 2 * 4096)

struct lp {
	uint8_t *k;		// Kopf und Tabellen
	uint32_t max, slots, kopf, tab, nr;
};

static uint64_t r64(const uint8_t *p) { return r32(p) | (uint64_t)r32(p + 4) << 32; }

static void sha256(const uint8_t *p, size_t n, uint8_t aus[32])
{
	static const uint32_t K[64] = {
		0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
		0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
		0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
		0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
		0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
		0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
		0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
		0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2 };
	uint32_t h[8] = { 0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19 };
	size_t voll = (n + 9 + 63) / 64;

#define ROT(x, y) ((x) >> (y) | (x) << (32 - (y)))
	for (size_t i = 0; i < voll; i++) {
		uint8_t b[64] = { 0 };
		uint32_t w[64], v[8], x, y;
		size_t ab = i * 64;

		if (ab < n)
			memcpy(b, p + ab, n - ab < 64 ? n - ab : 64);
		if (n >= ab && n - ab < 64)
			b[n - ab] = 0x80;
		if (i == voll - 1)
			for (int j = 0; j < 8; j++)
				b[63 - j] = (uint64_t)n * 8 >> 8 * j;
		for (int j = 0; j < 16; j++)
			w[j] = (uint32_t)b[4 * j] << 24 | b[4 * j + 1] << 16 | b[4 * j + 2] << 8 | b[4 * j + 3];
		for (int j = 16; j < 64; j++)
			w[j] = w[j - 16] + (ROT(w[j - 15], 7) ^ ROT(w[j - 15], 18) ^ w[j - 15] >> 3) +
			       w[j - 7] + (ROT(w[j - 2], 17) ^ ROT(w[j - 2], 19) ^ w[j - 2] >> 10);
		memcpy(v, h, sizeof(v));
		for (int j = 0; j < 64; j++) {
			x = v[7] + (ROT(v[4], 6) ^ ROT(v[4], 11) ^ ROT(v[4], 25)) + ((v[4] & v[5]) ^ (~v[4] & v[6])) + K[j] + w[j];
			y = (ROT(v[0], 2) ^ ROT(v[0], 13) ^ ROT(v[0], 22)) + ((v[0] & v[1]) ^ (v[0] & v[2]) ^ (v[1] & v[2]));
			memmove(v + 1, v, 7 * sizeof(*v));
			v[4] += x;
			v[0] = x + y;
		}
		for (int j = 0; j < 8; j++)
			h[j] += v[j];
	}
	for (int j = 0; j < 32; j++)
		aus[j] = h[j / 4] >> (24 - 8 * (j % 4));
}

// Pruefsumme eines Abschnitts, in dem sie selbst als 0 gilt
static void summe(const uint8_t *p, size_t n, size_t ort, uint8_t aus[32])
{
	uint8_t *q = malloc(n);

	if (!q)
		ende("there is not enough memory");
	memcpy(q, p, n);
	memset(q + ort, 0, 32);
	sha256(q, n, aus);
	free(q);
}

static int lp_gut(const struct lp *t)
{
	uint8_t s[32];
	uint32_t a, n;

	if (r32(t->k) != 0x414c5030 || r16(t->k + 4) != 10 || t->kopf < 128 || t->kopf > 4096 ||
	    t->tab > t->max - t->kopf)
		return 0;
	summe(t->k, t->kopf, 12, s);
	if (memcmp(s, t->k + 12, 32))
		return 0;
	sha256(t->k + t->kopf, t->tab, s);
	if (memcmp(s, t->k + 48, 32))
		return 0;
	// Partitionen, Bereiche, Gruppen, Laufwerke: Ort, Anzahl, Groesse je Eintrag
	for (int i = 0; i < 4; i++) {
		static const uint32_t g[4] = { 52, 24, 48, 64 };

		a = r32(t->k + 80 + 12 * i);
		n = r32(t->k + 84 + 12 * i);
		if (r32(t->k + 88 + 12 * i) != g[i] || a > t->tab || n > (t->tab - a) / g[i])
			return 0;
	}
	return r32(t->k + 120) == 1;	// ein Laufwerk
}

static off_t lp_ort(const struct lp *t, int zweite)
{
	return LP_TABELLEN + (off_t)t->max * (t->nr + (zweite ? t->slots : 0));
}

static void lp_lies(int f, const char *slot, struct lp *t)
{
	uint8_t g[52], s[32];
	int i;

	for (i = 0; i < 2; i++) {
		if (pread(f, g, 52, LP_GEOMETRIE * (i + 1)) != 52 || r32(g) != 0x616c4467 || r32(g + 4) != 52)
			continue;
		summe(g, 52, 8, s);
		if (!memcmp(s, g + 8, 32))
			break;
	}
	t->max = r32(g + 40);
	t->slots = r32(g + 44);
	t->nr = slot[1] - 'a';
	if (i == 2 || t->max < 4096 || t->max > 1 << 20 || t->slots < 2 || t->slots > 8 || !(t->k = malloc(t->max)))
		ende("super: the table of the partitions is unknown");
	for (i = 0; i < 2; i++) {
		if (pread(f, t->k, t->max, lp_ort(t, i)) != (ssize_t)t->max)
			continue;
		t->kopf = r32(t->k + 8);
		t->tab = r32(t->k + 44);
		if (lp_gut(t))
			return;
	}
	ende("super: the table of the partitions is damaged");
}

static int gehoert(const uint8_t *name, const char *slot)
{
	size_t l = strnlen((const char *)name, 36);

	return l > 2 && !memcmp(name + l - 2, slot, 2);
}

// Die Tabelle des anderen Slots gilt fuer das Schreiben von SLOT: update_engine nimmt sie als Vorlage und ersetzt darin nur SLOT
static uint64_t platz(int f, const char *slot)
{
	struct lp t;
	const uint8_t *p, *e, *d;
	uint64_t frei;

	lp_lies(f, slot[1] == 'a' ? "_b" : "_a", &t);
	d = t.k + t.kopf + r32(t.k + 116);
	frei = r64(d + 16) - r64(d) * 512;
	for (uint32_t i = 0; i < r32(t.k + 84); i++) {
		p = t.k + t.kopf + r32(t.k + 80) + 52 * i;
		for (uint32_t j = 0; !gehoert(p, slot) && j < r32(p + 44); j++) {
			if (r32(p + 40) + j >= r32(t.k + 96))
				ende("super: the table of the partitions is damaged");
			e = t.k + t.kopf + r32(t.k + 92) + 24 * (r32(p + 40) + j);
			if (r32(e + 8))		// nimmt keinen Platz ein
				continue;
			if (r64(e) * 512 > frei)
				return 0;
			frei -= r64(e) * 512;
		}
	}
	return frei;
}

static void leeren(int f, const char *slot)
{
	struct lp t;
	uint8_t *p, *q;

	lp_lies(f, slot, &t);
	for (uint32_t i = 0; i < r32(t.k + 84); i++) {
		p = t.k + t.kopf + r32(t.k + 80) + 52 * i;
		if (gehoert(p, slot))
			memset(p + 40, 0, 8);
	}
	sha256(t.k + t.kopf, t.tab, t.k + 48);
	summe(t.k, t.kopf, 12, t.k + 12);
	// Zuerst die zweite: Faellt dazwischen der Strom aus, gilt noch die alte erste
	for (int i = 1; i >= 0; i--)
		if (pwrite(f, t.k, t.max, lp_ort(&t, i)) != (ssize_t)t.max || fsync(f))
			ende("super cannot be written");
	if (!(q = malloc(t.max)))
		ende("there is not enough memory");
	for (int i = 0; i < 2; i++)
		if (pread(f, q, t.max, lp_ort(&t, i)) != (ssize_t)t.max || memcmp(q, t.k, t.max))
			ende("super was not written correctly");
}

int main(int argc, char **argv)
{
	uint8_t b[32];
	int f, s;

	if (argc < 3 || (f = open(argv[2], (strcmp(argv[1], "leeren") ? O_RDONLY : O_RDWR) | O_CLOEXEC)) < 0)
		ende("the ZIP or a partition cannot be opened");
	if (!strcmp(argv[1], "stelle") && argc == 4) {
		printf("%u\n", stelle(f, argv[3]));
		return 0;
	}
	if (argc == 4 && (!strcmp(argv[3], "_a") || !strcmp(argv[3], "_b"))) {
		if (!strcmp(argv[1], "platz")) {
			printf("%llu\n", (unsigned long long)platz(f, argv[3]));
			return 0;
		}
		if (!strcmp(argv[1], "leeren")) {
			leeren(f, argv[3]);
			return 0;
		}
	}
	if (strcmp(argv[1], "startet"))
		ende("wrong usage");
	// Je Slot zwei Bytes: Vorrang 4 Bit, Versuche 3 Bit, erfolgreich 1 Bit, dm-verity kaputt 1 Bit
	lies_ab(f, b);
	s = (b[14] & 15) > (b[12] & 15);
	printf("%c %s\n", "ab"[s], b[12 + 2 * s] & 0x80 ? "erfolgreich" : "offen");
	return 0;
}
