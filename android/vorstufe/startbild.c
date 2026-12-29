// SPDX-License-Identifier: GPL-2.0-only
// startbild recovery|magisk|ramdisk GERAET: das Startbild (boot, Kopf Version 4) lesen. Der Kernel bringt seine Ramdisk selbst mit und
// benutzt die des Startbilds nicht. Magisk aendert aber genau diese, deshalb holt die Vorstufe sie von hier.
// "recovery" nennt den Block (4096 Bytes), an dem das Recovery steht: im Bereich der Signatur, denn den kopiert Magisk beim Umbau mit.
// "magisk" endet mit 0, wenn die Ramdisk von Magisk stammt. "ramdisk" schreibt sie ausgepackt (cpio) nach stdout.
// Magisk packt mit LZ4 (altes Format: Kennung, dann je Block Laenge und Daten). Alles andere gilt als unveraendert.
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define SEITE 4096u
#define TEIL (64u << 20)	// so gross ist die Partition
#define BLOCK (8u << 20)	// so viel steckt hoechstens in einem Block von LZ4
#define RAMDISK (32u << 20)	// ausgepackt, mehr nimmt niemand hier

static uint32_t zahl(const uint8_t *p)
{
	return p[0] | p[1] << 8 | p[2] << 16 | (uint32_t)p[3] << 24;
}

static uint32_t rund(uint32_t n)
{
	return (n + SEITE - 1) & ~(SEITE - 1);
}

static int lies(int f, uint8_t *z, size_t n, off_t ort)
{
	for (ssize_t r; n; z += r, n -= r, ort += r)
		if ((r = pread(f, z, n, ort)) <= 0)
			return -1;
	return 0;
}

// Laengen ab 15 gehen in weiteren Bytes weiter, bis eines nicht 255 ist
static int laenge(const uint8_t **q, const uint8_t *qe, size_t *n)
{
	uint8_t b;

	if (*n != 15)
		return 0;
	do {
		if (*q == qe || *n > RAMDISK)
			return -1;
		b = *(*q)++;
		*n += b;
	} while (b == 255);
	return 0;
}

// Ein Block LZ4. Jeder steht fuer sich, Verweise reichen nicht in den davor
static ssize_t entpacke(const uint8_t *q, size_t qn, uint8_t *z, size_t zn)
{
	const uint8_t *qe = q + qn;
	uint8_t *p = z, *ze = z + zn;

	while (q < qe) {
		uint8_t marke = *q++;
		size_t n = marke >> 4, weit;

		if (laenge(&q, qe, &n) || n > (size_t)(qe - q) || n > (size_t)(ze - p))
			return -1;
		memcpy(p, q, n);
		p += n;
		q += n;
		if (q == qe)
			return p - z;	// der letzte Teil hat keinen Verweis
		if (qe - q < 2)
			return -1;
		weit = q[0] | q[1] << 8;
		q += 2;
		n = marke & 15;
		if (laenge(&q, qe, &n) || !weit || weit > (size_t)(p - z))
			return -1;
		n += 4;
		if (n > (size_t)(ze - p))
			return -1;
		for (; n; n--, p++)	// Quelle und Ziel duerfen sich ueberlappen
			*p = p[-(ssize_t)weit];
	}
	return -1;
}

// Steht der Name in der Ramdisk? Eintraege im Format newc: 110 Zeichen Kopf, Name, Inhalt, beides auf 4 Bytes aufgefuellt
static int enthaelt(const uint8_t *r, size_t n, const char *name)
{
	size_t o = 0;

	while (n - o >= 110 && !memcmp(r + o, "070701", 6)) {
		char a[9] = "", b[9] = "";
		size_t inhalt, lang;

		memcpy(a, r + o + 54, 8);
		memcpy(b, r + o + 94, 8);
		inhalt = strtoul(a, NULL, 16);
		lang = strtoul(b, NULL, 16);
		o += 110;
		if (!lang || lang > n - o || r[o + lang - 1])
			return 0;
		if (!strcmp((const char *)r + o, name))
			return 1;
		o = (o + lang + 3) & ~3ul;
		if (o > n || inhalt > n - o)
			return 0;
		o = (o + inhalt + 3) & ~3ul;
		if (o > n)
			return 0;
	}
	return 0;
}

int main(int argc, char **argv)
{
	uint32_t kern, gepackt, sig, ort, o = 4;
	uint8_t k[SEITE], *q, *z;
	size_t n = 0;
	int f;

	if (argc != 3 || (strcmp(argv[1], "recovery") && strcmp(argv[1], "magisk") && strcmp(argv[1], "ramdisk")))
		return 2;
	f = open(argv[2], O_RDONLY | O_CLOEXEC);
	if (f < 0 || lies(f, k, sizeof(k), 0) || memcmp(k, "ANDROID!", 8) || zahl(k + 40) != 4)
		return 1;
	kern = zahl(k + 8);
	gepackt = zahl(k + 12);
	sig = zahl(k + 1580);
	if (kern > TEIL || gepackt > TEIL || sig > TEIL || SEITE + rund(kern) + rund(gepackt) + rund(sig) > TEIL)
		return 1;
	ort = SEITE + rund(kern);

	if (!strcmp(argv[1], "recovery")) {
		if (sig <= SEITE)
			return 1;
		return printf("%u\n", (ort + rund(gepackt)) / SEITE) < 0;
	}

	if (gepackt < 8)
		return 1;
	q = malloc(gepackt);
	z = malloc(RAMDISK);
	if (!q || !z || lies(f, q, gepackt, ort) || zahl(q) != 0x184c2102)
		return 1;
	while (gepackt - o >= 4) {
		uint32_t m = zahl(q + o);
		ssize_t r;

		o += 4;
		if (!m || m > gepackt - o)
			return 1;
		r = entpacke(q + o, m, z + n, RAMDISK - n < BLOCK ? RAMDISK - n : BLOCK);
		if (r < 0)
			return 1;
		n += r;
		o += m;
	}
	if (!enthaelt(z, n, ".backup/.magisk") || !enthaelt(z, n, "init"))
		return 1;
	if (!strcmp(argv[1], "ramdisk"))
		for (size_t s = 0; s < n;) {
			ssize_t r = write(1, z + s, n - s);

			if (r <= 0)
				return 1;
			s += r;
		}
	return 0;
}
