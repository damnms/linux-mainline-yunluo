// SPDX-License-Identifier: GPL-2.0-only
/* Nur fuer QEMU: simulierter MT6366, schreibt jeden Schreibzugriff ins Kernel-Log. */
#include <linux/interrupt.h>
#include <linux/ktime.h>
#include <linux/mfd/mt6358/core.h>
#include <linux/mfd/mt6358/registers.h>
#include <linux/module.h>
#include <linux/of_irq.h>
#include <linux/of_platform.h>
#include <linux/platform_device.h>
#include <linux/regmap.h>

static u16 reg[0x8000];
/* Fuer laden-test.py: 0 heisst Festwert */
static int akku_mv, ntc_mv;
static bool adc_stumm;	/* AUXADC wird nie fertig */
module_param(akku_mv, int, 0644);
module_param(ntc_mv, int, 0644);
module_param(adc_stumm, bool, 0644);

/*
 * Ladungszaehler: strom_ma fliesst dauernd (positiv: laden), "vor" spult Sekunden
 * mit einem Strom vor. Werte stehen erst nach dem Einfrieren in den Registern.
 */
static int strom_ma;
static bool fg_stumm;	/* friert nie ein */
static bool fg_steht;	/* Zaehler und Uhr laufen nicht */
static s64 fg_uas, fg_ms;
static ktime_t fg_stand;

static void fg_lauf(void)
{
	ktime_t jetzt = ktime_get_boottime();
	s64 ms = ktime_ms_delta(jetzt, fg_stand);

	fg_stand = ktime_add_ms(fg_stand, ms);
	if (fg_steht)
		return;
	fg_ms += ms;
	fg_uas += ms * strom_ma;
}

static int strom_setzen(const char *text, const struct kernel_param *kp)
{
	fg_lauf();
	return param_set_int(text, kp);
}
static const struct kernel_param_ops strom_ops = { .set = strom_setzen, .get = param_get_int };
module_param_cb(strom_ma, &strom_ops, &strom_ma, 0644);
module_param(fg_stumm, bool, 0644);
module_param(fg_steht, bool, 0644);

static int vor_setzen(const char *text, const struct kernel_param *kp)
{
	int s, ma;

	if (sscanf(text, "%d %d", &s, &ma) != 2)
		return -EINVAL;
	fg_ms += s * 1000LL;
	fg_uas += s * 1000LL * ma;
	return 0;
}
static const struct kernel_param_ops vor_ops = { .set = vor_setzen };
module_param_cb(vor, &vor_ops, NULL, 0200);

/* Zaehler faengt neu an, wie nach leerem Akku */
static int null_setzen(const char *text, const struct kernel_param *kp)
{
	fg_ms = 0;
	fg_uas = 0;
	return 0;
}
static const struct kernel_param_ops null_ops = { .set = null_setzen };
module_param_cb(fg_null, &null_ops, NULL, 0200);

static void fg_schreib(unsigned int v)
{
	u32 n;

	reg[0xd0a / 2] = v & 0x7fff;
	if (!(v & 1) || fg_stumm)
		return;
	fg_lauf();
	n = div_s64(fg_uas * 100, 38147);
	reg[0xd14 / 2] = n;
	reg[0xd16 / 2] = n >> 16;
	n = div_s64(fg_ms, 500);
	reg[0xd3c / 2] = n;
	reg[0xd3e / 2] = n >> 16 & 0x3fff;
	reg[0xd8a / 2] = strom_ma * 100000 / 76294;
	reg[0xd0a / 2] |= 0x8000;
}

/*
 * Zubehoererkennung: "leitung" ist der Zustand der Mikrofonleitung (0 an
 * Masse, 1 Mikrofon, 3 offen). Eine Aenderung meldet der PMIC nur bei
 * eingeschalteter Einheit. taste_mv: Spannung am ADC
 */
static int leitung = 3, taste_mv, pmic_irq;

static int leitung_setzen(const char *text, const struct kernel_param *kp)
{
	int ret = param_set_int(text, kp);

	if (ret || !(reg[0x250a / 2] & 1))
		return ret;
	reg[0x2520 / 2] |= 1;
	reg[MT6358_AUD_TOP_INT_STATUS0 / 2] |= BIT(5);
	reg[MT6358_TOP_INT_STATUS0 / 2] |= BIT(MT6358_AUD_TOP);
	return irq_set_irqchip_state(pmic_irq, IRQCHIP_STATE_PENDING, true);
}
static const struct kernel_param_ops leitung_ops = { .set = leitung_setzen, .get = param_get_int };
module_param_cb(leitung, &leitung_ops, &leitung, 0644);
module_param(taste_mv, int, 0644);

