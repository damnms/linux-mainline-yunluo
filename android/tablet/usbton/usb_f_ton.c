// SPDX-License-Identifier: GPL-2.0-only
/*
 * Test: ein isochroner IN-Endpunkt, ein Paket je Mikrorahmen, wie der Ton zu einem USB-DAC mit 192 kHz.
 * Jedes Paket traegt eine laufende Nummer. Der PC zaehlt mit ton-zaehlen.c die leeren Mikrorahmen.
 * Mit qmu=1 sendet die Warteschlange des Controllers, aufgefuellt alle takt ms. Dieselben Register und Bloecke
 * wie im Treiber (drivers/usb/musb/mediatek.c), der die Warteschlange nur als Host benutzt.
 */
#include <linux/delay.h>
#include <linux/dma-mapping.h>
#include <linux/hrtimer.h>
#include <linux/module.h>
#include <linux/pm_qos.h>
#include <linux/slab.h>
#include <linux/usb/composite.h>
#include <asm/irq_regs.h>
#include "musb_core.h"

static int laenge = 192;
static int qos = -1;		/* erlaubte Aufwachzeit in us */
static bool doppelt;		/* FIFO doppelt gepuffert */
static uint schlange = 16;
static bool qmu;		/* Warteschlange des Controllers */
static uint takt = 1;		/* ms zwischen dem Auffuellen der Warteschlange, hoechstens 30 */
module_param(laenge, int, 0600);
module_param(qos, int, 0600);
module_param(doppelt, bool, 0600);
module_param(schlange, uint, 0600);
module_param(qmu, bool, 0600);
module_param(takt, uint, 0600);

static struct pm_qos_request qosreq;

struct ton {
	struct usb_function f;
	struct usb_ep *in;
	bool an;
	u32 nr;
	u8 fifosz;
	u8 epnr;
};

static struct usb_interface_descriptor alt0 = {
	.bLength = USB_DT_INTERFACE_SIZE,
	.bDescriptorType = USB_DT_INTERFACE,
	.bInterfaceClass = USB_CLASS_VENDOR_SPEC,
	.bInterfaceSubClass = 0x54,
	.bInterfaceProtocol = 0x4e,
};
static struct usb_interface_descriptor alt1 = {
	.bLength = USB_DT_INTERFACE_SIZE,
	.bDescriptorType = USB_DT_INTERFACE,
	.bAlternateSetting = 1,
	.bNumEndpoints = 1,
	.bInterfaceClass = USB_CLASS_VENDOR_SPEC,
	.bInterfaceSubClass = 0x54,
	.bInterfaceProtocol = 0x4e,
};
static struct usb_endpoint_descriptor fs_in = {
	.bLength = USB_DT_ENDPOINT_SIZE,
	.bDescriptorType = USB_DT_ENDPOINT,
	.bEndpointAddress = USB_DIR_IN,
	.bmAttributes = USB_ENDPOINT_XFER_ISOC,
	.wMaxPacketSize = cpu_to_le16(288),
	.bInterval = 1,
};
static struct usb_endpoint_descriptor hs_in = {
	.bLength = USB_DT_ENDPOINT_SIZE,
	.bDescriptorType = USB_DT_ENDPOINT,
	.bmAttributes = USB_ENDPOINT_XFER_ISOC,
	.wMaxPacketSize = cpu_to_le16(288),
	.bInterval = 1,
};
static struct usb_descriptor_header *fs_desc[] = {
	(void *)&alt0, (void *)&alt1, (void *)&fs_in, NULL
};
static struct usb_descriptor_header *hs_desc[] = {
	(void *)&alt0, (void *)&alt1, (void *)&hs_in, NULL
};

#define MERK 60
static struct { u32 us; u32 nr; int cpu; unsigned long pc, lr; char comm[16]; } merk[MERK];
static int merkn;
static ktime_t zuletzt;

static void notiere(struct ton *t)
{
	ktime_t jetzt = ktime_get();
	s64 us = ktime_us_delta(jetzt, zuletzt);
	struct pt_regs *r = get_irq_regs();

	zuletzt = jetzt;
	if (us < 230 || t->nr < 200 || merkn >= MERK)
		return;
	merk[merkn].us = us;
	merk[merkn].nr = t->nr;
	merk[merkn].cpu = smp_processor_id();
	merk[merkn].pc = r ? instruction_pointer(r) : 0;
	merk[merkn].lr = r ? r->regs[30] : 0;
	strscpy(merk[merkn].comm, current->comm);
	merkn++;
}

