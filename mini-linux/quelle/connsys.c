// SPDX-License-Identifier: GPL-2.0-only
// connsys: spricht mit den Geraetedateien der ConnSys-Treiber, je Aufruf ein Schritt.
//   chip       Treiber anmelden, Chip und Funkteil (A-Die) erkennen; danach ist der Block wieder aus
//   firmware   Block einschalten und Firmware laden, bleibt an
//   aus        Block ausschalten (nur wenn WLAN und Bluetooth aus sind)
//   wlan an|aus
// Ersetzt wmt_loader und wmt_launcher von Android. Reihenfolge und Werte wie dort.
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>

#define SOC_AN		_IOR('w', 10, int)
#define EXT_AN		_IOR('w', 6, int)
#define SOC_CHIP	_IOR('w', 3, int)
#define CHIP_SETZEN	_IOW('w', 1, int)
#define ADIE_CHIP	_IOR('w', 9, int)
#define AUFRAEUMEN	_IOR('w', 5, int)
#define TREIBER_START	_IOR('w', 4, int)

#define CHIP_FRAGEN	_IOR(0xa0, 22, int)
#define KONFIG_NAME	_IOWR(0xa0, 21, char *)
#define STP_ART		_IOW(0xa0, 5, int)
#define OHNE_LAUNCHER	_IOW(0xa0, 13, int)
#define LPBK		_IOW(0xa0, 7, int)

static int auf(const char *pfad)
{
	int f, i;

	for (i = 0; i < 50; i++) {
		f = open(pfad, O_RDWR | O_CLOEXEC);
		if (f >= 0)
			return f;
		usleep(100000);
	}
	printf("%s: %s\n", pfad, strerror(errno));
	return -1;
}

static int chip(void)
{
	int f = auf("/dev/wmtdetect"), soc, adie, r;

	if (f < 0)
		return 1;
	r = ioctl(f, SOC_AN, 0);
	printf("Treiber angemeldet: %d\n", r);
	if (r)
		return 1;
	usleep(100000);
	ioctl(f, EXT_AN, 0);
	soc = ioctl(f, SOC_CHIP, 0);
	printf("Chip 0x%x\n", soc);
	if (soc != 0x6789)
		return 1;
	ioctl(f, CHIP_SETZEN, soc);
	adie = ioctl(f, ADIE_CHIP, 0);
	printf("Funkteil 0x%x\n", adie);
	if (adie != 0x6631)
		return 1;
	ioctl(f, AUFRAEUMEN, soc);
	r = ioctl(f, TREIBER_START, soc);
	printf("Treiber gestartet: %d\n", r);
	return r != 0;
}

static int firmware(void)
{
	char name[256] = "WMT_SOC.cfg";
	int f = auf("/dev/stpwmt"), r;

	if (f < 0)
		return 1;
	printf("Chip 0x%x\n", ioctl(f, CHIP_FRAGEN, 0));
	ioctl(f, KONFIG_NAME, name);
	r = ioctl(f, STP_ART, 0x23);	/* BTIF, FM ueber I2C */
	printf("Verbindung BTIF: %d\n", r);
	if (r)
		return 1;
	ioctl(f, OHNE_LAUNCHER, 0);
	r = ioctl(f, LPBK, 2);
	printf("Firmware: %s\n", r ? strerror(errno) : "laeuft");
	return r != 0;
}

static int aus(void)
{
	int f = auf("/dev/stpwmt"), r;

	if (f < 0)
		return 1;
	r = ioctl(f, LPBK, 3);
	printf("aus: %d\n", r);
	return r != 0;
}

static int wlan(const char *wert)
{
	int f = auf("/dev/wmtWifi"), r;

	if (f < 0)
		return 1;
	r = write(f, wert, 1) == 1;
	printf("WLAN %s: %s\n", *wert == '1' ? "an" : "aus", r ? "gut" : strerror(errno));
	return !r;
}

int main(int c, char **v)
{
	setvbuf(stdout, NULL, _IOLBF, 0);
	if (c == 2 && !strcmp(v[1], "chip"))
		return chip();
	if (c == 2 && !strcmp(v[1], "firmware"))
		return firmware();
	if (c == 2 && !strcmp(v[1], "aus"))
		return aus();
	if (c == 3 && !strcmp(v[1], "wlan"))
		return wlan(strcmp(v[2], "an") ? "0" : "1");
	printf("Aufruf: connsys chip | firmware | aus | wlan an|aus\n");
	return 1;
}
