// SPDX-License-Identifier: GPL-2.0-only
/*
 * dsi-cphy-test: KUnit-Test der C-PHY-Rechnung aus mtk_dsi_cphy.c.
 * Sollwerte: Register-Abzug des Redmi Pad unter dem Bootloader
 *, Panel 36 bei 90 Hz.
 */
#include <kunit/test.h>

#include "../linux/drivers/gpu/drm/mediatek/mtk_dsi_cphy.c"

static const struct mtk_dsi_cphy_params panel36 = {
	.rate_mhz = 970, .lanes = 3, .bpp_byte = 3,
	.hactive = 1200, .hsa = 10, .hbp = 40, .hfp = 60,
	.vactive = 2000, .vsa = 4, .vbp = 4, .vfp = 26,
	.hs_trail = 32,
};

static void abzug_90hz(struct kunit *test)
{
	struct mtk_dsi_cphy_regs w;

	KUNIT_ASSERT_EQ(test, mtk_dsi_cphy_calc(&panel36, &w), 0);
	KUNIT_EXPECT_EQ(test, w.timcon0, 0x20300a0c);
	KUNIT_EXPECT_EQ(test, w.timcon1, 0x1337102c);
	KUNIT_EXPECT_EQ(test, w.cphy_con0, 0x012c0003);
	KUNIT_EXPECT_EQ(test, w.hsa_byte, 4);
	KUNIT_EXPECT_EQ(test, w.hbp_byte, 58);
	KUNIT_EXPECT_EQ(test, w.hfp_byte, 8);
	KUNIT_EXPECT_EQ(test, w.vsa, 4);
	KUNIT_EXPECT_EQ(test, w.vbp, 4);
	KUNIT_EXPECT_EQ(test, w.vfp, 26);
	KUNIT_EXPECT_EQ(test, w.vact, 2000);
	KUNIT_EXPECT_EQ(test, w.size_con, 0x07d004b0);
	KUNIT_EXPECT_EQ(test, w.ps_wc, 3600);
	KUNIT_EXPECT_EQ(test, w.data_phy_cycle, 94);
}

static void hs_trail_formel(struct kunit *test)
{
	struct mtk_dsi_cphy_params e = panel36;
	struct mtk_dsi_cphy_regs w;

	e.hs_trail = 0;
	KUNIT_ASSERT_EQ(test, mtk_dsi_cphy_calc(&e, &w), 0);
	KUNIT_EXPECT_EQ(test, w.hs_trail, 29);
	KUNIT_EXPECT_EQ(test, w.timcon0, 0x1d300a0c);
}

/* 60 Hz: nur VFP aendert sich (1042). */
static void abzug_60hz(struct kunit *test)
{
	struct mtk_dsi_cphy_params e = panel36;
	struct mtk_dsi_cphy_regs w;

	e.vfp = 1042;
	KUNIT_ASSERT_EQ(test, mtk_dsi_cphy_calc(&e, &w), 0);
	KUNIT_EXPECT_EQ(test, w.vfp, 1042);
	KUNIT_EXPECT_EQ(test, w.timcon0, 0x20300a0c);
	KUNIT_EXPECT_EQ(test, w.hfp_byte, 8);
}

/* Breite Raender: die Rechenzweige ohne Mindestwert. */
static void breite_raender(struct kunit *test)
{
	struct mtk_dsi_cphy_params e = panel36;
	struct mtk_dsi_cphy_regs w;

	e.hsa = 40;
	e.hfp = 400;
	KUNIT_ASSERT_EQ(test, mtk_dsi_cphy_calc(&e, &w), 0);
	/* 40 * 3 - 10 * 3 - 26 = 64 */
	KUNIT_EXPECT_EQ(test, w.hsa_byte, 64);
	/* 400 * 3 - (8 * 3 + 28 + 2 * 94 * 3) = 584 */
	KUNIT_EXPECT_EQ(test, w.hfp_byte, 584);
}

static void ungueltig(struct kunit *test)
{
	struct mtk_dsi_cphy_params e = panel36;
	struct mtk_dsi_cphy_regs w;

	e.rate_mhz = 0;
	KUNIT_EXPECT_EQ(test, mtk_dsi_cphy_calc(&e, &w), -EINVAL);
	e = panel36;
	e.lanes = 0;
	KUNIT_EXPECT_EQ(test, mtk_dsi_cphy_calc(&e, &w), -EINVAL);
}

/*
 * Panels 0x44: 1096 Msym/s, schmalere Raender. Kein Abzug vorhanden, die Sollwerte sind von Hand mit
 * Xiaomis Formel gerechnet: Takt 7000/1096 = 6 ns, LPX 75/6 = 13, Vorlauf 64/6 = 11, Null 336/6 = 56
 */
static void panel_44(struct kunit *test)
{
	struct mtk_dsi_cphy_params e = panel36;
	struct mtk_dsi_cphy_regs w;

	e.rate_mhz = 1096;
	e.hbp = 32;
	e.hfp = 32;
	e.vsa = 2;
	e.vbp = 10;
	e.vfp = 294;
	KUNIT_ASSERT_EQ(test, mtk_dsi_cphy_calc(&e, &w), 0);
	KUNIT_EXPECT_EQ(test, w.timcon0, 0x20380c0e);
	KUNIT_EXPECT_EQ(test, w.timcon1, 0x15411334);
	KUNIT_EXPECT_EQ(test, w.hsa_byte, 4);
	KUNIT_EXPECT_EQ(test, w.hbp_byte, 34);
	KUNIT_EXPECT_EQ(test, w.hfp_byte, 8);
	KUNIT_EXPECT_EQ(test, w.vfp, 294);
}

static struct kunit_case dsi_cphy_faelle[] = {
	KUNIT_CASE(panel_44),
	KUNIT_CASE(abzug_90hz),
	KUNIT_CASE(hs_trail_formel),
	KUNIT_CASE(abzug_60hz),
	KUNIT_CASE(breite_raender),
	KUNIT_CASE(ungueltig),
	{}
};

static struct kunit_suite dsi_cphy_suite = {
	.name = "mtk-dsi-cphy",
	.test_cases = dsi_cphy_faelle,
};
kunit_test_suite(dsi_cphy_suite);

MODULE_DESCRIPTION("KUnit-Test der MediaTek-DSI-C-PHY-Rechnung");
MODULE_LICENSE("GPL");
