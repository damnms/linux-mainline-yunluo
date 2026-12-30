// SPDX-License-Identifier: GPL-2.0-only
/*
 * Fuer usb-host-test.py: die Warteschlange (QMU) des USB-Controllers mit Tonauftraegen. Die Register liegen in QEMU im
 * RAM, ein Faden auf CPU 1 spielt die Hardware: ein Paket je Runde und Schlange. Ein zweiter ruft den Interrupt auf.
 * Setzt die Rolle "host", wenn sie noch nicht gilt. dauer=SEKUNDEN: Dauertest. Das Laden schlaegt immer fehl, das Ergebnis steht im Kernel-Log.
 */
#include <linux/delay.h>
#include <linux/kthread.h>
#include <linux/module.h>
#include <linux/platform_device.h>
#include <linux/sched/debug.h>
#include <linux/pm_runtime.h>
#include <linux/usb.h>
#include <linux/usb/hcd.h>
#include <linux/usb/role.h>
#include "musb_core.h"
#include "musb_host.h"

#define LAENGE 192
#define MAXURB 12

struct gpd { __le32 info, next, buf, len; };

static struct musb *musb;
static u32 jetzt[2][8];		/* Kette je Richtung und Endpunkt, 0: steht */
static atomic_t anstehend, fehler_bei = ATOMIC_INIT(-1);
static u32 err_tq, err_rq;
static int falsch, leer, gesendet, letzte;
static bool folge;		/* laufende Nummern pruefen */

static int rueck, dreher, nummer, summe_falsch, rest;
static bool weiter;

static int dauer;
module_param(dauer, int, 0);
MODULE_PARM_DESC(dauer, "Sekunden Dauertest: Anhalten und Starten waehrend der Rueckgaben");

static void merke(const char *was, u32 a, u32 b)
{
	if (falsch++ < 8)
		pr_info("qmu-test: FALSCH %s %x %x\n", was, a, b);
}

/* Ein Paket. rein: vom Geraet zum Host */
static void hw_paket(int rein, int n)
{
	u32 q = rein ? 0x810 + 0x10 * (n - 1) : 0xa00 + 0x10 * (n - 1), csr = musb_readl(musb->mregs, q);
	u32 an = musb_readl(musb->mregs, 0xb00);
	struct gpd *g;
	u32 info, len, i, sar;
	u8 sum = 0;

	/*
	 * Im RAM ueberschreibt ein Befehl den vorigen. Einen neuen Anfang zeigt deshalb die Adresse der Kette: Bit 0 heisst
	 * "schon uebernommen", der Treiber schreibt sie beim Anhalten auf 0 und beim Start neu.
	 */
	sar = musb_readl(musb->mregs, q + 4);
	if (csr & BIT(2) || !sar || !(an & BIT(rein ? n + 15 : n - 1))) {
		jetzt[rein][n] = 0;
		if (csr)
			musb_writel(musb->mregs, q, 0);
		return;
	}
	if (csr & 3) {
		if (!(sar & 1)) {
			jetzt[rein][n] = sar;
			musb_writel(musb->mregs, q + 8, sar);
			musb_writel(musb->mregs, q + 4, sar | 1);
		}
		musb_writel(musb->mregs, q, dauer ? 0 : BIT(15));
	}
	if (!jetzt[rein][n])
		return;

	g = phys_to_virt(jetzt[rein][n]);
	info = le32_to_cpu(READ_ONCE(g->info));
	if (!(info & 1)) {
		leer++;
		return;
	}
	for (i = 0; i < 16; i++)
		sum += ((u8 *)g)[i];
	if (sum != 0xff)
		merke("Pruefsumme", sum, info);
	len = rein ? info >> 16 : le32_to_cpu(g->len) & 0xffff;
	if (!rein && !len != !!(le32_to_cpu(g->len) & BIT(29)))
		merke("Leerpaket", len, le32_to_cpu(g->len));

	if (atomic_dec_if_positive(&fehler_bei) == 0) {
		atomic_set(&fehler_bei, -1);
		/* Die Kette steht jetzt, bis der Treiber sie neu startet */
		jetzt[rein][n] = 0;
		if (rein)
			err_rq = BIT(n + 7);
		else
			err_tq = BIT(n + 15);
		atomic_or(rein ? BIT(25) : BIT(27), &anstehend);
		return;
	}

	if (rein) {
		len = gesendet % 3 ? len : 8;	/* auch kurze */
		memset(phys_to_virt(le32_to_cpu(g->buf)), 0, len);
		*(int *)phys_to_virt(le32_to_cpu(g->buf)) = gesendet;
		g->len = cpu_to_le32(len);
	} else if (len) {
		int nr = *(int *)phys_to_virt(le32_to_cpu(g->buf));

		if (folge && nr != letzte + 1)
			merke("Reihenfolge", nr, letzte);
		letzte = nr;
	}
	gesendet++;
	jetzt[rein][n] = le32_to_cpu(g->next);
	smp_wmb();
	WRITE_ONCE(g->info, cpu_to_le32(info & ~1));
	musb_writel(musb->mregs, q + 8, jetzt[rein][n]);
	if (info & BIT(7))
		atomic_or(rein ? BIT(n + 7) : BIT(n - 1), &anstehend);
}

