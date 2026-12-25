// SPDX-License-Identifier: GPL-2.0-only
/*
 * bild-test [N]: sucht das DRM-Geraet von mediatek-drm, wartet auf N
 * vblanks (Vorgabe 100) und gibt die gemessene Bildrate aus.
 * Rueckgabe 0 nur, wenn die Rate zwischen 85 und 95 Hz liegt.
 */
#include <drm/drm.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

static int finde(void)
{
	char pfad[32], name[32];
	int i, fd;

	for (i = 0; i < 8; i++) {
		struct drm_version v;

		snprintf(pfad, sizeof(pfad), "/dev/dri/card%d", i);
		fd = open(pfad, O_RDWR | O_CLOEXEC);
		if (fd < 0)
			continue;
		memset(&v, 0, sizeof(v));
		memset(name, 0, sizeof(name));
		v.name = name;
		v.name_len = sizeof(name) - 1;
		if (ioctl(fd, DRM_IOCTL_VERSION, &v) == 0 && strcmp(name, "mediatek") == 0) {
			printf("bild-test: %s ist %s\n", pfad, name);
			return fd;
		}
		close(fd);
	}
	return -1;
}

static double jetzt(void)
{
	struct timespec t;

	clock_gettime(CLOCK_MONOTONIC, &t);
	return t.tv_sec + t.tv_nsec / 1e9;
}

int main(int argc, char **argv)
{
	int n = argc > 1 ? atoi(argv[1]) : 100;
	union drm_wait_vblank w;
	double a, hz;
	int fd, i;

	if (n < 2) {
		fprintf(stderr, "bild-test: N muss mindestens 2 sein\n");
		return 2;
	}
	fd = finde();
	if (fd < 0) {
		fprintf(stderr, "bild-test: kein mediatek-DRM-Geraet\n");
		return 1;
	}

	memset(&w, 0, sizeof(w));
	w.request.type = _DRM_VBLANK_RELATIVE;
	w.request.sequence = 1;
	if (ioctl(fd, DRM_IOCTL_WAIT_VBLANK, &w)) {
		perror("bild-test: erstes vblank");
		return 1;
	}
	a = jetzt();
	for (i = 0; i < n; i++) {
		memset(&w, 0, sizeof(w));
		w.request.type = _DRM_VBLANK_RELATIVE;
		w.request.sequence = 1;
		if (ioctl(fd, DRM_IOCTL_WAIT_VBLANK, &w)) {
			perror("bild-test: vblank");
			return 1;
		}
	}
	hz = n / (jetzt() - a);
	printf("bild-test: %d vblanks, %.2f Hz\n", n, hz);
	return hz > 85 && hz < 95 ? 0 : 1;
}
