// SPDX-License-Identifier: GPL-2.0
/*
 * Test aid, not for mainline: shows what keeps the tablet from sleeping.
 *
 * Only reads the registers of clocks, power domains, and SPM. The snapshot
 * "kurz" comes from the last moment before the CPUs go idle in suspend-to-idle,
 * "danach" from the first moment after it. The parameter "sperren" asks the
 * firmware what blocks the deep states. "strom" reads the charge counter and
 * "pmic" compares the PMIC with the values the vendor expects in suspend.
 */
#include <linux/arm-smccc.h>
#include <linux/io.h>
#include <linux/module.h>
#include <linux/platform_device.h>
#include <linux/regmap.h>
#include <linux/soc/mediatek/mtk_sip_svc.h>
#include <linux/suspend.h>
#include <linux/vmalloc.h>
#include <trace/events/power.h>

#ifndef MTK_SIP_LPM_CONTROL	/* kernels without the mtk-lpm driver */
#define MTK_SIP_LPM_CONTROL	MTK_SIP_SMC_CMD(0x507)
#endif

static bool probe_only;
module_param_named(attrappe, probe_only, bool, 0444);
MODULE_PARM_DESC(attrappe, "use memory instead of the registers, for QEMU");

enum { TOPCK, INFRA, SPM, APMIXED, NUM_BASES };
static const phys_addr_t base_pa[NUM_BASES] = {
	[TOPCK] = 0x10000000, [INFRA] = 0x10001000,
	[SPM] = 0x10006000, [APMIXED] = 0x1000c000,
};

static void __iomem *base[NUM_BASES];
static void *fake[NUM_BASES];

struct reg { const char *name; u8 base; u16 ofs; };
static const struct reg regs[] = {
	/* Bit 0 is the enable bit, for usbpll it is bit 2 */
	{ "armpll_ll", APMIXED, 0x208 }, { "armpll_bl0", APMIXED, 0x218 },
	{ "ccipll", APMIXED, 0x258 }, { "mfgpll", APMIXED, 0x268 },
	{ "univpll", APMIXED, 0x308 }, { "apll1", APMIXED, 0x318 },
	{ "apll2", APMIXED, 0x32c }, { "mainpll", APMIXED, 0x340 },
	{ "msdcpll", APMIXED, 0x350 }, { "mmpll", APMIXED, 0x360 },
	{ "tvdpll", APMIXED, 0x380 }, { "mpll", APMIXED, 0x390 },
	{ "npupll", APMIXED, 0x3b4 }, { "usbpll", APMIXED, 0x3cc },
	/* A set bit is a clock that is off */
	{ "infra_cg0", INFRA, 0x90 }, { "infra_cg1", INFRA, 0x94 },
	{ "infra_cg2", INFRA, 0xac }, { "infra_cg3", INFRA, 0xc8 },
	{ "infra_cg4", INFRA, 0xe8 }, { "infra_cg5", INFRA, 0xd8 },
	/* Four muxes each, bit 7 of a byte is a mux that is off */
	{ "clk_cfg_0", TOPCK, 0x10 }, { "clk_cfg_1", TOPCK, 0x20 },
	{ "clk_cfg_2", TOPCK, 0x30 }, { "clk_cfg_3", TOPCK, 0x40 },
	{ "clk_cfg_4", TOPCK, 0x50 }, { "clk_cfg_5", TOPCK, 0x60 },
	{ "clk_cfg_6", TOPCK, 0x70 }, { "clk_cfg_7", TOPCK, 0x80 },
	{ "clk_cfg_8", TOPCK, 0x90 }, { "clk_cfg_9", TOPCK, 0xa0 },
	{ "clk_cfg_10", TOPCK, 0xb0 }, { "clk_cfg_11", TOPCK, 0xc0 },
	{ "clk_cfg_12", TOPCK, 0xd0 }, { "clk_cfg_13", TOPCK, 0xe0 },
	{ "clk_cfg_14", TOPCK, 0xf0 },
	{ "pwr_status", SPM, 0x16c }, { "pwr_status_2nd", SPM, 0x170 },
	{ "other_pwr", SPM, 0x178 }, { "subsys_idle", SPM, 0x160 },
	/* Who asks for 26 MHz, buses, and memory */
	{ "src_req", SPM, 0x0b8 }, { "src_mask", SPM, 0x0bc },
	{ "src_req_sta_0", SPM, 0x114 }, { "src_req_sta_1", SPM, 0x118 },
	{ "src_req_sta_2", SPM, 0x11c }, { "src_req_sta_4", SPM, 0x12c },
	{ "src_req_sta_3", SPM, 0x168 },
	{ "irq_sta", SPM, 0x128 }, { "wakeup_sta", SPM, 0x138 },
	{ "wakeup_ext", SPM, 0x13c }, { "md32pcm_sta", SPM, 0x190 },
	{ "md32pcm_pc", SPM, 0x194 }, { "cg_check", SPM, 0x1f4 },
	{ "dvfs_sta", SPM, 0x1f8 }, { "dvfs_opp", SPM, 0x1fc },
	{ "dvfs_level", SPM, 0x4a4 }, { "sw_flag_0", SPM, 0x600 },
	{ "sw_flag_1", SPM, 0x608 }, { "bk_wake_event", SPM, 0x634 },
	/* In periods of the 32 kHz clock */
	{ "bk_vtcxo", SPM, 0x638 }, { "bk_wake_misc", SPM, 0x63c },
	{ "bk_timer", SPM, 0x640 }, { "debug_0", SPM, 0x84c },
	{ "debug_1", SPM, 0x850 },
};

