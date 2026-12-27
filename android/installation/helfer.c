// SPDX-License-Identifier: GPL-2.0-only
// helfer startet MISC         den laufenden Slot ausgeben: a oder b, dazu ob er als erfolgreich eingetragen ist
// helfer stelle ZIP DATEI     wo die unverpackte DATEI im ZIP beginnt, in Bytes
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

int main(int argc, char **argv)
{
	uint8_t b[32];
	int f, s;

	if (argc < 3 || (f = open(argv[2], O_RDONLY | O_CLOEXEC)) < 0)
		ende("the ZIP or a partition cannot be opened");
	if (!strcmp(argv[1], "stelle") && argc == 4) {
		printf("%u\n", stelle(f, argv[3]));
		return 0;
	}
	if (strcmp(argv[1], "startet"))
		ende("wrong usage");
	// Je Slot zwei Bytes: Vorrang 4 Bit, Versuche 3 Bit, erfolgreich 1 Bit, dm-verity kaputt 1 Bit
	lies_ab(f, b);
	s = (b[14] & 15) > (b[12] & 15);
	printf("%c %s\n", "ab"[s], b[12 + 2 * s] & 0x80 ? "erfolgreich" : "offen");
	return 0;
}
