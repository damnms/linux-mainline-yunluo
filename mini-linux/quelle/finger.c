// SPDX-License-Identifier: GPL-2.0-only
/* finger [SEKUNDEN]: zeigt Beruehrungen des Touchscreens als Text. */
#include <fcntl.h>
#include <linux/input.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

int main(int argc, char **argv)
{
	int fd = -1, slot = 0, x[16] = { 0 }, y[16] = { 0 }, da[16] = { 0 }, zahl = 0;
	time_t ende = time(NULL) + (argc > 1 ? atoi(argv[1]) : 20);
	for (int i = 0; i < 16; i++) {
		char p[32], n[64] = "";
		snprintf(p, sizeof(p), "/dev/input/event%d", i);
		fd = open(p, O_RDONLY | O_NONBLOCK);
		if (fd < 0)
			continue;
		ioctl(fd, EVIOCGNAME(sizeof(n) - 1), n);
		if (strstr(n, "NT36523"))
			break;
		close(fd);
		fd = -1;
	}
	if (fd < 0) {
		puts("finger: kein Touchscreen");
		return 1;
	}
	while (time(NULL) < ende) {
		struct pollfd w = { .fd = fd, .events = POLLIN };
		struct input_event e;
		if (poll(&w, 1, 200) <= 0)
			continue;
		while (read(fd, &e, sizeof(e)) == sizeof(e)) {
			if (e.type == EV_ABS && e.code == ABS_MT_SLOT)
				slot = e.value & 15;
			else if (e.type == EV_ABS && e.code == ABS_MT_POSITION_X)
				x[slot] = e.value;
			else if (e.type == EV_ABS && e.code == ABS_MT_POSITION_Y)
				y[slot] = e.value;
			else if (e.type == EV_ABS && e.code == ABS_MT_TRACKING_ID)
				da[slot] = e.value >= 0;
			else if (e.type == EV_SYN && e.code == SYN_REPORT) {
				zahl++;
				for (int i = 0; i < 16; i++)
					if (da[i])
						printf("Finger %d: %4d/%4d  ", i, x[i], y[i]);
				puts("");
			}
		}
		fflush(stdout);
	}
	printf("finger: %d Meldungen\n", zahl);
	return !zahl;
}
