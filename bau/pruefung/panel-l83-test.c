// SPDX-License-Identifier: GPL-2.0-only
/*
 * panel-l83-test: KUnit-Test der Befehle von panel-xiaomi-l83-nt36523.
 * Ein DSI-Host als Attrappe zeichnet jede Nachricht auf. Sollwerte: Xiaomis
 * panel-l83-36-02-0a-cphy-vdo.c (lcm_init_setting, lcm_suspend_setting,
 * ESD-Einstellung, Lockdown-Lesen), hier unabhaengig vom Treiber abgeschrieben.
 */
#include <kunit/device.h>
#include <kunit/test.h>

/*
 * Der Treiber soll sich in diesem Modul nicht anmelden: Kopf zuerst, dann das
 * Makro leeren, bevor die Quelle es benutzt.
 */
#include <drm/drm_mipi_dsi.h>
#undef module_mipi_dsi_driver
#define module_mipi_dsi_driver(drv)
/* Bias-Regler und Reset-Pin als Attrappe: nur die Reihenfolge zaehlt */
#include <linux/gpio/consumer.h>
#include <linux/regulator/consumer.h>
static int bias_fehler;
static void merke(u8 was, u8 wert);
static int test_reg_enable(struct regulator *r) { merke(0xfe, 1); return bias_fehler; }
static int test_reg_disable(struct regulator *r) { merke(0xfe, 0); return 0; }
static int test_reset(struct gpio_desc *d, int v) { merke(0xfd, v); return 0; }
#define regulator_enable test_reg_enable
#define regulator_disable test_reg_disable
#define gpiod_direction_output test_reset
#include "../linux/drivers/gpu/drm/panel/panel-xiaomi-l83-nt36523.c"
#include "../linux/drivers/gpu/drm/mediatek/mtk_dsi_mode.h"
static struct mipi_dsi_driver *const __maybe_unused l83_treiber = &l83_driver;

#define MAX_NACHRICHTEN	80

struct nachricht {
	u8 typ;
	u8 len;
	u8 d[8];
};

struct attrappe {
	struct mipi_dsi_host host;
	struct nachricht n[MAX_NACHRICHTEN];
	int zahl;
	u8 antwort;	/* Wert fuer jedes Lesen */
};

static struct attrappe *aktuell;

static void merke(u8 was, u8 wert)
{
	struct nachricht *n = &aktuell->n[aktuell->zahl++];

	n->typ = was;
	n->len = 1;
	n->d[0] = wert;
}

static ssize_t attrappe_transfer(struct mipi_dsi_host *host, const struct mipi_dsi_msg *msg)
{
	struct attrappe *a = container_of(host, struct attrappe, host);
	struct nachricht *n;

	if (a->zahl == MAX_NACHRICHTEN)
		return -ENOSPC;
	n = &a->n[a->zahl++];
	n->typ = msg->type;
	n->len = min_t(size_t, msg->tx_len, sizeof(n->d));
	memcpy(n->d, msg->tx_buf, n->len);

	if (msg->rx_len) {
		((u8 *)msg->rx_buf)[0] = a->antwort;
		return 1;
	}
	return msg->tx_len;
}

static int attrappe_attach(struct mipi_dsi_host *host, struct mipi_dsi_device *dsi)
{
	return 0;
}

static int attrappe_detach(struct mipi_dsi_host *host, struct mipi_dsi_device *dsi)
{
	return 0;
}

static const struct mipi_dsi_host_ops attrappe_ops = {
	.attach = attrappe_attach,
	.detach = attrappe_detach,
	.transfer = attrappe_transfer,
};

struct umgebung {
	struct attrappe a;
	struct mipi_dsi_device *dsi;
	struct l83 l83;
};