static void zeige(void)
{
	int i;

	for (i = 0; i < merkn; i++)
		pr_info("fton: spaet %u us bei %u kern %d %s %pS <- %pS\n", merk[i].us, merk[i].nr, merk[i].cpu,
			merk[i].comm, (void *)merk[i].pc, (void *)merk[i].lr);
	merkn = 0;
}

static void fertig(struct usb_ep *ep, struct usb_request *req)
{
	struct ton *t = req->context;

	if (!t->an || req->status) {
		kfree(req->buf);
		usb_ep_free_request(ep, req);
		return;
	}
	notiere(t);
	*(__le32 *)req->buf = cpu_to_le32(t->nr++);
	if (usb_ep_queue(ep, req, GFP_ATOMIC)) {
		kfree(req->buf);
		usb_ep_free_request(ep, req);
	}
}

static void puffer(struct ton *t, bool doppel)
{
	struct musb_ep *me = container_of(t->in, struct musb_ep, end_point);
	struct musb_hw_ep *hw = me->hw_ep;
	struct musb *musb = hw->musb;
	unsigned long flags;
	u8 alt, i, sz;
	u16 add;

	spin_lock_irqsave(&musb->lock, flags);
	alt = musb_readb(musb->mregs, MUSB_INDEX);
	for (i = 1; i < 4; i++) {
		musb_ep_select(musb->mregs, i);
		pr_info("fton: ep %d fifo tx %02x/%04x rx %02x/%04x\n", i, musb_readb(musb->mregs, MUSB_TXFIFOSZ),
			musb_readw(musb->mregs, MUSB_TXFIFOADD), musb_readb(musb->mregs, MUSB_RXFIFOSZ),
			musb_readw(musb->mregs, MUSB_RXFIFOADD));
	}
	musb_ep_select(musb->mregs, hw->epnum);
	sz = musb_readb(musb->mregs, MUSB_TXFIFOSZ);
	add = musb_readw(musb->mregs, MUSB_TXFIFOADD);
	/* Belegt den Speicher des RX-Endpunkts dahinter mit */
	musb_writeb(musb->mregs, MUSB_TXFIFOSZ, doppel ? sz | MUSB_FIFOSZ_DPB : sz & ~MUSB_FIFOSZ_DPB);
	hw->tx_double_buffered = doppel;
	pr_info("fton: hw ep %d fifo %02x -> %02x an %04x\n", hw->epnum, sz, musb_readb(musb->mregs, MUSB_TXFIFOSZ), add);
	musb_writeb(musb->mregs, MUSB_INDEX, alt);
	spin_unlock_irqrestore(&musb->lock, flags);
}

/* --- Warteschlange --- */
#define GPDS 256
struct gpd { __le32 info, next, buf, len; } __aligned(64);
static struct gpd *kette;
static u8 *daten;
static dma_addr_t kette_dma, daten_dma;
static unsigned int kopf, ende;
static struct hrtimer uhr;
static struct ton *qton;
static struct device *halter;
static u32 nachgefuellt, leergelaufen, kleinste;

static void reg(struct musb *musb, u32 r, u32 weg, u32 dazu)
{
	musb_writel(musb->mregs, r, (musb_readl(musb->mregs, r) & ~weg) | dazu);
}

static void auffuellen(struct musb *musb, struct ton *t, int n)
{
	u32 tq = 0xa00 + 0x10 * (n - 1);
	unsigned int frei;

	while (ende != kopf && !(le32_to_cpu(READ_ONCE(kette[ende].info)) & 1))
		ende = (ende + 1) % GPDS;
	frei = (kopf - ende + GPDS) % GPDS;
	if (nachgefuellt++) {
		if (!frei)
			leergelaufen++;
		kleinste = min(kleinste, frei);
	}
	while ((kopf + 1) % GPDS != ende) {
		unsigned int next = (kopf + 1) % GPDS;
		u32 l = clamp(laenge, 4, 288), w[4] = { 1, kette_dma + next * sizeof(*kette), daten_dma + kopf * 288, l };
		u8 sum = 0;
		int i;

		*(__le32 *)(daten + kopf * 288) = cpu_to_le32(t->nr++);
		for (i = 0; i < 4; i++)
			sum += w[i] + (w[i] >> 8) + (w[i] >> 16) + (w[i] >> 24);
		w[0] |= (u32)(u8)~sum << 8;
		kette[kopf].next = cpu_to_le32(w[1]);
		kette[kopf].buf = cpu_to_le32(w[2]);
		kette[kopf].len = cpu_to_le32(w[3]);
		dma_wmb();
		WRITE_ONCE(kette[kopf].info, cpu_to_le32(w[0]));
		kopf = next;
	}
	musb_writel(musb->mregs, tq, BIT(1));
	if (!(musb_readl(musb->mregs, tq) & BIT(15)))
		musb_writel(musb->mregs, tq, BIT(1));
}

