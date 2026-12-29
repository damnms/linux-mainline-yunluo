// SPDX-License-Identifier: GPL-2.0-only
/*
 * Test: ein isochroner IN-Endpunkt, ein Paket je Mikrorahmen, wie der Ton zu einem USB-DAC mit 192 kHz.
 * Jedes Paket traegt eine laufende Nummer. Der PC zaehlt mit ton-zaehlen.c die leeren Mikrorahmen.
 */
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
module_param(laenge, int, 0600);
module_param(qos, int, 0600);
module_param(doppelt, bool, 0600);
module_param(schlange, uint, 0600);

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

static void aus(struct ton *t)
{
	if (!t->an)
		return;
	t->an = false;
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
	return usb_assign_descriptors(f, fs_desc, hs_desc, NULL, NULL);
}

static void ton_unbind(struct usb_configuration *c, struct usb_function *f)
{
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