static int panel_init(struct kunit *test)
{
	struct mipi_dsi_device_info info = { .type = "l83-test" };
	struct umgebung *u;
	struct device *dev;

	u = kunit_kzalloc(test, sizeof(*u), GFP_KERNEL);
	KUNIT_ASSERT_NOT_NULL(test, u);
	dev = kunit_device_register(test, "l83-host");
	KUNIT_ASSERT_FALSE(test, IS_ERR(dev));

	u->a.host.dev = dev;
	u->a.host.ops = &attrappe_ops;
	KUNIT_ASSERT_EQ(test, mipi_dsi_host_register(&u->a.host), 0);
	u->dsi = mipi_dsi_device_register_full(&u->a.host, &info);
	KUNIT_ASSERT_FALSE(test, IS_ERR(u->dsi));
	u->dsi->mode_flags = MIPI_DSI_MODE_VIDEO | MIPI_DSI_MODE_LPM;

	u->l83.dsi = u->dsi;
	INIT_LIST_HEAD(&u->l83.panel.followers);
	aktuell = &u->a;
	bias_fehler = 0;
	power_off = false;
	test->priv = u;
	return 0;
}

static void panel_exit(struct kunit *test)
{
	struct umgebung *u = test->priv;

	mipi_dsi_device_unregister(u->dsi);
	mipi_dsi_host_unregister(&u->a.host);
}

/* Sollfolge: je Nachricht Typ, Laenge, Bytes */
struct soll {
	u8 typ;
	u8 len;
	u8 d[6];
};

static void pruefe(struct kunit *test, const struct soll *s, int zahl)
{
	struct umgebung *u = test->priv;
	int i;

	KUNIT_ASSERT_EQ(test, u->a.zahl, zahl);
	for (i = 0; i < zahl; i++) {
		KUNIT_EXPECT_EQ_MSG(test, u->a.n[i].typ, s[i].typ, "Nachricht %d", i);
		KUNIT_EXPECT_EQ_MSG(test, u->a.n[i].len, s[i].len, "Nachricht %d", i);
		KUNIT_EXPECT_MEMEQ_MSG(test, u->a.n[i].d, s[i].d, s[i].len, "Nachricht %d", i);
	}
}

#define DCS0(c)		{ MIPI_DSI_DCS_SHORT_WRITE, 1, { c } }
#define DCS1(c, p)	{ MIPI_DSI_DCS_SHORT_WRITE_PARAM, 2, { c, p } }
#define GEN1(c, p)	{ MIPI_DSI_GENERIC_SHORT_WRITE_2_PARAM, 2, { c, p } }
#define LESEN(c)	{ MIPI_DSI_DCS_READ, 1, { c } }
#define BIAS(v)	{ 0xfe, 1, { v } }
#define RESET_AKTIV	{ 0xfd, 1, { 1 } }
#define RESET_FREI	{ 0xfd, 1, { 0 } }

/* Xiaomi lcm_dcs_write: ab 0xB0 Generic Write, darunter DCS. */
#define X1(c, p)	((c) < 0xb0 ? (struct soll)DCS1(c, p) : (struct soll)GEN1(c, p))

static const struct soll lockdown[] = {
	DCS1(0xff, 0x22), LESEN(0x02), DCS1(0xff, 0x10),
};

static void soll_kaltstart(struct soll *s, int *zahl)
{
	/* lcm_init_setting aus Xiaomis Treiber */
	static const u8 tabelle[][2] = {
		{ 0xff, 0xd0 }, { 0xfb, 0x01 }, { 0x09, 0xee }, { 0x1c, 0x88 }, { 0x1d, 0x08 },
		{ 0xff, 0xe0 }, { 0xfb, 0x01 }, { 0x14, 0x60 }, { 0x16, 0xc0 },
		{ 0xff, 0xf0 }, { 0xfb, 0x01 }, { 0x3a, 0x08 },
		{ 0xff, 0x27 }, { 0xfb, 0x01 }, { 0xd0, 0x31 }, { 0xd1, 0x20 }, { 0xd4, 0x08 },
		{ 0xde, 0x80 }, { 0xdf, 0x02 },
		{ 0xff, 0x10 }, { 0xfb, 0x01 }, { 0xb9, 0x01 },
		{ 0xff, 0x20 }, { 0xfb, 0x01 }, { 0x18, 0x40 },
		{ 0xff, 0x10 }, { 0xfb, 0x01 }, { 0xb9, 0x02 }, { 0xbb, 0x13 }, { 0xb9, 0x02 },
	};
	/* ESD-Einstellung 100 ms spaeter, Typ 0x15 fuer alle */
	static const u8 esd[][2] = {
		{ 0xff, 0x27 }, { 0xfb, 0x01 }, { 0xd1, 0x28 }, { 0xff, 0x10 }, { 0xfb, 0x01 },
	};
	int i, n = 0;

	for (i = 0; i < ARRAY_SIZE(tabelle); i++)
		s[n++] = X1(tabelle[i][0], tabelle[i][1]);
	s[n++] = (struct soll){ MIPI_DSI_DCS_LONG_WRITE, 6, { 0x3b, 0x03, 0x08, 0x1a, 0x04, 0x04 } };
	s[n++] = (struct soll)DCS1(0x35, 0x00);
	s[n++] = (struct soll){ MIPI_DSI_DCS_LONG_WRITE, 3, { 0x51, 0x00, 0x00 } };
	s[n++] = (struct soll)DCS0(0x11);
	s[n++] = (struct soll)DCS0(0x29);
	for (i = 0; i < ARRAY_SIZE(esd); i++)
		s[n++] = (struct soll)DCS1(esd[i][0], esd[i][1]);
	s[n++] = (struct soll)LESEN(0x0a);
	*zahl = n;
}