static int hw_faden(void *x)
{
	int r, n;

	while (!kthread_should_stop()) {
		unsigned long flags = 0;

		for (r = 0; r < 2; r++)
			for (n = 1; n < 8; n++) {
				if (dauer)
					spin_lock_irqsave(&musb->lock, flags);
				hw_paket(r, n);
				if (dauer)
					spin_unlock_irqrestore(&musb->lock, flags);
			}
		udelay(20);
		cond_resched();
	}
	return 0;
}

static int irq_faden(void *x)
{
	unsigned int runde = 0;

	while (!kthread_should_stop()) {
		u32 a = atomic_xchg(&anstehend, 0);
		unsigned long flags;

		/*
		 * Haelt der Treiber im Dauertest eine Richtung an, ueberschreibt er im RAM auch die Meldung der anderen, die
		 * Hardware loescht nur seine Bits. Deshalb ab und zu alle melden.
		 */
		if (dauer && ++runde % 16 == 0)
			a |= 0x7f7f;
		if (a) {
			musb_writel(musb->mregs, 0xc90, a & BIT(25) ? err_rq : 0);
			musb_writel(musb->mregs, 0xcb0, a & BIT(27) ? err_tq : 0);
			musb_writel(musb->mregs, 0xc00, a);
			musb_writel(musb->mregs, 0xa0, BIT(5));
			local_irq_save(flags);
			musb->isr(musb->nIrq, musb);
			local_irq_restore(flags);
			musb_writel(musb->mregs, 0xa0, 0);
			musb_writel(musb->mregs, 0xc00, 0);
		}
		if (dauer)
			usleep_range(5, 30);
		else
			usleep_range(200, 300);
	}
	return 0;
}

static void fuellen(struct urb *u)
{
	int j;

	if (usb_pipein(u->pipe))
		return;
	for (j = 0; j < u->number_of_packets; j++)
		*(int *)(u->transfer_buffer + u->iso_frame_desc[j].offset) = nummer++;
}

static void fertig(struct urb *u)
{
	int j;

	rueck++;
	if (u->status == 0 || u->status == -EXDEV)
		for (j = 0; j < u->number_of_packets; j++) {
			struct usb_iso_packet_descriptor *d = &u->iso_frame_desc[j];

			if (d->status)
				summe_falsch++;
			else if (usb_pipein(u->pipe)) {
				int nr = *(int *)(u->transfer_buffer + d->offset);

				if (folge && nr != letzte + 1)
					merke("Empfang", nr, letzte);
				letzte = nr;
				if (d->actual_length != (nr % 3 ? LAENGE : 8))
					merke("Laenge", d->actual_length, nr);
			} else if (d->actual_length != d->length)
				merke("gesendet", d->actual_length, d->length);
		}
	else
		dreher++;
	if (weiter && (u->status == 0 || u->status == -EXDEV)) {
		fuellen(u);
		if (usb_submit_urb(u, GFP_ATOMIC) && atomic_read(&u->reject) == 0)
			merke("nochmal", 0, 0);
	}
}

