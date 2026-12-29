// SPDX-License-Identifier: GPL-2.0-only
// Am PC: zaehlt die leeren Mikrorahmen von usb_f_ton. gcc -O2 -o ton-zaehlen ton-zaehlen.c; ton-zaehlen SEKUNDEN
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/usbdevice_fs.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>
#define N 16
#define P 64
static int lies(const char *d, const char *n, int b) { char p[600], s[32] = ""; snprintf(p, sizeof p, "/sys/bus/usb/devices/%s/%s", d, n); FILE *f = fopen(p, "r"); if (!f) return -1; if (!fgets(s, sizeof s, f)) *s = 0; fclose(f); return strtol(s, 0, b); }
static double jetzt(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec / 1e9; }
int main(int c, char **v) {
	double sek = c > 1 ? atof(v[1]) : 5; DIR *d = opendir("/sys/bus/usb/devices"); struct dirent *e; char dev[300] = "", ifn[300] = "";
	while ((e = readdir(d))) if (strchr(e->d_name, ':') && lies(e->d_name, "bInterfaceClass", 16) == 0xff && lies(e->d_name, "bInterfaceSubClass", 16) == 0x54 && lies(e->d_name, "bInterfaceProtocol", 16) == 0x4e) snprintf(ifn, sizeof ifn, "%s", e->d_name);
	if (!*ifn) { puts("kein Testgeraet"); return 1; }
	strcpy(dev, ifn); *strchr(dev, ':') = 0; int in = lies(ifn, "bInterfaceNumber", 16); char p[600];
	snprintf(p, sizeof p, "/dev/bus/usb/%03d/%03d", lies(dev, "busnum", 10), lies(dev, "devnum", 10));
	int fd = open(p, O_RDWR); if (fd < 0) { perror("open"); return 1; }
	/* Endpunkt der Alternative 1 aus den Deskriptoren */
	uint8_t b[2048]; int n = read(fd, b, sizeof b), ep = 0, cur = -1, alt = 0;
	for (int i = 0; i + 1 < n && b[i]; i += b[i]) { if (b[i+1] == 4) { cur = b[i+2]; alt = b[i+3]; } if (b[i+1] == 5 && cur == in && alt == 1) ep = b[i+2]; }
	if (ioctl(fd, USBDEVFS_CLAIMINTERFACE, &in)) { perror("claim"); return 1; }
	struct usbdevfs_setinterface si = { in, 1 }; if (ioctl(fd, USBDEVFS_SETINTERFACE, &si)) { perror("setinterface"); return 1; }
	static uint8_t buf[N][P * 288]; struct usbdevfs_urb *u[N];
	for (int i = 0; i < N; i++) { u[i] = calloc(1, sizeof(**u) + P * sizeof(struct usbdevfs_iso_packet_desc)); u[i]->type = USBDEVFS_URB_TYPE_ISO; u[i]->endpoint = ep; u[i]->flags = USBDEVFS_URB_ISO_ASAP; u[i]->buffer = buf[i]; u[i]->buffer_length = P * 288; u[i]->number_of_packets = P; for (int j = 0; j < P; j++) u[i]->iso_frame_desc[j].length = 288; if (ioctl(fd, USBDEVFS_SUBMITURB, u[i])) { perror("submit"); return 1; } }
	long voll = 0, leer = 0, pcf = 0, sprung = 0, lauf = 0, h[6] = {0}, warm = 0; uint32_t soll = 0; int erst = 1; double t0 = jetzt(); int offen = N;
	while (offen) { struct usbdevfs_urb *r; if (ioctl(fd, USBDEVFS_REAPURB, &r)) { if (errno == EINTR) continue; perror("reap"); break; } offen--; int ende = jetzt() - t0 > sek;
		for (int j = 0; j < P; j++) { struct usbdevfs_iso_packet_desc *q = &r->iso_frame_desc[j]; if (warm++ < 1600) continue;
			if ((int)q->status) { pcf++; continue; }
			if (!q->actual_length) { leer++; lauf++; continue; }
			if (lauf) { h[lauf > 31 ? 5 : lauf > 7 ? 4 : lauf > 2 ? 3 : lauf]++; lauf = 0; }
			voll++; uint32_t nr; memcpy(&nr, (uint8_t *)r->buffer + j * 288, 4); if (!erst && nr != soll) sprung++; erst = 0; soll = nr + 1; }
		if (!ende && !ioctl(fd, USBDEVFS_SUBMITURB, r)) offen++; }
	double s = (voll + leer + pcf) / 8000.0; printf("%.1f s: %ld Pakete, %ld leer (%.1f/s), PC-Fehler %ld, Nummernspruenge %ld; Luecken von 1/2/3-7/8-31/mehr: %ld %ld %ld %ld %ld\n", s, voll, leer, leer / s, pcf, sprung, h[1], h[2], h[3], h[4], h[5]);
	si.altsetting = 0; ioctl(fd, USBDEVFS_SETINTERFACE, &si); ioctl(fd, USBDEVFS_RELEASEINTERFACE, &in); return 0; }