/* Aus dem Schlaf, Hersteller 0x36: Reset freigeben, Lockdown, Reset, Tabelle */
static void kaltstart_wie_xiaomi(struct kunit *test)
{
	struct umgebung *u = test->priv;
	struct soll s[MAX_NACHRICHTEN];
	int n;

	s[0] = (struct soll)RESET_FREI;
	memcpy(s + 1, lockdown, sizeof(lockdown));
	soll_kaltstart(s + 1 + ARRAY_SIZE(lockdown), &n);
	u->l83.asleep = true;
	u->a.antwort = 0x36;

	KUNIT_EXPECT_EQ(test, l83_prepare(&u->l83.panel), 0);
	pruefe(test, s, 1 + ARRAY_SIZE(lockdown) + n);
	KUNIT_EXPECT_FALSE(test, u->l83.asleep);
	KUNIT_EXPECT_EQ(test, u->l83.vendor, 0x36);
}

/* Die Kennung wird einmal je Start gelesen */
static void kennung_einmal(struct kunit *test)
{
	struct umgebung *u = test->priv;
	const struct soll aus[] = { DCS0(0x28), DCS0(0x10) };
	struct soll s[MAX_NACHRICHTEN];
	int n;

	u->l83.asleep = true;
	u->a.antwort = 0x36;
	KUNIT_EXPECT_EQ(test, l83_prepare(&u->l83.panel), 0);

	u->a.zahl = 0;
	KUNIT_EXPECT_EQ(test, l83_unprepare(&u->l83.panel), 0);
	pruefe(test, aus, ARRAY_SIZE(aus));

	u->a.zahl = 0;
	soll_kaltstart(s, &n);
	KUNIT_EXPECT_EQ(test, l83_prepare(&u->l83.panel), 0);
	pruefe(test, s, n);
}

/* Anderer Hersteller: Fehler, nur die Kennung gelesen, kein Reset, keine Tabelle */
static void fremdes_panel(struct kunit *test)
{
	struct umgebung *u = test->priv;
	const struct soll s[] = {
		RESET_FREI, DCS1(0xff, 0x22), LESEN(0x02), DCS1(0xff, 0x10),
	};

	u->l83.asleep = true;
	u->a.antwort = 0x44;
	KUNIT_EXPECT_EQ(test, l83_prepare(&u->l83.panel), -ENODEV);
	pruefe(test, s, ARRAY_SIZE(s));
	KUNIT_EXPECT_EQ(test, u->l83.vendor, 0x44);
	KUNIT_EXPECT_TRUE(test, u->l83.asleep);
}

/* Uebernahme vom Bootloader: kein Befehl */
static void uebernahme_ohne_befehl(struct kunit *test)
{
	struct umgebung *u = test->priv;

	u->l83.from_bootloader = true;
	KUNIT_EXPECT_EQ(test, l83_prepare(&u->l83.panel), 0);
	KUNIT_EXPECT_EQ(test, u->a.zahl, 0);
}