/* n Auftraege mit p Paketen. art: 0 abbrechen, 1 vorher einen einzeln, 2 Endpunkt abschalten, 3 Fehler */
static void lauf(struct usb_device *udev, const char *name, int rein, int n, int p, int ms, int art)
{
	struct usb_host_endpoint *ep = rein ? udev->ep_in[1] : udev->ep_out[1];
	struct urb *u[MAXURB];
	int i, j, vor = falsch;

	rueck = dreher = nummer = summe_falsch = gesendet = leer = 0; letzte = -1; weiter = true; folge = art != 3;
	for (i = 0; i < n; i++) {
		u[i] = usb_alloc_urb(p, GFP_KERNEL);
		u[i]->dev = udev;
		u[i]->pipe = rein ? usb_rcvisocpipe(udev, 1) : usb_sndisocpipe(udev, 1);
		u[i]->transfer_buffer = usb_alloc_coherent(udev, p * LAENGE, GFP_KERNEL, &u[i]->transfer_dma);
		u[i]->transfer_flags = URB_NO_TRANSFER_DMA_MAP;
		u[i]->transfer_buffer_length = p * LAENGE;
		u[i]->number_of_packets = p;
		u[i]->interval = 1;
		u[i]->complete = fertig;
		for (j = 0; j < p; j++) {
			u[i]->iso_frame_desc[j].offset = j * LAENGE;
			u[i]->iso_frame_desc[j].length = LAENGE;
		}
		fuellen(u[i]);
		if (usb_submit_urb(u[i], GFP_KERNEL))
			merke("Auftrag", i, 0);
	}
	if (!ep->hcpriv || !((struct musb_qh *)ep->hcpriv)->iso_queued)
		merke("ohne Schlange", 0, 0);
	leer = 0;
	msleep(ms);
	i = leer;
	if (art == 3) {
		atomic_set(&fehler_bei, 5);
		msleep(ms);
		if (summe_falsch != 1)
			merke("Fehlerpakete", summe_falsch, 1);
	}
	j = gesendet;
	if (art == 1) {
		folge = false;	/* der Kopf wird danach nochmal gesendet */
		usb_kill_urb(u[n / 2]);
		msleep(ms / 2);
		if (gesendet - j < 20)
			merke("steht nach Abbruch", gesendet, j);
	}
	weiter = folge = false;	/* beim Abbrechen springen die Nummern: der Rest faengt jeweils neu an */
	if (art == 2)
		musb->hcd->driver->endpoint_disable(musb->hcd, ep);
	for (j = 0; j < n; j++) {
		usb_kill_urb(u[j]);
		usb_free_coherent(udev, p * LAENGE, u[j]->transfer_buffer, u[j]->transfer_dma);
		usb_free_urb(u[j]);
	}
	rest = !!ep->hcpriv;
	if (rest)
		merke("Rest", 0, 0);
	pr_info("qmu-test: %s: %d Pakete, %d zurueck, %d abgebrochen, %d leere Runden, %s\n",
		name, gesendet, rueck, dreher, i, falsch == vor ? "gut" : "SCHLECHT");
}

/*
 * Dauertest: wie snd-usb-audio einen Strom starten, alle Auftraege abbrechen, waehrend der Interrupt andere zurueckgibt,
 * und danach den Endpunkt abschalten (das macht jeder Wechsel des Formats).
 */
struct strom {
	struct usb_device *udev;
	struct usb_host_endpoint *ep;
	struct urb *u[MAXURB];
	atomic_t offen, fertig;
	bool laeuft;
	int rein, runden, steht, haengt, rest;
};

static void strom_fertig(struct urb *u)
{
	struct strom *s = u->context;

	atomic_inc(&s->fertig);
	udelay(get_random_u32_below(20));
	if ((u->status == 0 || u->status == -EXDEV) && READ_ONCE(s->laeuft) && !usb_submit_urb(u, GFP_ATOMIC))
		return;
	atomic_dec(&s->offen);
}

static bool warte_auf(atomic_t *a, bool null)
{
	int i;

	for (i = 0; i < 20000; i++) {
		if (!atomic_read(a) == null)
			return true;
		usleep_range(20, 50);
	}
	return false;
}

