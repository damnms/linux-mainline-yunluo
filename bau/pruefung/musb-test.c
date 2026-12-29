// SPDX-License-Identifier: GPL-2.0-only
/*
 * Fuer usb-host-test.py: ein Tongeraet abziehen, waehrend es spielt. Das Geraet gibt es nicht, nur seine
 * Auftraege an den Controller. Gemessen wird, wie lange der Treiber zum Abbrechen braucht.
 * Vorher die Rolle "host" setzen. Das Laden schlaegt immer fehl, das Ergebnis steht im Kernel-Log.
 */
#include <linux/module.h>
#include <linux/platform_device.h>
#include <linux/pm_runtime.h>
#include <linux/usb.h>
#include <linux/usb/hcd.h>
#include "musb_core.h"
#include "musb_host.h"

#define AUFTRAEGE 5
#define PAKETE 8
#define LAENGE 392

static bool voll;	/* Register im RAM: der Puffer wird nie leer */
static bool steckt;	/* Geraet bleibt da */
module_param(voll, bool, 0);
module_param(steckt, bool, 0);

static void fertig(struct urb *urb) { }

static int ist_musb(struct device *dev, const void *data)
{
	return !strncmp(dev_name(dev), "musb-hdrc", 9);
}

static int __init musb_test_init(void)
{
	struct device *dev = bus_find_device(&platform_bus_type, NULL, NULL, ist_musb);
	struct usb_host_endpoint *ep = NULL;
	struct urb *urb[AUFTRAEGE] = {};
	struct usb_device *udev;
	unsigned long flags;
	struct musb *musb;
	int i, j, rc, n = 0;
	ktime_t anfang;
	s64 ms, laengste = 0, alle = 0;
	void __iomem *regs = NULL;
	void *puffer;

	if (!dev)
		return -ENODEV;
	musb = dev_get_drvdata(dev);
	puffer = kzalloc(PAKETE * LAENGE, GFP_KERNEL);
	ep = kzalloc(sizeof(*ep), GFP_KERNEL);
	if (!musb || !musb->is_host || !puffer || !ep) {
		pr_info("musb-test: Controller ist nicht Host\n");
		goto ende;
	}
	udev = usb_alloc_dev(musb->hcd->self.root_hub, &musb->hcd->self, 1);
	if (!udev)
		goto ende;
	udev->speed = USB_SPEED_HIGH;
	udev->devnum = 5;
	ep->desc.bLength = USB_DT_ENDPOINT_SIZE;
	ep->desc.bDescriptorType = USB_DT_ENDPOINT;
	ep->desc.bEndpointAddress = 1;
	ep->desc.bmAttributes = USB_ENDPOINT_XFER_ISOC;
	ep->desc.wMaxPacketSize = cpu_to_le16(LAENGE);
	ep->desc.bInterval = 1;
	INIT_LIST_HEAD(&ep->urb_list);
	ep->enabled = 1;
	udev->ep_out[1] = ep;
	udev->state = USB_STATE_CONFIGURED;	/* usb_set_device_state() will eine Konfiguration */

	/* Wie nach dem Anstecken: der Root-Hub ist wach */
	pm_runtime_get_sync(&musb->hcd->self.root_hub->dev);
	spin_lock_irqsave(&musb->lock, flags);
	musb->port1_status |= USB_PORT_STAT_CONNECTION | USB_PORT_STAT_ENABLE | USB_PORT_STAT_HIGH_SPEED;
	musb->is_active = 1;
	spin_unlock_irqrestore(&musb->lock, flags);

	for (i = 0; i < AUFTRAEGE; i++) {
		urb[i] = usb_alloc_urb(PAKETE, GFP_KERNEL);
		if (!urb[i])
			break;
		urb[i]->dev = udev;
		urb[i]->pipe = usb_sndisocpipe(udev, 1);
		urb[i]->transfer_buffer = puffer;
		urb[i]->transfer_buffer_length = PAKETE * LAENGE;
		urb[i]->number_of_packets = PAKETE;
		urb[i]->interval = 1;
		urb[i]->complete = fertig;
		for (j = 0; j < PAKETE; j++) {
			urb[i]->iso_frame_desc[j].offset = j * LAENGE;
			urb[i]->iso_frame_desc[j].length = LAENGE;
		}
		rc = usb_submit_urb(urb[i], GFP_KERNEL);
		if (rc) {
			pr_info("musb-test: Auftrag %d: %d\n", i, rc);
			break;
		}
		n++;
	}
	msleep(20);

	if (!steckt) {
		spin_lock_irqsave(&musb->lock, flags);
		musb_root_disconnect(musb);
		spin_unlock_irqrestore(&musb->lock, flags);
	}
	for (i = 0; i < AUFTRAEGE; i++) {
		u16 csr = 0;

		if (!urb[i])
			continue;
		spin_lock_irqsave(&musb->lock, flags);
		if (ep->hcpriv) {
			struct musb_qh *qh = ep->hcpriv;

			regs = qh->hw_ep->regs;
			musb_ep_select(musb->mregs, qh->hw_ep->epnum);
			csr = musb_readw(qh->hw_ep->regs, MUSB_TXCSR);
			if (voll)
				musb_writew(qh->hw_ep->regs, MUSB_TXCSR, csr | MUSB_TXCSR_FIFONOTEMPTY);
		}
		spin_unlock_irqrestore(&musb->lock, flags);
		anfang = ktime_get();
		usb_kill_urb(urb[i]);
		ms = ktime_ms_delta(ktime_get(), anfang);
		laengste = max(laengste, ms);
		alle += ms;
		pr_info("musb-test: Auftrag %d csr %04x weg nach %lld ms, Status %d\n", i, csr, ms, urb[i]->status);
		usb_free_urb(urb[i]);
	}
	pr_info("musb-test: %d Auftraege, laengster %lld ms, zusammen %lld ms, Rest %d\n", n, laengste, alle, !!ep->hcpriv);
	if (voll && regs)	/* Fuer den naechsten Lauf */
		musb_writew(regs, MUSB_TXCSR, 0);
	if (steckt) {
		spin_lock_irqsave(&musb->lock, flags);
		musb_root_disconnect(musb);
		spin_unlock_irqrestore(&musb->lock, flags);
	}
	pm_runtime_put(&musb->hcd->self.root_hub->dev);
	udev->ep_out[1] = NULL;
	usb_put_dev(udev);
ende:
	kfree(ep);
	kfree(puffer);
	put_device(dev);
	return -ENODEV;
}
module_init(musb_test_init);
MODULE_DESCRIPTION("Test: Tongeraet abziehen, waehrend es spielt");
MODULE_LICENSE("GPL");