/* Kennung lesen, solange das Panel wach ist, dann aus wie lcm_suspend_setting */
static void aus_wie_xiaomi(struct kunit *test)
{
	struct umgebung *u = test->priv;
	const struct soll s[] = {
		DCS1(0xff, 0x22), LESEN(0x02), DCS1(0xff, 0x10), DCS0(0x28), DCS0(0x10),
	};

	u->l83.from_bootloader = true;
	u->a.antwort = 0x36;
	KUNIT_EXPECT_EQ(test, l83_unprepare(&u->l83.panel), 0);
	pruefe(test, s, ARRAY_SIZE(s));
	KUNIT_EXPECT_TRUE(test, u->l83.asleep);
	KUNIT_EXPECT_FALSE(test, u->l83.from_bootloader);
	KUNIT_EXPECT_EQ(test, u->l83.vendor, 0x36);
}

#define EIN_REGLER	((struct regulator *)1)

/* Ganz aus und an: Bias uebernehmen, Reset vor Bias aus; an: Bias, Reset, Tabelle */
static void ganz_aus_und_an(struct kunit *test)
{
	struct umgebung *u = test->priv;
	const struct soll aus[] = {
		DCS0(0x28), DCS0(0x10), BIAS(1), RESET_AKTIV, BIAS(0),
	};
	struct soll s[MAX_NACHRICHTEN] = { BIAS(1) };
	int n;

	power_off = true;
	u->l83.bias = EIN_REGLER;
	u->l83.vendor = 0x36;
	KUNIT_EXPECT_EQ(test, l83_unprepare(&u->l83.panel), 0);
	pruefe(test, aus, ARRAY_SIZE(aus));
	KUNIT_EXPECT_TRUE(test, u->l83.unpowered);

	u->a.zahl = 0;
	soll_kaltstart(s + 1, &n);
	KUNIT_EXPECT_EQ(test, l83_prepare(&u->l83.panel), 0);
	pruefe(test, s, 1 + n);
	KUNIT_EXPECT_FALSE(test, u->l83.unpowered);

	/* Zweites Aus: der Regler zaehlt uns schon, kein zweites Uebernehmen */
	u->a.zahl = 0;
	KUNIT_EXPECT_EQ(test, l83_unprepare(&u->l83.panel), 0);
	KUNIT_EXPECT_TRUE(test, u->l83.unpowered);
	KUNIT_EXPECT_EQ(test, u->a.zahl, 4);
}

/* Der Touch-Chip wartet auf einen Doppeltipp: Reset und Bias bleiben, danach geht es ganz aus */
static void touch_braucht_strom(struct kunit *test)
{
	struct umgebung *u = test->priv;
	struct drm_panel_follower f = { .keep_power = true };
	const struct soll s[] = { DCS0(0x28), DCS0(0x10) };

	power_off = true;
	u->l83.bias = EIN_REGLER;
	u->l83.vendor = 0x36;
	list_add(&f.list, &u->l83.panel.followers);
	KUNIT_EXPECT_EQ(test, l83_unprepare(&u->l83.panel), 0);
	pruefe(test, s, ARRAY_SIZE(s));
	KUNIT_EXPECT_FALSE(test, u->l83.unpowered);

	f.keep_power = false;
	u->l83.asleep = false;
	KUNIT_EXPECT_EQ(test, l83_unprepare(&u->l83.panel), 0);
	KUNIT_EXPECT_TRUE(test, u->l83.unpowered);
	list_del(&f.list);
}

/* Bias kommt nicht: kein Reset, kein Befehl, Panel bleibt aus */
static void bias_fehlt(struct kunit *test)
{
	struct umgebung *u = test->priv;
	const struct soll s[] = { BIAS(1) };

	u->l83.bias = EIN_REGLER;
	u->l83.vendor = 0x36;
	u->l83.asleep = true;
	u->l83.unpowered = true;
	bias_fehler = -EINVAL;
	KUNIT_EXPECT_EQ(test, l83_prepare(&u->l83.panel), -EINVAL);
	pruefe(test, s, ARRAY_SIZE(s));
	KUNIT_EXPECT_TRUE(test, u->l83.unpowered);
}

