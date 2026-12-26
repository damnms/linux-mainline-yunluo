// SPDX-License-Identifier: GPL-2.0-only
// wechsel: warten, bis Androids init die SELinux-Regeln geladen hat, die Dateien der Vorstufe beschriften und
// /bin/rettung starten. Damit wechselt sie aus der Domaene kernel nach yunluo_rettung (sepolicy/private/misctrl.te).
// Ohne Regeln haengt Androids erste Stufe, dann kommen Konsole und Watchdog nach 60 s trotzdem.
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/xattr.h>
#include <unistd.h>

// Programme zuletzt: kmsglog startet sich neu, sobald es darf, und oeffnet dann die Geraete
static const char *const typ[][2] = {
	{ "/dev/null", "null_device" }, { "/dev/kmsg", "kmsg_device" }, { "/dev/watchdog0", "watchdog_device" },
	{ "/dev/ttyGS0", "yunluo_rettung_device" },
	{ "/dev/kernellog", "yunluo_rettung_device" },
	// Marke der Alltagsversion: unbeschriftet sieht die Rettung sie nicht
	{ "/alltag", "yunluo_rettung_exec" },
	{ "/bin/busybox", "yunluo_rettung_exec" },
	{ "/bin/neustart", "yunluo_rettung_exec" }, { "/bin/rettung", "yunluo_rettung_exec" },
	{ "/bin/kmsglog", "yunluo_rettung_exec" },
};

static int regeln(void)
{
	char b[64] = "";
	int f = open("/proc/self/attr/current", O_RDONLY | O_CLOEXEC);

	if (f < 0)
		return 0;
	if (read(f, b, sizeof(b) - 1) < 0)
		b[0] = 0;
	close(f);
	return !strncmp(b, "u:r:", 4);	// ohne Regeln heisst die Domaene nur "kernel"
}

// Meldungen mit dprintf: printf fragt vorher Art und Groesse von /dev/kmsg ab, das ist kernel verboten
int main(void)
{
	char s[64];
	int warten = 0;

	for (int i = 0; i < 1200 && !regeln(); i++)
		usleep(50000);
	// Der Kernel meldet die Regeln, bevor er die schon eingebundenen Dateisysteme damit eingerichtet hat
	usleep(50000);
	for (unsigned int i = 0; regeln() && i < sizeof(typ) / sizeof(*typ); i++) {
		int n = snprintf(s, sizeof(s), "u:object_r:%s:s0", typ[i][1]), r;

		// EOPNOTSUPP: noch nicht eingerichtet. Ohne Beschriftung bliebe die Datei der Vorstufe verboten
		while ((r = lsetxattr(typ[i][0], "security.selinux", s, n + 1, 0)) && errno == EOPNOTSUPP && warten++ < 5000)
			usleep(1000);
		if (r && errno != ENOENT)
			dprintf(1, "<3>rettung: %s nicht beschriftet: %s\n", typ[i][0], strerror(errno));
	}
	execl("/bin/busybox", "busybox", "sh", "/bin/rettung", NULL);
	dprintf(1, "<3>rettung: Wechsel gescheitert: %s\n", strerror(errno));
	return 1;
}