static int lies(void *c, unsigned int a, unsigned int *v)
{
	*v = reg[a / 2];
	if (a == 0x1088 && akku_mv)
		*v = 0x8000 | (akku_mv * 32768 / 5400);
	if (a == 0x108e && ntc_mv)
		*v = 0x8000 | (ntc_mv * 4096 / 3600);
	/* Kanal 5 */
	if (a == 0x1092 && taste_mv)
		*v = 0x8000 | (taste_mv * 4096 / 1800);
	if (a == 0x2524)
		*v = (reg[0x250a / 2] & 1 ? leitung : 3) << 6;
	if (adc_stumm && a >= 0x1088 && a < 0x1088 + 96)
		*v = 0;
	return 0;
}

static int schreib(void *c, unsigned int a, unsigned int v)
{
	if (a == 0xd0a) {
		fg_schreib(v);
		return 0;
	}
	pr_info("pmic-test: 0x%04x: 0x%04x -> 0x%04x\n", a, reg[a / 2], v);
	reg[a / 2] = v;
	/* Schreiben loescht. Solange die Einheit meldet, bleibt der Status */
	if (a == 0x2520 && (v & 0x100))
		reg[a / 2] &= ~1;
	if (a == MT6358_AUD_TOP_INT_STATUS0) {
		reg[a / 2] = reg[0x2520 / 2] & 1 ? BIT(5) : 0;
		if (!reg[a / 2])
			reg[MT6358_TOP_INT_STATUS0 / 2] &= ~BIT(MT6358_AUD_TOP);
	}
	/* Statusregister folgen den Stellregistern */
	if (a == MT6358_BUCK_VGPU_CON0)
		reg[MT6358_BUCK_VGPU_DBG1 / 2] = v & 1;
	if (a == MT6358_LDO_VSRAM_GPU_CON0)
		reg[MT6358_LDO_VSRAM_GPU_DBG1 / 2] = v & 1;
	if (a == MT6358_LDO_VSRAM_CON3)
		reg[MT6358_LDO_VSRAM_GPU_DBG0 / 2] = (v & 0x7f) << 8;
	return 0;
}

static const struct regmap_config konf = {
	.reg_bits = 16, .val_bits = 16, .reg_stride = 2, .max_register = 0xfffe,
	.reg_read = lies, .reg_write = schreib, .fast_io = false,
};

static int start(struct platform_device *p)
{
	struct regmap *m;
	int i, ret;

	/* GPU-Regler aus und auf 750 mV: vsram_gpu bliebe sonst ohne den Koppler, der hier fehlt, auf den 762,5 mV des Bootloaders */
	reg[MT6358_SWCID / 2] = 0x6610;
	reg[MT6358_TOP_RST_MISC / 2] = 0x1225;	/* wie vom Bootloader am Tablet */
	reg[MT6358_BUCK_VGPU_ELR0 / 2] = 40;
	reg[MT6358_LDO_VSRAM_CON3 / 2] = 40;
	reg[MT6358_LDO_VSRAM_GPU_DBG0 / 2] = 40 << 8;
	/* UFS-Versorgung vemc wie vom Bootloader: an, 3,0 V (Selektor 3) */
	reg[MT6358_LDO_VEMC_CON0 / 2] = 1;
	reg[MT6358_LDO_VEMC_CON1 / 2] = 0x8000;
	reg[MT6358_VEMC_ANA_CON0 / 2] = 3 << 8;
	/* Funkeinheit wie unter Android: vcn18 1,8 V, vcn33 3,3 V, hier alle aus */
	reg[MT6358_VCN18_ANA_CON0 / 2] = 0xc00;
	reg[MT6358_VCN33_ANA_CON0 / 2] = 0x100;
	/* microSD wie unter Android ohne Karte: vmch und vmc aus, 2,9 V eingestellt */
	reg[MT6358_VMCH_ANA_CON0 / 2] = 2 << 8;
	reg[MT6358_VMC_ANA_CON0 / 2] = 10 << 8;
	/* Kameras: vsim1 1,8 V */
	reg[MT6358_VSIM1_ANA_CON0 / 2] = 4 << 8;
	/* AUXADC: alle Ergebnisse sofort fertig, Akku 4,4 V, sonst Mitte */
	for (i = 0; i < 48; i++)
		reg[0x1088 / 2 + i] = 0x8000 | 0x800;
	reg[0x1088 / 2] = 0x8000 | 26700;
	fg_stand = ktime_get_boottime();
	m = devm_regmap_init(&p->dev, NULL, NULL, &konf);
	if (IS_ERR(m))
		return PTR_ERR(m);
	ret = devm_of_platform_populate(&p->dev);
	pmic_irq = of_irq_get(p->dev.of_node->child, 0);
	return ret;
}

static const struct of_device_id ids[] = { { .compatible = "test,pwrap" }, { } };
MODULE_DEVICE_TABLE(of, ids);
static struct platform_driver treiber = {
	.probe = start, .driver = { .name = "pwrap-test", .of_match_table = ids },
};
module_platform_driver(treiber);
MODULE_DESCRIPTION("Simulierter PMIC");
MODULE_LICENSE("GPL");
