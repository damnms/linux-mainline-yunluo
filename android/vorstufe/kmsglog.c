// SPDX-License-Identifier: GPL-2.0-only
// kmsglog DATEI: /dev/kmsg fortlaufend in DATEI schreiben, jede Meldung sofort auf dem Speicher (Dienst yunluo-kernellog).
// Sonst fehlen bei einem Neustart gerade die letzten Zeilen. Zeilenformat wie /dev/kmsg.
// Hinter der letzten Meldung stehen Nullen: dort endet das Log, dahinter liegt altes.
// 4 Plaetze zu je 2 MiB, der Zaehler steht bei 8 MiB. Jeder Start nimmt den naechsten Platz, ein voller Platz ebenso.
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static void zaehler(int p, off_t ort, unsigned long n)
{
	char z[512] = "";

	snprintf(z, sizeof(z), "%lu\n", n);
	pwrite(p, z, sizeof(z), ort);
}

int main(int argc, char **argv)
{
	static char puf[65536 + 512];
	int k = open("/dev/kmsg", O_RDONLY | O_NONBLOCK | O_CLOEXEC);
	int p = argc > 1 ? open(argv[1], O_RDWR | O_DSYNC | O_CLOEXEC | O_CREAT, 0600) : -1;
	const off_t platz = 2 << 20;
	const unsigned int plaetze = 4;
	struct pollfd w = { .fd = k, .events = POLLIN };
	size_t n = 0;
	off_t o, ende;
	char z[32] = "";
	unsigned long start;

	if (k < 0 || p < 0)
		return 1;
	pread(p, z, sizeof(z) - 1, plaetze * platz);
	start = strtoul(z, NULL, 10) + 1;
	zaehler(p, plaetze * platz, start);
	o = start % plaetze * platz;
	ende = o + platz - sizeof(puf);
	for (;;) {
		ssize_t r = n + 8192 <= sizeof(puf) - 512 ? read(k, puf + n, 8192) : 0;

		if (r > 0) {
			n += r;
			continue;
		}
		if (r < 0 && errno == EPIPE)	// Meldungen ueberschrieben, ab der aeltesten weiter
			continue;
		if (n && o >= ende) {
			zaehler(p, plaetze * platz, ++start);
			o = start % plaetze * platz;
			ende = o + platz - sizeof(puf);
		}
		if (n) {
			memset(puf + n, 0, 512);
			if (pwrite(p, puf, n + 512, o) != (ssize_t)(n + 512))
				return 2;
			o += n;
		}
		n = 0;
		if (r < 0)
			poll(&w, 1, -1);
	}
}
