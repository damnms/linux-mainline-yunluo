// SPDX-License-Identifier: GPL-2.0-only
// kmsglog ZIEL [weiter|datei]: /dev/kmsg fortlaufend auf ZIEL schreiben, jede Meldung sofort auf dem Speicher.
// Sonst fehlen bei einem Neustart gerade die letzten Zeilen. Zeilenformat wie /dev/kmsg.
// Hinter der letzten Meldung stehen Nullen: dort endet das Log, dahinter liegt altes.
// Partition der Karte: 7 Plaetze zu je 8 MiB, der Zaehler steht bei 56 MiB. Mit "datei" (Dienst yunluo-kernellog, wenn keine Karte
// steckt): 4 Plaetze zu je 2 MiB, Zaehler bei 8 MiB. Jeder Start nimmt den naechsten Platz, ein voller Platz ebenso.
// Sobald "wechsel" nach dem Laden der SELinux-Regeln die Datei beschriftet hat, startet es sich mit "weiter" neu und kommt so aus der Domaene kernel
// in die eigene. Es schreibt dann denselben Platz noch einmal von vorn, der Kernel hat da noch alle Meldungen.
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/xattr.h>
#include <unistd.h>

static int wechselbar(void)
{
	char b[64] = "";

	return getxattr("/bin/kmsglog", "security.selinux", b, sizeof(b) - 1) > 0 && strstr(b, ":yunluo_rettung_exec:");
}

static void zaehler(int p, off_t ort, unsigned long n)
{
	char z[512] = "";

	snprintf(z, sizeof(z), "%lu\n", n);
	pwrite(p, z, sizeof(z), ort);
}

int main(int argc, char **argv)
{
	static char puf[65536 + 512];
	int weiter = argc > 2 && !strcmp(argv[2], "weiter"), datei = argc > 2 && !strcmp(argv[2], "datei");
	int k = open("/dev/kmsg", O_RDONLY | O_NONBLOCK | O_CLOEXEC);
	int p = argc > 1 ? open(argv[1], O_RDWR | O_DSYNC | O_CLOEXEC | (datei ? O_CREAT : 0), 0600) : -1;
	const off_t platz = (datei ? 2 : 8) << 20;
	const unsigned int plaetze = datei ? 4 : 7;
	struct pollfd w = { .fd = k, .events = POLLIN };
	size_t n = 0;
	off_t o, ende;
	char z[32] = "";
	unsigned long start;

	if (k < 0 || p < 0)
		return 1;
	pread(p, z, sizeof(z) - 1, plaetze * platz);
	start = strtoul(z, NULL, 10) + !weiter;
	if (!weiter)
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
		if (!weiter && !datei && wechselbar())
			execl("/bin/kmsglog", "kmsglog", argv[1], "weiter", NULL);
		if (n && o >= ende) {
			zaehler(p, plaetze * platz, ++start);
			o = start % plaetze * platz;
			ende = o + platz - sizeof(puf);
		}
		if (n) {
			memset(puf + n, 0, 512);
			if (pwrite(p, puf, n + 512, o) != (ssize_t)(n + 512)) {
				if (weiter || datei)
					return 2;
				usleep(20000);	// eben kamen die Regeln: gleich in die eigene Domaene
				continue;
			}
			o += n;
		}
		n = 0;
		if (r < 0)
			poll(&w, 1, weiter || datei ? -1 : 50);
	}
}
