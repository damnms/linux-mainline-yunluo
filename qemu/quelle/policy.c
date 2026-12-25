// SPDX-License-Identifier: GPL-2.0-only
// Hilfsprogramm fuer qemu/vorstufe-test.py, es spielt Androids init:
// policy laden DATEI BEFEHL...     SELinux-Regeln laden, in die Testdomaene wechseln, BEFEHL starten
// policy label KONTEXT DATEI...    Dateien beschriften
// policy als KONTEXT BEFEHL...     BEFEHL in einer anderen Domaene starten
// policy mount ART QUELLE ZIEL WORT...   einbinden wie "mount" in einer rc-Datei: bekannte Woerter sind Schalter, das letzte sonst Optionen
// policy umount ART ZIEL           ausbinden
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/xattr.h>
#include <unistd.h>

static int schreibe(const char *datei, const void *b, size_t n)
{
	int f = open(datei, O_WRONLY | O_CLOEXEC);
	int r = f >= 0 && write(f, b, n) == (ssize_t)n;

	if (!r)
		perror(datei);
	close(f);
	return r;
}

int main(int argc, char **argv)
{
	if (argc < 4)
		return 1;
	if (!strcmp(argv[1], "laden")) {
		struct stat s;
		int f = open(argv[2], O_RDONLY | O_CLOEXEC);
		char *b;

		mount("selinuxfs", "/sys/fs/selinux", "selinuxfs", 0, NULL);
		if (f < 0 || fstat(f, &s) || !(b = malloc(s.st_size)) || read(f, b, s.st_size) != s.st_size)
			return perror(argv[2]), 1;
		if (!schreibe("/sys/fs/selinux/load", b, s.st_size) ||
		    !schreibe("/proc/self/attr/current", "u:r:yunluo_test:s0", 18))
			return 1;
		execvp(argv[3], argv + 3);
	} else if (!strcmp(argv[1], "label")) {
		for (int i = 3; i < argc; i++)
			if (lsetxattr(argv[i], "security.selinux", argv[2], strlen(argv[2]) + 1, 0))
				perror(argv[i]);
		return 0;
	} else if (!strcmp(argv[1], "als")) {
		if (schreibe("/proc/self/attr/exec", argv[2], strlen(argv[2])))
			execvp(argv[3], argv + 3);
	} else if (!strcmp(argv[1], "mount") && argc > 4) {
		static const struct { const char *name; unsigned long wert; } schalter[] = {
			{ "ro", MS_RDONLY }, { "noatime", MS_NOATIME }, { "nosuid", MS_NOSUID }, { "nodev", MS_NODEV }, { "noexec", MS_NOEXEC },
		};
		const char *optionen = NULL;
		unsigned long s = 0;

		for (int i = 5; i < argc; i++) {
			unsigned int n = 0;

			while (n < sizeof(schalter) / sizeof(*schalter) && strcmp(argv[i], schalter[n].name))
				n++;
			if (n < sizeof(schalter) / sizeof(*schalter))
				s |= schalter[n].wert;
			else if (i == argc - 1)
				optionen = argv[i];
			else
				return fprintf(stderr, "unbekannt: %s\n", argv[i]), 1;
		}
		if (!mount(argv[3], argv[4], argv[2], s, optionen))
			return 0;
	} else if (!strcmp(argv[1], "umount")) {
		if (!umount(argv[3]))
			return 0;
	}
	perror(argv[3]);
	return 1;
}
