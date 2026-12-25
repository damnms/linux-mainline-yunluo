// SPDX-License-Identifier: GPL-2.0-only
/*
 * Nur fuer QEMU: die echten ConnSys-Treiber schalten die Funkeinheit ein, ohne Funkeinheit.
 * treiber/pruefung.h lenkt ihr ioremap hierher. Adressen unter 1 GiB (Register) liegen in
 * eigenen Speicherseiten, topckgen, infracfg und SPM in denselben Seiten wie fuer Takt- und
 * Domain-Treiber. Jeder Schreibzugriff kommt als "conn-test: Adresse: Wert" ins Log.
 * Nachgebildet sind nur Antworten: Domain-Status, Busschutz, Chip- und Funkteil-Kennung.
 * Eine Firmware laeuft nicht. Parameter adie: Kennung des Funkteils.
 */
#include <linux/io.h>
#include <linux/mm.h>
#include <linux/module.h>
#include <linux/of_address.h>
#include <linux/vmalloc.h>
#include <linux/xarray.h>
#include <trace/events/rwmmio.h>

static uint adie = 0x6631;
module_param(adie, uint, 0644);

#define GRENZE	0x40000000UL
#define FENSTER	0x90000000UL	/* qemu/dts-bauen.py: STUFEN */
static const struct { phys_addr_t echt, hier; } gemeinsam[] = {
	{ 0x10000000, FENSTER }, { 0x1000c000, FENSTER + 0x1000 },
	{ 0x10006000, FENSTER + 0x4000 }, { 0x10001000, FENSTER + 0x5000 },
};
static DEFINE_XARRAY(seiten);
static DEFINE_MUTEX(sperre);

void __iomem *pruef_ioremap(phys_addr_t a, size_t n);
void __iomem *pruef_iomap(struct device_node *n, int i);
void pruef_iounmap(void __iomem *a);

static struct page *seite(unsigned long pfn)
{
	struct page *s = xa_load(&seiten, pfn);

	if (s)
		return s;
	s = alloc_page(GFP_KERNEL | __GFP_ZERO);
	if (!s)
		return NULL;
	set_page_private(s, pfn);
	xa_store(&seiten, pfn, s, GFP_KERNEL);
	return s;
}

void __iomem *pruef_ioremap(phys_addr_t a, size_t n)
{
	unsigned long v = a & PAGE_MASK, zahl = (PAGE_ALIGN(a + n) - v) >> PAGE_SHIFT, i;
	struct page **s;
	void *p = NULL;

	if (a >= GRENZE)
		return ioremap(a, n);
	for (i = 0; i < ARRAY_SIZE(gemeinsam); i++)
		if (v == gemeinsam[i].echt)
			return ioremap(gemeinsam[i].hier + (a - v), n);
	s = kcalloc(zahl, sizeof(*s), GFP_KERNEL);
	if (!s)
		return NULL;
	mutex_lock(&sperre);
	for (i = 0; i < zahl; i++) {
		s[i] = seite(PHYS_PFN(v) + i);
		if (!s[i])
			goto raus;
	}
	p = vmap(s, zahl, VM_MAP, PAGE_KERNEL);
raus:
	mutex_unlock(&sperre);
	kfree(s);
	return p ? (void __iomem *)p + (a - v) : NULL;
}
EXPORT_SYMBOL(pruef_ioremap);

void __iomem *pruef_iomap(struct device_node *n, int i)
{
	struct resource r;

	return of_address_to_resource(n, i, &r) ? NULL : pruef_ioremap(r.start, resource_size(&r));
}
EXPORT_SYMBOL(pruef_iomap);

void pruef_iounmap(void __iomem *a)
{
	vunmap((void *)((unsigned long)a & PAGE_MASK));
}
EXPORT_SYMBOL(pruef_iounmap);

/* Adresse, wie der Treiber sie meint; 0 = gehoert nicht hierher */
static phys_addr_t echt(const volatile void __iomem *a)
{
	unsigned long v = (unsigned long)a, i;
	phys_addr_t p;
	struct page *s;

	if (!is_vmalloc_addr((void *)v))
		return 0;
	p = PFN_PHYS(vmalloc_to_pfn((void *)v));
	for (i = 0; i < ARRAY_SIZE(gemeinsam); i++)
		if (p == gemeinsam[i].hier)
			return gemeinsam[i].echt + offset_in_page(v);
	if (!pfn_valid(PHYS_PFN(p)))
		return 0;
	s = pfn_to_page(PHYS_PFN(p));
	if (!page_private(s) || xa_load(&seiten, page_private(s)) != s)
		return 0;
	return PFN_PHYS(page_private(s)) + offset_in_page(v);
}

static void nach(void *d, unsigned long c, unsigned long c0, u64 w, u8 b, volatile void __iomem *a)
{
	static const u16 schutz[][3] = { { 0x2a0, 0x2a4, 0x228 }, { 0x2a8, 0x2ac, 0x258 } };
	phys_addr_t p = echt(a);
	void __iomem *basis = (void __iomem *)((unsigned long)a & PAGE_MASK);
	int i;

	if (!p)
		return;
	pr_info("conn-test: 0x%08llx: 0x%08x\n", p, (u32)w);
	if (p == 0x10006304) {
		u32 an = (w & 0xc) == 0xc ? BIT(1) : 0;

		__raw_writel(an, basis + 0x16c);
		__raw_writel(an, basis + 0x170);
	}
	for (i = 0; i < ARRAY_SIZE(schutz); i++) {
		u32 z = __raw_readl(basis + schutz[i][2]);

		if (p == 0x10001000 + schutz[i][0])
			__raw_writel(z | (u32)w, basis + schutz[i][2]);
		if (p == 0x10001000 + schutz[i][1])
			__raw_writel(z & ~(u32)w, basis + schutz[i][2]);
	}
	if (p == 0x180c6054)	/* Kennung des Funkteils lesen */
		__raw_writel(adie << 16, basis + 0x58);
}

static int __init laden(void)
{
	static const struct { u32 a, w; } start[] = {
		{ 0x180b1010, 0x100c0000 }, { 0x180b101c, 0x1 },
		{ 0x18002000, 0x8a00 }, { 0x18002004, 0x8a00 }, { 0x18002600, 0x1d1e },
	};
	int i;

	for (i = 0; i < ARRAY_SIZE(start); i++) {
		u32 __iomem *r = pruef_ioremap(start[i].a, 4);

		if (!r)
			return -ENOMEM;
		__raw_writel(start[i].w, r);
		pruef_iounmap(r);
	}
	return register_trace_rwmmio_post_write(nach, NULL);
}
module_init(laden);
MODULE_DESCRIPTION("ConnSys-Register ohne ConnSys");
MODULE_LICENSE("GPL");