static int strom_faden(void *x)
{
	struct strom *s = x;
	int i, j;

	while (!kthread_should_stop() && s->steht + s->haengt + s->rest < 5) {
		int n = 2 + get_random_u32_below(MAXURB - 1);

		atomic_set(&s->fertig, 0);
		atomic_set(&s->offen, n);
		WRITE_ONCE(s->laeuft, true);
		for (i = 0; i < n; i++) {
			struct urb *u = s->u[i];

			u->number_of_packets = 1 + get_random_u32_below(8);
			for (j = 0; j < u->number_of_packets; j++) {
				u->iso_frame_desc[j].offset = j * LAENGE;
				u->iso_frame_desc[j].length = LAENGE;
			}
			if (usb_submit_urb(u, GFP_KERNEL))
				atomic_dec(&s->offen);
		}
		if (!warte_auf(&s->fertig, false))
			s->steht++;
		usleep_range(0, get_random_u32_below(1500) + 1);
		WRITE_ONCE(s->laeuft, false);
		for (i = 0; i < n; i++)
			usb_unlink_urb(s->u[i]);
		if (!warte_auf(&s->offen, true)) {
			s->haengt++;
			for (i = 0; i < n; i++)
				usb_kill_urb(s->u[i]);
		}
		/* Der Treiber raeumt erst nach der letzten Rueckgabe auf */
		for (i = 0; i < 2000 && READ_ONCE(s->ep->hcpriv); i++)
			usleep_range(20, 50);
		if (READ_ONCE(s->ep->hcpriv) && !s->rest++)
			pr_info("qmu-test: %s, Runde %d: Endpunkt bleibt belegt\n", s->rein ? "rein" : "raus", s->runden);
		if (get_random_u32_below(2))
			musb->hcd->driver->endpoint_disable(musb->hcd, s->ep);
		s->runden++;
	}
	while (!kthread_should_stop())
		msleep(20);
	return 0;
}

static void dauertest(struct usb_device *udev)
{
	static struct strom s[2];
	struct task_struct *t[2];
	int r, i;

	for (r = 0; r < 2; r++) {
		s[r].udev = udev;
		s[r].rein = r;
		s[r].ep = r ? udev->ep_in[1] : udev->ep_out[1];
		for (i = 0; i < MAXURB; i++) {
			struct urb *u = usb_alloc_urb(8, GFP_KERNEL);

			u->dev = udev;
			u->pipe = r ? usb_rcvisocpipe(udev, 1) : usb_sndisocpipe(udev, 1);
			u->transfer_buffer = usb_alloc_coherent(udev, 8 * LAENGE, GFP_KERNEL, &u->transfer_dma);
			u->transfer_flags = URB_NO_TRANSFER_DMA_MAP;
			u->transfer_buffer_length = 8 * LAENGE;
			u->interval = 1;
			u->context = &s[r];
			u->complete = strom_fertig;
			s[r].u[i] = u;
		}
		t[r] = kthread_create(strom_faden, &s[r], "qmu-strom%d", r);
		kthread_bind(t[r], 2 + r);
		get_task_struct(t[r]);
		wake_up_process(t[r]);
	}
	for (i = 0; i < dauer; i++) {
		int alt[2] = { s[0].runden, s[1].runden };

		msleep(1000);
		for (r = 0; r < 2; r++) {
			struct musb_qh *qh;

			if (s[r].runden != alt[r] || s[r].steht + s[r].haengt + s[r].rest >= 5)
				continue;
			spin_lock_irq(&musb->lock);
			qh = s[r].ep->hcpriv;
			pr_info("qmu-test: %s steht in Runde %d: offen %d fertig %d leer %d, qh %d%s\n", r ? "rein" : "raus",
				s[r].runden, atomic_read(&s[r].offen), atomic_read(&s[r].fertig),
				list_empty(&s[r].ep->urb_list), !!qh, qh && qh->iso_queued ? " Schlange" : "");
			spin_unlock_irq(&musb->lock);
		}
	}
	for (r = 0; r < 2; r++) {
		kthread_stop(t[r]);
		put_task_struct(t[r]);
		for (i = 0; i < MAXURB; i++) {
			usb_free_coherent(udev, 8 * LAENGE, s[r].u[i]->transfer_buffer, s[r].u[i]->transfer_dma);
			usb_free_urb(s[r].u[i]);
		}
		falsch += s[r].steht + s[r].haengt + s[r].rest;
		pr_info("qmu-test: Dauertest %s: %d Runden, %d kein Ton, %d Abbruch haengt, %d Endpunkt belegt\n",
			r ? "rein" : "raus", s[r].runden, s[r].steht, s[r].haengt, s[r].rest);
	}
}

static int ist_musb(struct device *dev, const void *data)
{
	return !strncmp(dev_name(dev), "musb-hdrc", 9);
}

static struct usb_host_endpoint *endpunkt(int adresse)
{
	struct usb_host_endpoint *ep = kzalloc(sizeof(*ep), GFP_KERNEL);