/* SPM results of every round, a suspend can need several */
struct round { u32 timer, vtcxo, event, debug; };
#define NUM_ROUNDS 32
static u32 snap[2][ARRAY_SIZE(regs)];
static struct round rounds[NUM_ROUNDS];
static unsigned int num_rounds;

static u32 rd(u8 b, u16 ofs)
{
	return readl_relaxed(base[b] + ofs);
}

static void take(u32 *to)
{
	int i;

	for (i = 0; i < ARRAY_SIZE(regs); i++)
		to[i] = rd(regs[i].base, regs[i].ofs);
}

static void on_suspend(void *data, const char *action, int val, bool start)
{
	if (val != (__force int)PM_SUSPEND_TO_IDLE)
		return;
	if (start && !strcmp(action, "suspend_enter")) {
		num_rounds = 0;
		return;
	}
	if (strcmp(action, "machine_suspend"))
		return;
	if (start) {
		if (!num_rounds)
			take(snap[0]);
		return;
	}
	if (!num_rounds)
		take(snap[1]);
	rounds[num_rounds % NUM_ROUNDS] = (struct round) {
		rd(SPM, 0x640), rd(SPM, 0x638), rd(SPM, 0x634), rd(SPM, 0x84c),
	};
	num_rounds++;
}

static int show(char *b, const u32 *v)
{
	int i, n = 0;

	for (i = 0; i < ARRAY_SIZE(regs); i++)
		n += scnprintf(b + n, PAGE_SIZE - n, "%s 0x%08x\n", regs[i].name, v[i]);
	return n;
}

static int get_snap(char *b, const struct kernel_param *kp)
{
	return show(b, kp->arg);
}

static int get_now(char *b, const struct kernel_param *kp)
{
	u32 *v = kmalloc(sizeof(snap[0]), GFP_KERNEL);
	int n;

	if (!v)
		return -ENOMEM;
	take(v);
	n = show(b, v);
	kfree(v);
	return n;
}

static int get_rounds(char *b, const struct kernel_param *kp)
{
	unsigned int i, n;

	n = scnprintf(b, PAGE_SIZE, "runden %u\n", num_rounds);
	for (i = 0; i < min(num_rounds, NUM_ROUNDS); i++)
		n += scnprintf(b + n, PAGE_SIZE - n,
			       "timer %u vtcxo %u event 0x%08x debug 0x%08x\n",
			       rounds[i].timer, rounds[i].vtcxo,
			       rounds[i].event, rounds[i].debug);
	return n;
}

static u32 ask(u32 func, u32 val1, u32 val2)
{
	struct arm_smccc_res res;

	if (probe_only)
		return 0;
	/* User 1: debugging of the SPM, action 4: read */
	arm_smccc_smc(MTK_SIP_LPM_CONTROL, 0xda010000 | func, 4, val1, val2,
		      0, 0, 0, &res);
	return res.a0;
}

/* Resources of the firmware: 26 MHz, system PLLs, memory */
static int get_blocks(char *b, const struct kernel_param *kp)
{
	static const char * const rc[] = { "bus26m", "syspll", "dram" };
	int i, j, n = 0;

	for (i = 0; i < ARRAY_SIZE(rc); i++) {
		n += scnprintf(b + n, PAGE_SIZE - n, "%s zahl %u block 0x%08x pruef 0x%08x cg",
			       rc[i], ask(6, i, 0), ask(8, i, 0), ask(7, i, 0));
		for (j = 0; j < 8; j++)
			n += scnprintf(b + n, PAGE_SIZE - n, " 0x%x", ask(10, i, j));
		n += scnprintf(b + n, PAGE_SIZE - n, "\n");
	}
	return n;
}

