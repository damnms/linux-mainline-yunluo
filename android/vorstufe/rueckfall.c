// SPDX-License-Identifier: GPL-2.0-only
// rueckfall pruefe|wechsle MISC SLOT: Hat ein Update das laufende System (SLOT: _a oder _b) neu geschrieben, und es ist noch nie
// fertig gestartet? "pruefe" endet mit 0, wenn das so ist und der andere Slot ein System hat, das schon einmal fertig war.
// "wechsle" prueft dasselbe und nimmt den laufenden Slot dann aus der Wahl: Der Bootloader startet wieder den anderen.
// Laeuft in vorlauf. Der Eintrag ist Androids bootloader_control in misc (bootloader_message.h), geschrieben werden nur diese 32 Bytes,
// und nur, wenn Kennung, Version und Pruefsumme stimmen. Als erfolgreich traegt den Slot der Bootcontrol-HAL ein, wenn Android fertig ist.
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

#define ORT 2048
#define GUT 0x80	// je Slot zwei Bytes, im ersten: Vorrang 4 Bit, Versuche 3 Bit, erfolgreich 1 Bit

static uint32_t crc(const uint8_t *p, int n)
{
	uint32_t c = ~0u;

	while (n--) {
		c ^= *p++;
		for (int i = 0; i < 8; i++)
			c = c >> 1 ^ (c & 1 ? 0xedb88320 : 0);
	}
	return ~c;
}

static int ende(int rueckgabe, const char *text)
{
	dprintf(1, "%s\n", text);
	return rueckgabe;
}

int main(int argc, char **argv)
{
	uint8_t b[32], c[32], *hier, *dort;
	int f, wechsle = argc == 4 && !strcmp(argv[1], "wechsle");
	uint32_t s;

	if (argc != 4 || (!wechsle && strcmp(argv[1], "pruefe")) || (strcmp(argv[3], "_a") && strcmp(argv[3], "_b")))
		return ende(2, "falscher Aufruf");
	f = open(argv[2], (wechsle ? O_RDWR | O_SYNC : O_RDONLY) | O_CLOEXEC);
	if (f < 0 || pread(f, b, sizeof(b), ORT) != sizeof(b))
		return ende(2, "misc nicht lesbar");
	memcpy(&s, b + 28, 4);
	if (memcmp(b + 4, "BCAB", 4) || b[8] != 1 || (b[9] & 7) != 2 || s != crc(b, 28))
		return ende(2, "Eintrag der Slots unbekannt");
	hier = b + (argv[3][1] == 'a' ? 12 : 14);
	dort = b + (argv[3][1] == 'a' ? 14 : 12);
	if (*hier & GUT)
		return ende(1, "dieser Slot war schon einmal fertig");
	if (!(*dort & GUT) || !(*dort & 0x70) || !(*dort & 0x0f))
		return ende(1, "der andere Slot hat kein fertiges System");
	if (!wechsle)
		return 0;
	*hier = 0;
	s = crc(b, 28);
	memcpy(b + 28, &s, 4);
	if (pwrite(f, b, sizeof(b), ORT) != sizeof(b) || fsync(f) ||
	    pread(f, c, sizeof(c), ORT) != sizeof(c) || memcmp(b, c, sizeof(b)))
		return ende(2, "Schreibfehler in misc");
	return 0;
}