static enum hrtimer_restart tick(struct hrtimer *h)
{
	struct musb_hw_ep *hw = container_of(qton->in, struct musb_ep, end_point)->hw_ep;
	unsigned long flags;

	spin_lock_irqsave(&hw->musb->lock, flags);
	auffuellen(hw->musb, qton, hw->epnum);
	spin_unlock_irqrestore(&hw->musb->lock, flags);
	hrtimer_forward_now(h, ms_to_ktime(clamp(takt, 1, 30)));
	return HRTIMER_RESTART;
}

static int qmu_an(struct ton *t)
{
	struct musb_hw_ep *hw = container_of(t->in, struct musb_ep, end_point)->hw_ep;
	struct musb *musb = hw->musb;
	int n = hw->epnum;
	unsigned long flags;

	memset(kette, 0, GPDS * sizeof(*kette));
	kopf = ende = nachgefuellt = leergelaufen = 0;
	kleinste = GPDS;
	qton = t;

	spin_lock_irqsave(&musb->lock, flags);
	musb_ep_select(musb->mregs, n);
	musb_writew(hw->regs, MUSB_TXCSR, MUSB_TXCSR_P_ISO | MUSB_TXCSR_DMAENAB | MUSB_TXCSR_MODE);
	musb->intrtxe &= ~BIT(n);
	musb_writew(musb->mregs, MUSB_INTRTXE, musb->intrtxe);
	reg(musb, 0x204, 0, 0x600);
	musb_writel(musb->mregs, 0xa00 + 0x10 * (n - 1) + 4, kette_dma);
	reg(musb, 0xb00, 0, BIT(n - 1));
	reg(musb, 0x800, 0, BIT(n + 15));
	reg(musb, 0x808, 0, BIT(n + 7));
	musb_writel(musb->mregs, 0xa00 + 0x10 * (n - 1), BIT(0));
	auffuellen(musb, t, n);
	pr_info("fton: qmu an, ep %d csr %x cpr %x\n", n, musb_readl(musb->mregs, 0xa00 + 0x10 * (n - 1)),
		musb_readl(musb->mregs, 0xa00 + 0x10 * (n - 1) + 8));
	spin_unlock_irqrestore(&musb->lock, flags);
	hrtimer_setup(&uhr, tick, CLOCK_MONOTONIC, HRTIMER_MODE_REL);
	hrtimer_start(&uhr, ms_to_ktime(clamp(takt, 1, 30)), HRTIMER_MODE_REL);
	return 0;
}

static void qmu_aus(struct ton *t)
{
	struct musb_hw_ep *hw;
	struct musb *musb;
	unsigned long flags;
	u32 tq;
	int i, n;

	if (!qton)
		return;
	hw = container_of(t->in, struct musb_ep, end_point)->hw_ep;
	musb = hw->musb;
	n = hw->epnum;
	tq = 0xa00 + 0x10 * (n - 1);
	hrtimer_cancel(&uhr);
	spin_lock_irqsave(&musb->lock, flags);
	pr_info("fton: qmu csr %x fehler ep %x q %x, %u-mal aufgefuellt, %u-mal leer, mindestens %u voll\n",
		musb_readl(musb->mregs, tq), musb_readl(musb->mregs, 0xcc0), musb_readl(musb->mregs, 0xcb0),
		nachgefuellt, leergelaufen, kleinste);
	musb_writel(musb->mregs, tq, BIT(2));
	for (i = 0; i < 1000 && musb_readl(musb->mregs, tq) & BIT(15); i++)
		udelay(1);
	pr_info("fton: qmu aus nach %d us\n", i);
	reg(musb, 0xb00, BIT(n - 1), 0);
	reg(musb, 0x800, BIT(n + 15), 0);
	reg(musb, 0x808, BIT(n + 7), 0);
	musb_writel(musb->mregs, tq + 4, 0);
	spin_unlock_irqrestore(&musb->lock, flags);
	qton = NULL;
}

static void aus(struct ton *t)
{
	if (!t->an)
		return;
	t->an = false;
	qmu_aus(t);
	usb_ep_disable(t->in);
	zeige();
	if (cpu_latency_qos_request_active(&qosreq))
		cpu_latency_qos_remove_request(&qosreq);
}