	ep->desc.bLength = USB_DT_ENDPOINT_SIZE;
	ep->desc.bDescriptorType = USB_DT_ENDPOINT;
	ep->desc.bEndpointAddress = adresse;
	ep->desc.bmAttributes = USB_ENDPOINT_XFER_ISOC;
	ep->desc.wMaxPacketSize = cpu_to_le16(LAENGE);
	ep->desc.bInterval = 1;
	INIT_LIST_HEAD(&ep->urb_list);
	ep->enabled = 1;
	return ep;
}

static int __init qmu_test_init(void)
{
	struct device *dev = bus_find_device(&platform_bus_type, NULL, NULL, ist_musb);
	struct task_struct *hw, *irq;
	struct usb_device *udev;
	unsigned long flags;
	int i;

	if (!dev)
		return -ENODEV;
	musb = dev_get_drvdata(dev);
	if (musb && !musb->is_host) {
		struct usb_role_switch *sw = usb_role_switch_find_by_fwnode(dev_fwnode(dev->parent));

		if (!IS_ERR_OR_NULL(sw)) {
			usb_role_switch_set_role(sw, USB_ROLE_HOST);
			usb_role_switch_put(sw);
			msleep(500);
		}
	}
	if (!musb || !musb->is_host) {
		pr_info("qmu-test: Controller ist nicht Host\n");
		goto ende;
	}
	udev = usb_alloc_dev(musb->hcd->self.root_hub, &musb->hcd->self, 1);
	udev->speed = USB_SPEED_HIGH;
	udev->devnum = 5;
	udev->ep_out[1] = endpunkt(1);
	udev->ep_in[1] = endpunkt(0x81);
	udev->state = USB_STATE_CONFIGURED;

	pm_runtime_get_sync(&musb->hcd->self.root_hub->dev);
	spin_lock_irqsave(&musb->lock, flags);
	musb->port1_status |= USB_PORT_STAT_CONNECTION | USB_PORT_STAT_ENABLE | USB_PORT_STAT_HIGH_SPEED;
	musb->is_active = 1;
	spin_unlock_irqrestore(&musb->lock, flags);
	hw = kthread_create(hw_faden, NULL, "qmu-hw");
	kthread_bind(hw, 1);
	wake_up_process(hw);
	irq = kthread_create(irq_faden, NULL, "qmu-irq");
	kthread_bind(irq, 0);
	wake_up_process(irq);

	if (dauer) {
		dauertest(udev);
		goto aus;
	}
	lauf(udev, "Ton raus", 0, 12, 48, 400, 0);
	lauf(udev, "Ton rein", 1, 12, 48, 400, 0);
	lauf(udev, "lange Auftraege", 0, 3, 700, 600, 0);
	lauf(udev, "lange rein", 1, 3, 700, 600, 0);
	lauf(udev, "einer", 0, 1, 8, 100, 0);
	lauf(udev, "einzeln abbrechen", 0, 6, 40, 200, 1);
	lauf(udev, "einzeln rein", 1, 6, 40, 200, 1);
	lauf(udev, "Endpunkt aus", 0, 6, 40, 200, 2);
	lauf(udev, "Fehler raus", 0, 6, 40, 200, 3);
	lauf(udev, "Fehler rein", 1, 6, 40, 200, 3);
	for (i = 0; i < 6; i++)	/* gibt jede Schlange zurueck? */
		lauf(udev, "wiederholt", i & 1, 4, 16, 30, i % 3);
aus:
	pr_info("qmu-test: %s, %d Fehler\n", falsch ? "DURCHGEFALLEN" : "BESTANDEN", falsch);

	kthread_stop(hw);
	kthread_stop(irq);
	spin_lock_irqsave(&musb->lock, flags);
	musb_root_disconnect(musb);
	spin_unlock_irqrestore(&musb->lock, flags);
	pm_runtime_put(&musb->hcd->self.root_hub->dev);
	kfree(udev->ep_out[1]);
	kfree(udev->ep_in[1]);
	udev->ep_out[1] = udev->ep_in[1] = NULL;
	usb_put_dev(udev);
ende:
	put_device(dev);
	return -ENODEV;
}
module_init(qmu_test_init);
MODULE_DESCRIPTION("Test: Warteschlange des USB-Controllers");
MODULE_LICENSE("GPL");