static struct regmap *pmic;
static DEFINE_MUTEX(lock);

/* Current, charge counter, and time, like the older module "messen" */
static int get_charge(char *b, const struct kernel_param *kp)
{
	u32 v = 0, c0, c1, cur, t0, t1;
	int i;

	if (!pmic)
		return -ENODEV;
	guard(mutex)(&lock);
	regmap_write(pmic, 0xd0a, 1);
	for (i = 0; i < 1000 && !(v & BIT(15)); i++)
		regmap_read(pmic, 0xd0a, &v);
	regmap_read(pmic, 0xd14, &c0);
	regmap_read(pmic, 0xd16, &c1);
	regmap_read(pmic, 0xd8a, &cur);
	regmap_read(pmic, 0xd3c, &t0);
	regmap_read(pmic, 0xd3e, &t1);
	regmap_write(pmic, 0xd0a, 8);
	for (i = 0; i < 1000 && (v & BIT(15)); i++)
		regmap_read(pmic, 0xd0a, &v);
	regmap_write(pmic, 0xd0a, 0);
	return sprintf(b, "%d %d %u\n", (s16)cur, (s32)(c1 << 16 | c0), t1 << 16 | t0);
}

static const struct { u16 reg, mask, val; const char *name; } pmic_want[] = {
#include "pmic-soll.h"
};

static int get_pmic(char *b, const struct kernel_param *kp)
{
	int i, n = 0;
	u32 v;

	if (!pmic)
		return -ENODEV;
	for (i = 0; i < ARRAY_SIZE(pmic_want); i++) {
		if (regmap_read(pmic, pmic_want[i].reg, &v))
			continue;
		if ((v & pmic_want[i].mask) != pmic_want[i].val)
			n += scnprintf(b + n, PAGE_SIZE - n, "%s 0x%x ist 0x%x soll 0x%x\n",
				       pmic_want[i].name, pmic_want[i].reg,
				       v & pmic_want[i].mask, pmic_want[i].val);
	}
	return n;
}

static const struct kernel_param_ops snap_ops = { .get = get_snap };
static const struct kernel_param_ops now_ops = { .get = get_now };
static const struct kernel_param_ops rounds_ops = { .get = get_rounds };
static const struct kernel_param_ops blocks_ops = { .get = get_blocks };
static const struct kernel_param_ops charge_ops = { .get = get_charge };
static const struct kernel_param_ops pmic_ops = { .get = get_pmic };
module_param_cb(kurz, &snap_ops, snap[0], 0444);
module_param_cb(danach, &snap_ops, snap[1], 0444);
module_param_cb(jetzt, &now_ops, NULL, 0444);
module_param_cb(runden, &rounds_ops, NULL, 0444);
module_param_cb(sperren, &blocks_ops, NULL, 0444);
module_param_cb(strom, &charge_ops, NULL, 0444);
module_param_cb(pmic, &pmic_ops, NULL, 0444);

static void unmap_all(void)
{
	int i;

	for (i = 0; i < NUM_BASES; i++) {
		if (probe_only)
			vfree(fake[i]);
		else if (base[i])
			iounmap(base[i]);
	}
}

static int __init schlafmess_init(void)
{
	struct device *d;
	int i, ret;

	if (!probe_only && !of_machine_is_compatible("mediatek,mt6789"))
		return -ENODEV;

	for (i = 0; i < NUM_BASES; i++) {
		if (probe_only) {
			fake[i] = vzalloc(PAGE_SIZE);
			base[i] = (void __iomem *)fake[i];
		} else {
			base[i] = ioremap(base_pa[i], PAGE_SIZE);
		}
		if (!base[i]) {
			ret = -ENOMEM;
			goto err;
		}
	}

	d = bus_find_device_by_name(&platform_bus_type, NULL, "10026000.pwrap");
	if (d) {
		pmic = dev_get_regmap(d, NULL);
		put_device(d);
	}

	ret = register_trace_suspend_resume(on_suspend, NULL);
	if (ret)
		goto err;
	return 0;
err:
	unmap_all();
	return ret;
}

static void __exit schlafmess_exit(void)
{
	unregister_trace_suspend_resume(on_suspend, NULL);
	tracepoint_synchronize_unregister();
	unmap_all();
}

module_init(schlafmess_init);
module_exit(schlafmess_exit);
MODULE_DESCRIPTION("Shows what keeps the tablet from sleeping");
MODULE_LICENSE("GPL");