/* Fremde Kennung oder Schalter 0: Strom bleibt an */
static void strom_bleibt_an(struct kunit *test)
{
	struct umgebung *u = test->priv;
	const struct soll s[] = { DCS0(0x28), DCS0(0x10) };

	u->l83.bias = EIN_REGLER;
	u->l83.vendor = 0x44;
	power_off = true;
	KUNIT_EXPECT_EQ(test, l83_unprepare(&u->l83.panel), 0);
	pruefe(test, s, ARRAY_SIZE(s));

	u->a.zahl = 0;
	u->l83.asleep = false;
	u->l83.vendor = 0x36;
	power_off = false;
	KUNIT_EXPECT_EQ(test, l83_unprepare(&u->l83.panel), 0);
	pruefe(test, s, ARRAY_SIZE(s));
	KUNIT_EXPECT_FALSE(test, u->l83.unpowered);
}

/* 90 Hz bevorzugt, 60 Hz mit laengerer Austastluecke, Wechsel ohne Modeset. Alles andere braucht ihn. */
static void zwei_raten(struct kunit *test)
{
	const struct drm_display_mode *a = &l83_modes[0], *b = &l83_modes[1];
	struct drm_display_mode m;

	KUNIT_ASSERT_EQ(test, ARRAY_SIZE(l83_modes), 2);
	KUNIT_EXPECT_EQ(test, drm_mode_vrefresh(a), 90);
	KUNIT_EXPECT_EQ(test, drm_mode_vrefresh(b), 60);
	KUNIT_EXPECT_TRUE(test, a->type & DRM_MODE_TYPE_PREFERRED);
	KUNIT_EXPECT_FALSE(test, b->type & DRM_MODE_TYPE_PREFERRED);
	KUNIT_EXPECT_EQ(test, a->vtotal, 2034);
	KUNIT_EXPECT_EQ(test, b->vtotal, 3050);

	KUNIT_EXPECT_TRUE(test, mtk_dsi_only_vfp_differs(a, b));
	KUNIT_EXPECT_TRUE(test, mtk_dsi_only_vfp_differs(b, a));
	KUNIT_EXPECT_FALSE(test, mtk_dsi_only_vfp_differs(a, a));

	drm_mode_init(&m, b);
	m.clock = 200000;
	KUNIT_EXPECT_FALSE(test, mtk_dsi_only_vfp_differs(a, &m));
	drm_mode_init(&m, b);
	m.htotal++;
	KUNIT_EXPECT_FALSE(test, mtk_dsi_only_vfp_differs(a, &m));
	drm_mode_init(&m, b);
	m.vsync_end++;
	KUNIT_EXPECT_FALSE(test, mtk_dsi_only_vfp_differs(a, &m));
	drm_mode_init(&m, b);
	m.vtotal++;
	KUNIT_EXPECT_FALSE(test, mtk_dsi_only_vfp_differs(a, &m));
	drm_mode_init(&m, b);
	m.vdisplay -= 8;
	KUNIT_EXPECT_FALSE(test, mtk_dsi_only_vfp_differs(a, &m));
}

static struct kunit_case panel_faelle[] = {
	KUNIT_CASE(ganz_aus_und_an),
	KUNIT_CASE(touch_braucht_strom),
	KUNIT_CASE(bias_fehlt),
	KUNIT_CASE(strom_bleibt_an),
	KUNIT_CASE(kaltstart_wie_xiaomi),
	KUNIT_CASE(kennung_einmal),
	KUNIT_CASE(fremdes_panel),
	KUNIT_CASE(uebernahme_ohne_befehl),
	KUNIT_CASE(aus_wie_xiaomi),
	KUNIT_CASE(zwei_raten),
	{}
};

static struct kunit_suite panel_suite = {
	.name = "panel-l83",
	.init = panel_init,
	.exit = panel_exit,
	.test_cases = panel_faelle,
};
kunit_test_suite(panel_suite);

MODULE_DESCRIPTION("KUnit-Test panel-xiaomi-l83-nt36523");
