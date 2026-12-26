// SPDX-License-Identifier: GPL-2.0-only
// slotgut PARTITION: nach einem fertigen Start den Zaehler der Fehlstarts (vorlauf) in misc zuruecksetzen. Laeuft als Dienst von
// Android in der Domaene des Bootcontrol-HAL. Den Slot selbst traegt Androids vold ueber diesen HAL als erfolgreich ein.
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

#define ZAEHLER (1 << 20)	// "yunluo N", siehe vorlauf

static int melde(int rueckgabe, const char *text)
{
	int k = open("/dev/kmsg", O_WRONLY | O_CLOEXEC);

	dprintf(k < 0 ? 1 : k, "slotgut: %s\n", text);
	return rueckgabe;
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
	return zaehler(f);
}
