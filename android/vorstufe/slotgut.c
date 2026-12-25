// SPDX-License-Identifier: GPL-2.0-only
// slotgut PARTITION: nach einem fertigen Start in misc Slot B als erfolgreich eintragen, wie MarkBootSuccessful() in Androids
// libboot_control, und den Zaehler der Fehlstarts (vorlauf) zuruecksetzen. Laeuft als Dienst von Android in der Domaene des
// Bootcontrol-HAL. Ohne den Eintrag zaehlt der Bootloader jeden Start herunter und wechselt nach dem siebten auf Slot A.
// Schreibt den Eintrag nur, wenn Kennung, Version und Pruefsumme stimmen, und nur diese 32 Bytes. Meldet Aenderungen und Fehler.
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

#define ORT 2048	// bootloader_control in misc
#define ZAEHLER (1 << 20)	// "yunluo N", siehe vorlauf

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

static int melde(int rueckgabe, const char *text)
{
	int k = open("/dev/kmsg", O_WRONLY | O_CLOEXEC);

	dprintf(k < 0 ? 1 : k, "slotgut: %s\n", text);
	return rueckgabe;
}

static int slot(int f)
{
	uint8_t b[32], neu[32];
	uint32_t s;
	char t[64];

	if (pread(f, b, sizeof(b), ORT) != sizeof(b))
		return melde(1, "misc nicht lesbar");
	memcpy(&s, b + 28, 4);
	if (memcmp(b + 4, "BCAB", 4) || b[8] != 1 || (b[9] & 7) != 2 || s != crc(b, 28))
		return melde(1, "Eintrag unbekannt, nichts geschrieben");
	// Je Slot ein Byte: Vorrang 4 Bit, Versuche 3 Bit, erfolgreich 1 Bit. Slot B steht an Stelle 14
	memcpy(neu, b, sizeof(b));
	neu[14] = (b[14] & 0x0f) | 1 << 4 | 1 << 7;
	if (neu[14] == b[14])
		return 0;
	s = crc(neu, 28);
	memcpy(neu + 28, &s, 4);
	if (pwrite(f, neu, sizeof(neu), ORT) != sizeof(neu) || fsync(f))
		return melde(1, "Schreibfehler");
	snprintf(t, sizeof(t), "Slot B erfolgreich, vorher %02x, jetzt %02x", b[14], neu[14]);
	return melde(0, t);
}

static int zaehler(int f)
{
	static const char null[] = "yunluo 0\n";
	char b[sizeof(null)] = "";

	// Ohne die Kennung hat vorlauf hier nie gezaehlt
	if (pread(f, b, sizeof(b) - 1, ZAEHLER) != sizeof(b) - 1)
		return melde(1, "Zaehler der Fehlstarts nicht lesbar");
	if (memcmp(b, null, 7) || !strcmp(b, null))
		return 0;
	if (pwrite(f, null, sizeof(null), ZAEHLER) != sizeof(null) || fsync(f))
		return melde(1, "Zaehler der Fehlstarts nicht geschrieben");
	return 0;
}

int main(int argc, char **argv)
{
	int f = argc > 1 ? open(argv[1], O_RDWR | O_CLOEXEC) : -1;

	if (f < 0)
		return melde(1, "misc nicht zu oeffnen");
	// Beides versuchen, auch wenn das erste scheitert
	return slot(f) | zaehler(f);
}
