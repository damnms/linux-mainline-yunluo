// SPDX-License-Identifier: GPL-2.0-only
/*
 * Bricht isochrone Auftraege am echten USB-Controller von zwei Kernen zugleich ab und schaltet danach den Endpunkt aus,
 * jede vierte Runde sofort wie usb_set_interface(). Ohne Geraet sendet er nichts, der Interrupt gibt also nichts zurueck.
 * Vorher die Rolle "host" setzen und 34 s warten: mainline/0236 fehlt, wenn das Tablet dabei neu startet.
 * Das Laden schlaegt immer fehl, das Ergebnis steht im Kernel-Log.
 */
#include <linux/kthread.h>
#include <linux/module.h>
#include <linux/platform_device.h>
#include <linux/pm_runtime.h>
#include <linux/usb.h>
#include <linux/usb/hcd.h>
#include "musb_core.h"
#include "musb_host.h"

#define N 8
#define L 192
static int sekunden = 20;
module_param(sekunden, int, 0);
static struct urb *u[N];
static atomic_t offen;
static struct completion los[2], aus[2];
static bool ende;

static void fertig(struct urb *urb) { atomic_dec(&offen); }

static int abbrecher(void *x)
{
	long k = (long)x, i;

	for (;;) {
		wait_for_completion(&los[k]);
		if (ende)
			break;
		for (i = k; i < N; i += 2)
			usb_unlink_urb(u[i]);
		complete(&aus[k]);
	}
	complete(&aus[k]);
	return 0;
}

static int ist_musb(struct device *dev, const void *data) { return !strncmp(dev_name(dev), "musb-hdrc", 9); }

static int __init abbruch_init(void)
{
	struct device *dev = bus_find_device(&platform_bus_type, NULL, NULL, ist_musb);
	struct usb_host_endpoint *ep;
	struct usb_device *udev;
	struct musb *musb;
	unsigned long flags, bis;
	int i, j, r, runden = 0, rest = 0, haengt = 0, fehler = 0, ohne = 0, sofort = 0;
	struct task_struct *t;

	if (!dev)
		return -ENODEV;
	musb = dev_get_drvdata(dev);
	if (!musb || !musb->is_host) {
		pr_info("musb-abbruch-test: nicht Host\n");
		goto raus;
	}
	ep = kzalloc(sizeof(*ep), GFP_KERNEL);
	udev = usb_alloc_dev(musb->hcd->self.root_hub, &musb->hcd->self, 1);
	udev->speed = USB_SPEED_HIGH;
	udev->devnum = 5;
	ep->desc.bLength = USB_DT_ENDPOINT_SIZE;
	ep->desc.bDescriptorType = USB_DT_ENDPOINT;
	ep->desc.bEndpointAddress = 1;
	ep->desc.bmAttributes = USB_ENDPOINT_XFER_ISOC;
	ep->desc.wMaxPacketSize = cpu_to_le16(288);
	ep->desc.bInterval = 1;
	INIT_LIST_HEAD(&ep->urb_list);
	ep->enabled = 1;
	udev->ep_out[1] = ep;
	udev->state = USB_STATE_CONFIGURED;
	pm_runtime_get_sync(&musb->hcd->self.root_hub->dev);
	spin_lock_irqsave(&musb->lock, flags);
	musb->port1_status |= USB_PORT_STAT_CONNECTION | USB_PORT_STAT_ENABLE | USB_PORT_STAT_HIGH_SPEED;
	musb->is_active = 1;
	spin_unlock_irqrestore(&musb->lock, flags);
	msleep(200);
	for (i = 0; i < N; i++) {
		u[i] = usb_alloc_urb(8, GFP_KERNEL);
		u[i]->dev = udev;
		u[i]->pipe = usb_sndisocpipe(udev, 1);
		u[i]->transfer_buffer = usb_alloc_coherent(udev, 8 * L, GFP_KERNEL, &u[i]->transfer_dma);
		u[i]->transfer_flags = URB_NO_TRANSFER_DMA_MAP;
		u[i]->transfer_buffer_length = 8 * L;
		u[i]->number_of_packets = 8;
		u[i]->interval = 1;
		u[i]->complete = fertig;
		for (j = 0; j < 8; j++) {
			u[i]->iso_frame_desc[j].offset = j * L;
			u[i]->iso_frame_desc[j].length = L;
		}
	}
	for (r = 0; r < 2; r++) {
		init_completion(&los[r]);
		init_completion(&aus[r]);
		t = kthread_create(abbrecher, (void *)(long)r, "abbruch%d", r);
		kthread_bind(t, r ? 6 : 2);
		wake_up_process(t);
	}
	bis = jiffies + sekunden * HZ;
	while (time_before(jiffies, bis) && rest + haengt + fehler < 5) {
		atomic_set(&offen, N);
		for (i = 0; i < N; i++)
			if (usb_submit_urb(u[i], GFP_KERNEL)) {
				atomic_dec(&offen);
				fehler++;
			}
		if (!READ_ONCE(ep->hcpriv))
			ohne++;
		usleep_range(10, 200);
		for (r = 0; r < 2; r++)
			complete(&los[r]);
		/* Wie usb_set_interface(): Endpunkt abschalten, sobald seine Liste leer ist, die Rueckgaben laufen noch */
		if (runden % 4 == 3) {
			unsigned long frist = jiffies + HZ;

			while (!list_empty_careful(&ep->urb_list) && time_before(jiffies, frist))
				cpu_relax();
			musb->hcd->driver->endpoint_disable(musb->hcd, ep);
			sofort++;
		}
		for (r = 0; r < 2; r++)
			wait_for_completion(&aus[r]);
		for (i = 0; i < 1000 && (atomic_read(&offen) || READ_ONCE(ep->hcpriv)); i++)
			usleep_range(50, 100);
		if (atomic_read(&offen))
			haengt++;
		if (READ_ONCE(ep->hcpriv))
			rest++;
		if (runden++ & 1)
			musb->hcd->driver->endpoint_disable(musb->hcd, ep);
	}
	ende = true;
	for (r = 0; r < 2; r++) {
		complete(&los[r]);
		wait_for_completion(&aus[r]);
	}
	msleep(100);
	pr_info("musb-abbruch-test: %d Runden, %d Auftrag abgelehnt, %d Abbruch haengt, %d Endpunkt belegt, %d ohne Schlange, %d sofort abgeschaltet\n",
		runden, fehler, haengt, rest, ohne, sofort);
	for (i = 0; i < N; i++) {
		usb_kill_urb(u[i]);
		usb_free_coherent(udev, 8 * L, u[i]->transfer_buffer, u[i]->transfer_dma);
		usb_free_urb(u[i]);
	}
	spin_lock_irqsave(&musb->lock, flags);
	musb_root_disconnect(musb);
	spin_unlock_irqrestore(&musb->lock, flags);
	pm_runtime_put(&musb->hcd->self.root_hub->dev);
	udev->ep_out[1] = NULL;
	usb_put_dev(udev);
	kfree(ep);
raus:
	put_device(dev);
	return -ENODEV;
}
module_init(abbruch_init);
MODULE_DESCRIPTION("Test: Abbrechen isochroner Auftraege");
MODULE_LICENSE("GPL");
