// SPDX-License-Identifier: GPL-2.0-only
// dm-test GERAET SCHLUESSEL: legt wie Androids vold "userdata" mit dem Ziel default-key an, schreibt Block 0, 5 und den letzten
// (Byte i des Blocks n: i * 7 + n), liest sie zurueck und verwirft Block 9. Was wirklich auf GERAET steht, prueft qemu/serie-test.py am PC.
#define _GNU_SOURCE
#include <fcntl.h>
#include <linux/dm-ioctl.h>
#include <linux/fs.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <unistd.h>

static char b[16384] __attribute__((aligned(8)));
static struct dm_ioctl *d = (void *)b;

static int dm(int c, unsigned long was, unsigned int flags)
{
	d->version[0] = 4;
	d->data_size = sizeof(b);
	d->data_start = sizeof(*d);
	d->flags = flags;
	strcpy(d->name, "userdata");
	return ioctl(c, was, d);
}

int main(int argc, char **argv)
{
	struct dm_target_spec *t = (void *)(b + sizeof(*d));
	static unsigned char s[4096] __attribute__((aligned(4096))), l[4096] __attribute__((aligned(4096)));
	unsigned long long n, r[2] = { 9 * 4096, 4096 };
	int c = open("/dev/mapper/control", O_RDWR), g = argc > 2 ? open(argv[1], O_RDONLY) : -1, f;

	if (c < 0 || g < 0 || ioctl(g, BLKGETSIZE64, &n))
		return perror("oeffnen"), 1;
	n /= 4096;
	if (dm(c, DM_DEV_CREATE, 0))
		return perror("anlegen"), 1;
	memset(b, 0, sizeof(b));
	d->target_count = 1;
	t->length = n * 8;
	strcpy(t->target_type, "default-key");
	sprintf((char *)(t + 1), "aes-xts-plain64 %s 0 %s 0 3 allow_discards sector_size:4096 iv_large_sectors", argv[2], argv[1]);
	if (dm(c, DM_TABLE_LOAD, 0))
		return perror("Tabelle"), 1;
	memset(b, 0, sizeof(b));
	if (dm(c, DM_DEV_SUSPEND, 0))
		return perror("aktivieren"), 1;
	mknod("/dev/userdata", S_IFBLK | 0600, d->dev);
	f = open("/dev/userdata", O_RDWR | O_DIRECT | O_SYNC);
	if (f < 0)
		return perror("userdata"), 1;
	for (int k = 0; k < 3; k++) {
		unsigned long long o = k == 0 ? 0 : k == 1 ? 5 : n - 1;

		for (int i = 0; i < 4096; i++)
			s[i] = i * 7 + o;
		if (pwrite(f, s, 4096, o * 4096) != 4096 || pread(f, l, 4096, o * 4096) != 4096 || memcmp(s, l, 4096))
			return printf("DM FEHLER Block %llu\n", o), 1;
	}
	printf("DM GUT %llu Bloecke, verwerfen %s\n", n, ioctl(f, BLKDISCARD, r) ? "geht nicht" : "geht");
	return 0;
}
