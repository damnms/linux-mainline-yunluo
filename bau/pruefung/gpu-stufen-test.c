// SPDX-License-Identifier: GPL-2.0-only
/*
 * Nur fuer QEMU: die echten Takt-, Regler- und Panfrost-Quellen schalten GPU-Stufen um, ohne GPU.
 * Die Taktregister liegen im RAM (qemu/stufen-test.py). Dieses Modul haengt an den rwmmio-
 * Tracepoints, bildet SET/CLR nach und schreibt jeden Schreibzugriff ins Log. Zusammen mit
 * "pmic-test" aus pwrap-test.c steht dort die genaue Reihenfolge von Takt und Spannung.
 * Parameter last: 1 = GPU beschaeftigt, 0 = GPU frei (laesst sie nach 50 ms einschlafen).
 */
#include <linux/mm.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_address.h>
#include <linux/vmalloc.h>
#include <trace/events/rwmmio.h>

#include <drm/drm_drv.h>

/* Es gibt kein DRM-Geraet */
#define drm_dev_register(d, f) 0
#define drm_dev_unregister(d) do { } while (0)
#undef EXPORT_GPL_DEV_PM_OPS
#define EXPORT_GPL_DEV_PM_OPS(name) const struct dev_pm_ops name
#include "panfrost_device.c"
#include "panfrost_devfreq.c"

/* Der Rest von Panfrost: leer */
int panfrost_gpu_init(struct panfrost_device *p) { return 0; }
void panfrost_gpu_fini(struct panfrost_device *p) { }
void panfrost_gpu_power_on(struct panfrost_device *p) { }
void panfrost_gpu_power_off(struct panfrost_device *p) { }
int panfrost_gpu_soft_reset(struct panfrost_device *p) { return 0; }
void panfrost_gpu_suspend_irq(struct panfrost_device *p) { }
int panfrost_mmu_init(struct panfrost_device *p) { return 0; }
void panfrost_mmu_fini(struct panfrost_device *p) { }
void panfrost_mmu_reset(struct panfrost_device *p) { }
void panfrost_mmu_suspend_irq(struct panfrost_device *p) { }
int panfrost_jm_init(struct panfrost_device *p) { return 0; }
void panfrost_jm_fini(struct panfrost_device *p) { }
void panfrost_jm_reset_interrupts(struct panfrost_device *p) { }
void panfrost_jm_enable_interrupts(struct panfrost_device *p) { }
void panfrost_jm_suspend_irq(struct panfrost_device *p) { }
int panfrost_jm_is_idle(struct panfrost_device *p) { return 1; }
int panfrost_perfcnt_init(struct panfrost_device *p) { return 0; }
void panfrost_perfcnt_fini(struct panfrost_device *p) { }
void panfrost_perfcnt_reset(struct panfrost_device *p) { }
int panfrost_gem_init(struct panfrost_device *p) { return 0; }
void panfrost_gem_fini(struct panfrost_device *p) { }
#ifdef CONFIG_DEBUG_FS
int panfrost_gem_debugfs_init(struct drm_minor *m) { return 0; }
void panfrost_sched_debugfs_init(struct drm_minor *m) { }
#endif

#define FENSTER	0x3000		/* 0 topckgen, 0x1000 apmixedsys, 0x2000 mfgcfg */
static phys_addr_t basis;
static void __iomem *spiegel;
static struct panfrost_device *geraet;

static long versatz(const volatile void __iomem *a)
{
	unsigned long v = (unsigned long)a;
	phys_addr_t p;

	if (!is_vmalloc_addr((void *)v))
		return -1;
	p = PFN_PHYS(vmalloc_to_pfn((void *)v)) + offset_in_page(v);
	return p >= basis && p < basis + FENSTER ? p - basis : -1;
}

static u32 alt;
static void vor(void *d, unsigned long c, unsigned long c0, u64 w, u8 b, volatile void __iomem *a)
{
	long o = versatz(a);

	if (o >= 0)
		alt = __raw_readl(spiegel + (o & ~0xf));
}

static void nach(void *d, unsigned long c, unsigned long c0, u64 w, u8 b, volatile void __iomem *a)
{
	long o = versatz(a);

	if (o < 0)
		return;
	/* topckgen CFG_n: +0 Wert, +4 SET, +8 CLR; mfgcfg: 0 CON, 4 SET, 8 CLR */
	if (((o >= 0x40 && o < 0x140) || (o >= 0x2000 && o < 0x2010)) && (o & 0xc)) {
		u32 x = (o & 0xc) == 4 ? alt | (u32)w : alt & ~(u32)w;

		if ((o & 0xc) != 0xc) {
			__raw_writel(x, spiegel + (o & ~0xf));
			o &= ~0xf;
			w = x;
		}
	}
	pr_info("takt-test: 0x%04lx: 0x%08x\n", o, (u32)w);
}

static const char * const versorgung[] = { "mali", NULL };
static const struct panfrost_compatible daten = {
	.num_supplies = 1,
	.supply_names = versorgung,
	.pm_features = BIT(GPU_PM_RT) | BIT(GPU_PM_VREG_OFF),
	.adjust_opps = panfrost_mt6789_adjust_opps,
};

static int last_set(const char *v, const struct kernel_param *k)
{
	static bool an;
	bool neu;
	int r = kstrtobool(v, &neu);

	if (r || !geraet || neu == an)
		return r;
	an = neu;
	if (an) {
		r = pm_runtime_resume_and_get(geraet->base.dev);
		if (r)
			return r;
		panfrost_devfreq_record_busy(&geraet->pfdevfreq);
	} else {
		panfrost_devfreq_record_idle(&geraet->pfdevfreq);
		pm_runtime_mark_last_busy(geraet->base.dev);
		pm_runtime_put_autosuspend(geraet->base.dev);
	}
	pr_info("takt-test: last %d\n", an);
	return 0;
}
static const struct kernel_param_ops last_ops = { .set = last_set };
module_param_cb(last, &last_ops, NULL, 0200);

static int start(struct platform_device *p)
{
	struct panfrost_device *pf = devm_kzalloc(&p->dev, sizeof(*pf), GFP_KERNEL);
	int r;

	if (!pf)
		return -ENOMEM;
	pf->base.dev = &p->dev;
	platform_set_drvdata(p, pf);
	r = panfrost_device_init(pf);
	if (r)
		return r;
	geraet = pf;
	pr_info("takt-test: bereit\n");
	return 0;
}

static const struct of_device_id ids[] = { { .compatible = "test,gpu", .data = &daten }, { } };
MODULE_DEVICE_TABLE(of, ids);
static struct platform_driver treiber = {
	.probe = start,
	.driver = { .name = "gpu-stufen-test", .of_match_table = ids, .pm = pm_ptr(&panfrost_pm_ops) },
};

static int __init laden(void)
{
	struct device_node *n = of_find_compatible_node(NULL, NULL, "mediatek,mt6789-topckgen");
	struct resource r;
	int e;

	if (!n || of_address_to_resource(n, 0, &r))
		return -ENODEV;
	of_node_put(n);
	basis = r.start;
	spiegel = ioremap(basis, FENSTER);
	if (!spiegel)
		return -ENOMEM;
	e = register_trace_rwmmio_write(vor, NULL);
	e = e ?: register_trace_rwmmio_post_write(nach, NULL);
	return e ?: platform_driver_register(&treiber);
}
module_init(laden);
MODULE_DESCRIPTION("GPU-Stufen ohne GPU");
MODULE_LICENSE("GPL");
