// SPDX-License-Identifier: GPL-2.0-only
/*
 * gpu-test: prueft die GPU direkt ueber den Panfrost-Kerneltreiber, ohne Mesa.
 * 1. liest die Kennung, 2. laesst die GPU Werte in den Speicher schreiben.
 */
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>
#include <drm/drm.h>
#include <drm/panfrost_drm.h>

#define ANZAHL 64
#define JOB_GROESSE 128		/* Ausrichtung eines Auftrags laut Mesa v9.xml */

static int render_node(void)
{
	char p[32], name[32];
	for (int i = 128; i < 136; i++) {
		struct drm_version v = { .name = name, .name_len = sizeof(name) - 1 };
		snprintf(p, sizeof(p), "/dev/dri/renderD%d", i);
		int fd = open(p, O_RDWR | O_CLOEXEC);
		if (fd < 0)
			continue;
		memset(name, 0, sizeof(name));
		if (!ioctl(fd, DRM_IOCTL_VERSION, &v) && !strcmp(name, "panfrost")) {
			printf("Geraet        %s (%s %d.%d)\n", p, name,
			       v.version_major, v.version_minor);
			return fd;
		}
		close(fd);
	}
	return -1;
}

static uint64_t param(int fd, uint32_t p)
{
	struct drm_panfrost_get_param g = { .param = p };
	if (ioctl(fd, DRM_IOCTL_PANFROST_GET_PARAM, &g)) {
		printf("Parameter %u: %s\n", p, strerror(errno));
		return 0;
	}
	return g.value;
}

static void *puffer(int fd, uint32_t groesse, struct drm_panfrost_create_bo *bo)
{
	struct drm_panfrost_mmap_bo m = { 0 };
	memset(bo, 0, sizeof(*bo));
	bo->size = groesse;
	bo->flags = PANFROST_BO_NOEXEC;
	if (ioctl(fd, DRM_IOCTL_PANFROST_CREATE_BO, bo))
		return NULL;
	m.handle = bo->handle;
	if (ioctl(fd, DRM_IOCTL_PANFROST_MMAP_BO, &m))
		return NULL;
	void *z = mmap(NULL, groesse, PROT_READ | PROT_WRITE, MAP_SHARED, fd, m.offset);
	return z == MAP_FAILED ? NULL : z;
}

int main(void)
{
	struct drm_panfrost_create_bo bj, bz;
	int fehler = 0, fd = render_node();

	if (fd < 0) {
		puts("FEHLER: kein Panfrost-Geraet");
		return 1;
	}
	uint64_t id = param(fd, DRM_PANFROST_PARAM_GPU_PROD_ID);
	printf("GPU-Kennung   0x%llx (erwartet 0x9093)\n", (unsigned long long)id);
	printf("Revision      0x%llx\n", (unsigned long long)param(fd, DRM_PANFROST_PARAM_GPU_REVISION));
	printf("Rechenkerne   0x%llx (erwartet 0x5)\n", (unsigned long long)param(fd, DRM_PANFROST_PARAM_SHADER_PRESENT));
	if (id != 0x9093)
		fehler = 1;

	uint8_t *job = puffer(fd, 65536, &bj);
	volatile uint32_t *ziel = puffer(fd, 4096, &bz);
	if (!job || !ziel) {
		printf("FEHLER: GPU-Speicher: %s\n", strerror(errno));
		return 1;
	}
	for (int i = 0; i < 1024; i++)
		ziel[i] = 0xdeadbeef;
	for (int i = 0; i < ANZAHL; i++) {	/* Kette von "Write Value"-Auftraegen */
		uint32_t *w = (uint32_t *)(job + i * JOB_GROESSE);
		uint64_t weiter = i + 1 < ANZAHL ? bj.offset + (i + 1) * JOB_GROESSE : 0;
		uint64_t adr = bz.offset + i * 4;
		memset(w, 0, JOB_GROESSE);
		w[4] = 2u << 1 | (uint32_t)(i + 1) << 16;	/* Typ 2, laufende Nummer */
		w[5] = i;					/* wartet auf Vorgaenger */
		memcpy(&w[6], &weiter, 8);
		memcpy(&w[8], &adr, 8);
		w[10] = 6;					/* 32-Bit-Wert */
		w[12] = 0x51000000u + i * 0x10101u;
	}
	__sync_synchronize();

	uint32_t handles[2] = { bj.handle, bz.handle };
	struct drm_panfrost_submit s = {
		.jc = bj.offset,
		.bo_handles = (uintptr_t)handles,
		.bo_handle_count = 2,
	};
	if (ioctl(fd, DRM_IOCTL_PANFROST_SUBMIT, &s)) {
		printf("FEHLER: Auftrag abgelehnt: %s\n", strerror(errno));
		return 1;
	}
	struct timespec t;
	clock_gettime(CLOCK_MONOTONIC, &t);
	struct drm_panfrost_wait_bo wb = { .handle = bz.handle,
		.timeout_ns = t.tv_sec * 1000000000ll + t.tv_nsec + 3000000000ll };
	if (ioctl(fd, DRM_IOCTL_PANFROST_WAIT_BO, &wb)) {
		printf("FEHLER: GPU antwortet nicht: %s\n", strerror(errno));
		return 1;
	}
	int richtig = 0;
	for (int i = 0; i < ANZAHL; i++)
		richtig += ziel[i] == 0x51000000u + i * 0x10101u;
	printf("Geschrieben   %d von %d Werten richtig, Rest unberuehrt: %s\n", richtig,
	       ANZAHL, ziel[ANZAHL] == 0xdeadbeef ? "ja" : "NEIN");
	if (richtig != ANZAHL || ziel[ANZAHL] != 0xdeadbeef)
		fehler = 1;
	puts(fehler ? "GPU-TEST NICHT BESTANDEN" : "GPU-TEST BESTANDEN");
	return fehler;
}