static int ton_set_alt(struct usb_function *f, unsigned int intf, unsigned int alt)
{
	struct ton *t = container_of(f, struct ton, f);
	struct usb_request *req;
	int i, rc;

	aus(t);
	if (!alt)
		return 0;
	rc = config_ep_by_speed(f->config->cdev->gadget, f, t->in);
	if (rc)
		return rc;
	puffer(t, doppelt);
	rc = usb_ep_enable(t->in);
	if (rc)
		return rc;
	if (qos >= 0)
		cpu_latency_qos_add_request(&qosreq, qos);
	t->an = true;
	t->nr = 0;
	if (qmu)
		return qmu_an(t);
	for (i = 0; i < schlange; i++) {
		req = usb_ep_alloc_request(t->in, GFP_ATOMIC);
		if (!req)
			break;
		req->buf = kzalloc(512, GFP_ATOMIC);
		req->length = clamp(laenge, 4, 288);
		req->context = t;
		req->complete = fertig;
		if (!req->buf) {
			usb_ep_free_request(t->in, req);
			break;
		}
		*(__le32 *)req->buf = cpu_to_le32(t->nr++);
		if (usb_ep_queue(t->in, req, GFP_ATOMIC)) {
			kfree(req->buf);
			usb_ep_free_request(t->in, req);
			break;
		}
	}
	pr_info("fton: laeuft, laenge %d qos %d doppelt %d, %d Auftraege\n", laenge, qos, doppelt, i);
	return 0;
}

static int ton_get_alt(struct usb_function *f, unsigned int intf)
{
	return container_of(f, struct ton, f)->an;
}

static void ton_disable(struct usb_function *f)
{
	aus(container_of(f, struct ton, f));
}

static int ton_bind(struct usb_configuration *c, struct usb_function *f)
{
	struct ton *t = container_of(f, struct ton, f);
	int id = usb_interface_id(c, f);

	if (id < 0)
		return id;
	alt0.bInterfaceNumber = id;
	alt1.bInterfaceNumber = id;
	t->in = usb_ep_autoconfig(c->cdev->gadget, &fs_in);
	if (!t->in)
		return -ENODEV;
	hs_in.bEndpointAddress = fs_in.bEndpointAddress;
	halter = container_of(t->in, struct musb_ep, end_point)->hw_ep->musb->controller;
	kette = dma_alloc_coherent(halter, GPDS * sizeof(*kette), &kette_dma, GFP_KERNEL);
	daten = dma_alloc_coherent(halter, GPDS * 288, &daten_dma, GFP_KERNEL);
	if (!kette || !daten)
		return -ENOMEM;
	return usb_assign_descriptors(f, fs_desc, hs_desc, NULL, NULL);
}

static void ton_unbind(struct usb_configuration *c, struct usb_function *f)
{
	dma_free_coherent(halter, GPDS * sizeof(*kette), kette, kette_dma);
	dma_free_coherent(halter, GPDS * 288, daten, daten_dma);
	usb_free_all_descriptors(f);
}

static void ton_free(struct usb_function *f)
{
	kfree(container_of(f, struct ton, f));
}

static void opts_release(struct config_item *item)
{
	usb_put_function_instance(container_of(to_config_group(item), struct usb_function_instance, group));
}

static struct configfs_item_operations opts_ops = { .release = opts_release };
static const struct config_item_type opts_type = { .ct_item_ops = &opts_ops, .ct_owner = THIS_MODULE };

static void ton_free_inst(struct usb_function_instance *fi)
{
	kfree(fi);
}

static struct usb_function_instance *ton_alloc_inst(void)
{
	struct usb_function_instance *fi = kzalloc(sizeof(*fi), GFP_KERNEL);

	if (!fi)
		return ERR_PTR(-ENOMEM);
	fi->free_func_inst = ton_free_inst;
	config_group_init_type_name(&fi->group, "", &opts_type);
	return fi;
}

static struct usb_function *ton_alloc(struct usb_function_instance *fi)
{
	struct ton *t = kzalloc(sizeof(*t), GFP_KERNEL);

	if (!t)
		return ERR_PTR(-ENOMEM);
	t->f.name = "ton";
	t->f.bind = ton_bind;
	t->f.unbind = ton_unbind;
	t->f.set_alt = ton_set_alt;
	t->f.get_alt = ton_get_alt;
	t->f.disable = ton_disable;
	t->f.free_func = ton_free;
	return &t->f;
}
DECLARE_USB_FUNCTION_INIT(ton, ton_alloc_inst, ton_alloc);
MODULE_DESCRIPTION("Test: isochroner Strom zum PC");
MODULE_LICENSE("GPL");
