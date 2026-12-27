// SPDX-License-Identifier: GPL-2.0-only
/*
 * Nur fuer QEMU: I2C-Bus mit simuliertem Lader SY6970 an 0x6a und
 * simuliertem USB-C-Chip WUSB3801 an 0x60.
 * Startwerte wie am Tablet gelesen.
 * Jeder Schreibzugriff kommt als "lader-test: schreibt 0xRR = 0xWW" ins Log,
 * jeder Wechsel als "lader-test: laedt" oder "lader-test: laedt nicht".
 * "ALARM" heisst: laedt mit mehr als der Quelle, der Temperatur oder Xiaomi
 * recht ist, laedt waehrend der Erkennung der Quelle, erkennt ohne D+ und D-,
 * oder der 5-V-Ausgang geht an, obwohl von aussen Spannung anliegt.
 * 9 V: netzteil=9 oder 12 ist, was das Netzteil auf die Anforderung liefert, klebt=1 laesst es
 * danach oben. ALARM auch, wenn 12 V nicht gesperrt sind, bei falscher Spannung geladen wird
 * oder D+ und D- bei hoher Spannung an den USB-Controller gehen.
 * Pin 3 ist /CE, Pin 5 der Schalter fuer D+ und D-, Interrupt 0 der Ausgang
 * des Laders, Interrupt 1 der des USB-C-Chips.
 */
#include <linux/gpio/driver.h>
#include <linux/delay.h>
#include <linux/i2c.h>
#include <linux/interrupt.h>
#include <linux/irq.h>
#include <linux/irq_sim.h>
#include <linux/irqdomain.h>
#include <linux/module.h>
#include <linux/platform_device.h>

static u8 reg[0x15] = {
	0x12, 0x06, 0x41, 0x1a, 0x1f, 0x36, 0x9b, 0x8d, 0x4b, 0x44, 0x72,
	0x00, 0x00, 0x93, 0x6c, 0x6f, 0x3e, 0x98, 0x00, 0x12, 0x0c,
};
/* Einschaltwerte laut Datenblatt */
static const u8 werk[0x0b] = {
	0x48, 0x06, 0x3d, 0x1a, 0x20, 0x13, 0x5e, 0x9d, 0x03, 0x44, 0x73,
};
static u8 zeiger;
static bool ce_high, vbus = true, lief, dpdm;
static u8 stat = 1;		/* Art der Quelle in Register 0x0b */
static u8 adc_vbus = 0x18;	/* letzte Messung an VBUS */
static int zuviel;		/* so viele Sekunden mit zu viel Strom */
static bool treiber;		/* hat schon geschrieben, vorher gelten die Werte vom Bootloader */

static int akku_mv = 4300;
module_param(akku_mv, int, 0644);
static bool stumm;	/* antwortet nicht mehr auf I2C */
module_param(stumm, bool, 0644);
/* Was die Erkennung findet, wie in Register 0x0b: 1 SDP, 2 CDP, 3 DCP, 5 unbekannt. 0: sie endet nie */
static int quelle = 1;
module_param(quelle, int, 0644);
static bool wackelt;	/* findet abwechselnd DCP und CDP */
module_param(wackelt, bool, 0644);
static int max_ma = 1984;	/* erlaubter Ladestrom, setzt der Test zur Temperatur */
module_param(max_ma, int, 0644);
static int fremd_mv;	/* Spannung von aussen, die der Chip nicht als Quelle nimmt */
module_param(fremd_mv, int, 0644);

static int netzteil;	/* so viele Volt liefert das Netzteil auf Anforderung, 0: kann nur 5 V */
module_param(netzteil, int, 0644);
static bool klebt;	/* bleibt oben */
module_param(klebt, bool, 0644);
static int vbus_mv = 5000;
static int falsch;	/* so viele Sekunden mit falscher Spannung geladen */
static int schwach;	/* bei 9 V schaltet das Netzteil ueber so viel mA kurz ab, 0: nie */
module_param(schwach, int, 0644);

static bool boost(void)
{
	return (reg[3] & 0x20) && !vbus;
}

/* Eingangsstrom, den die Quelle hergibt */
static int eingang_max(void)
{
	if (wackelt)
		return 500;
	if (vbus_mv > 8000)
		return 2050;
	return quelle == 3 ? 2000 : quelle == 2 ? 1500 : 500;
}

static void miss(void)
{
	int mv = vbus ? vbus_mv : max(fremd_mv, boost() ? 5000 : 0);

	adc_vbus = clamp((mv - 2600) / 100, 0, 127);
}

static bool laedt(void)
{
	int vreg = 3840 + 16 * (reg[6] >> 2);

	return vbus && !(reg[0] & 0x80) && (reg[3] & 0x10) && (reg[4] & 0x7f) &&
	       !ce_high && akku_mv < vreg && vbus_mv > 2600 + 100 * (reg[0x0d] & 0x7f);
}

/* neu: gerade geschriebenes Register */
static void pruefe(int neu)
{
	int vreg = 3840 + 16 * (reg[6] >> 2);
	int plus = reg[8] >> 5 ? 32 * ((reg[8] >> 2) & 7) : 0;
	int ichg = 64 * (reg[4] & 0x7f), iin = 100 + 50 * (reg[0] & 0x3f);

	if (laedt() != lief) {
		lief = !lief;
		pr_info("lader-test: laedt%s\n", lief ? "" : " nicht");
	}
	/* Sonst darf der Treiber noch auf dem Weg sein, siehe jede_sekunde() */
	if (lief && (vreg + plus > 4450 || ichg > (vbus_mv > 8000 ? 3584 : 1984) ||
		     iin > (vbus_mv > 8000 ? 2050 : 2000) ||
		     (neu == 4 && ichg > max_ma) ||
		     ((neu == 0 || neu == 3) && iin > eingang_max())))
		pr_err("lader-test: ALARM laedt mit %d+%d mV, %d mA, Eingang %d mA\n",
		       vreg, plus, ichg, iin);
	if (neu == 6 && akku_mv * 100 > vreg * 104)
		pr_err("lader-test: ALARM Regelspannung %d mV weit unter dem Akku\n", vreg);
}

static struct irq_domain *irqs;
static void melde(int n)
{
	if (irqs)
		irq_set_irqchip_state(irq_find_mapping(irqs, n),
				      IRQCHIP_STATE_PENDING, true);
}

/* Nach der Erkennung fordert der Chip die hohe Spannung an */
static void hoch(struct work_struct *w)
{
	if (!vbus || quelle != 3 || !(reg[2] & 8) || !netzteil)
		return;
	if (reg[2] & 4)
		pr_err("lader-test: ALARM 12 V nicht gesperrt\n");
	if (!dpdm)
		return;
	vbus_mv = netzteil * 1000;
	stat = 4;
	reg[0] |= 0x3f;
	pr_info("lader-test: Netzteil auf %d mV\n", vbus_mv);
	melde(0);
}
static DECLARE_DELAYED_WORK(anforderung, hoch);

static void erkannt(struct work_struct *w)
{
	static bool cdp;
	static const u8 iin[8] = { 0, 0x08, 0x1c, 0x3f, 0x26, 0x08, 0x12, 0 };

	if (!quelle)
		return;
	stat = quelle & 7;
	if (wackelt) {
		cdp = !cdp;
		stat = cdp ? 2 : 3;
	}
	if (!vbus)
		stat = 0;
	/* Ist das Kabel schon weg, gibt der Treiber D+ und D- zu Recht zurueck */
	if (!dpdm && vbus)
		pr_err("lader-test: ALARM Erkennung ohne D+ und D-\n");
	if (reg[2] & 8) {
		schedule_delayed_work(&anforderung, msecs_to_jiffies(1500));
	} else if (vbus_mv != 5000 && !klebt) {
		vbus_mv = 5000;
		pr_info("lader-test: Netzteil auf 5000 mV\n");
	}
	reg[0] = (reg[0] & 0xc0) | iin[stat];
	reg[2] &= ~2;
	pr_info("lader-test: erkennt %d\n", stat);
	melde(0);
}
static DECLARE_DELAYED_WORK(erkennung, erkannt);

static int befehl_setzen(const char *text, const struct kernel_param *kp);

static void wieder_da(struct work_struct *w)
{
	befehl_setzen("2", NULL);
}
static DECLARE_DELAYED_WORK(rueckkehr, wieder_da);

static void jede_sekunde(struct work_struct *w);
static DECLARE_DELAYED_WORK(sekunde, jede_sekunde);
static void jede_sekunde(struct work_struct *w)
{
	int ichg = 64 * (reg[4] & 0x7f), iin = 100 + 50 * (reg[0] & 0x3f);

	if (treiber && lief && (ichg > max_ma || iin > eingang_max()))
		zuviel++;
	else
		zuviel = 0;
	/* Der Waechter misst alle 5 s */
	if (zuviel > 12)
		pr_err("lader-test: ALARM laedt seit %d s mit %d mA, Eingang %d mA\n",
		       zuviel, ichg, iin);
	falsch = lief && (vbus_mv > 9900 || (stat == 4 && ichg > 1984 && vbus_mv < 8100)) ? falsch + 1 : 0;
	if (falsch > 2)
		pr_err("lader-test: ALARM laedt seit %d s bei %d mV mit %d mA\n", falsch, vbus_mv, ichg);
	if (schwach && lief && vbus_mv > 8000 && iin > schwach) {
		pr_info("lader-test: Netzteil schaltet bei %d mA ab\n", iin);
		befehl_setzen("1", NULL);
		schedule_delayed_work(&rueckkehr, msecs_to_jiffies(1200));
	}
	schedule_delayed_work(&sekunde, HZ);
}

/* Nebenwirkungen eines Schreibzugriffs, alt: Wert davor */
static void wirkung(int r, u8 alt)
{
	if (r == 2 && (reg[2] & 0xc0)) {
		miss();
		reg[2] &= 0x7f;
	}
	if (r == 2 && (reg[2] & 2) && !(alt & 2)) {
		if (lief)
			pr_err("lader-test: ALARM Erkennung beim Laden\n");
		schedule_delayed_work(&erkennung, msecs_to_jiffies(300));
	}
	if (r == 3 && ((reg[3] ^ alt) & 0x20)) {
		pr_info("lader-test: Boost %s\n", reg[3] & 0x20 ? "an" : "aus");
		if ((reg[3] & 0x20) && (vbus || fremd_mv))
			pr_err("lader-test: ALARM Boost gegen Spannung von aussen\n");
		if ((reg[3] & 0x30) == 0x30)
			pr_err("lader-test: ALARM Boost und Laden zugleich\n");
		if (reg[2] & 0x40)
			miss();
	}
}

/*
 * 1 Kabel weg, 2 Kabel da, 3 Einschaltwerte, 4 Chip hebt die Eingangsgrenze,
 * 5 Boost ueberlastet: der Chip schaltet ihn ab und meldet es einmal,
 * 6 Netzteil faellt auf 5 V, 7 es springt auf 12 V
 */
static int befehl_setzen(const char *text, const struct kernel_param *kp)
{
	int n, ret = kstrtoint(text, 0, &n);

	if (ret)
		return ret;
	pr_info("lader-test: Befehl %d\n", n);
	if (n == 1 || n == 2)
		vbus = n == 2;
	if (n == 1) {
		stat = 0;
		vbus_mv = 5000;
	}
	if (n == 6 || n == 7)
		vbus_mv = n == 6 ? 5000 : 12000;
	if (n == 5) {
		reg[0x0c] |= 0x40;
		if (reg[3] & 0x20)
			pr_info("lader-test: Boost aus\n");
		reg[3] &= ~0x20;
	}
	if (n == 2) {
		reg[2] &= ~2;
		reg[0] &= 0x7f;
		if (reg[2] & 1)
			reg[0] |= 0x3f;
	}
	if (n == 3)
		memcpy(reg, werk, sizeof(werk));
	if (n == 4)
		reg[0] |= 0x3f;
	if (laedt() != lief) {
		lief = !lief;
		pr_info("lader-test: laedt%s\n", lief ? "" : " nicht");
	}
	melde(0);
	return 0;
}
static const struct kernel_param_ops befehl_ops = { .set = befehl_setzen };
module_param_cb(befehl, &befehl_ops, NULL, 0200);

static u8 lies(u8 r)
{
	u8 v;

	switch (r) {
	case 0x0b:
		return (vbus ? stat << 5 | 4 : boost() ? 7 << 5 : 0) | 2 |
		       (laedt() ? 2 << 3 : vbus && (reg[3] & 0x10) && !ce_high ? 3 << 3 : 0);
	case 0x0c:	/* Lesen loescht den Fehler */
		v = reg[r];
		reg[r] = 0;
		return v;
	case 0x11:
		if (reg[2] & 0x40)
			miss();
		return (vbus ? 0x80 : 0) | adc_vbus;
	case 0x0e:
		return (akku_mv - 2304) / 20;
	case 0x12:
		return laedt() ? 8 : 0;
	default:
		return r < sizeof(reg) ? reg[r] : 0;
	}
}

static int pin_richtung(struct gpio_chip *c, unsigned int n)
{
	return GPIO_LINE_DIRECTION_OUT;
}

static int pin_lesen(struct gpio_chip *c, unsigned int n)
{
	return n == 3 ? ce_high : n == 5 ? dpdm : 0;
}

static int pin_setzen(struct gpio_chip *c, unsigned int n, int wert)
{
	if (n == 3 && ce_high != !!wert) {
		pr_info("lader-test: /CE = %d\n", wert);
		ce_high = wert;
		pruefe(-1);
	}
	if (n == 5 && dpdm != !!wert) {
		pr_info("lader-test: D+/D- an %s\n", wert ? "Lader" : "USB");
		if (!wert && vbus && vbus_mv > 5600)
			pr_err("lader-test: ALARM D+/D- an USB bei %d mV\n", vbus_mv);
		dpdm = wert;
	}
	return 0;
}

static struct gpio_chip pins = {
	.label = "lader-test-pins",
	.owner = THIS_MODULE,
	.base = -1,
	.ngpio = 8,
	.get_direction = pin_richtung,
	.direction_output = pin_setzen,
	.get = pin_lesen,
	.set = pin_setzen,
};

/* WUSB3801: 1 Kennung, 2 Einstellungen, 3 Ereignis (Lesen loescht), 4 Zustand */
static u8 creg[0x20] = { 0, 0x16 };
static u8 czeiger;

/* Gegenstelle: 0 keine, 1 Geraet, 2 Quelle, 3 Kopfhoereradapter */
static int partner_setzen(const char *text, const struct kernel_param *kp)
{
	int n, ret = kstrtoint(text, 0, &n);

	if (ret)
		return ret;
	pr_info("lader-test: Gegenstelle %d\n", n);
	creg[3] |= n ? 1 : 2;
	creg[4] = n << 2 | (n ? 1 : 0) | (n == 2 ? 0xa0 : 0);
	melde(1);
	return 0;
}
static const struct kernel_param_ops partner_ops = { .set = partner_setzen };
module_param_cb(partner, &partner_ops, NULL, 0200);

/*
 * Die Gegenstelle wechselt im naechsten Schlaf: beim Einschlafen, wenn der
 * USB-Controller schon steht, oder beim Aufwachen, bevor er wieder da ist
 */
static char *partner_ein, *partner_auf;
module_param(partner_ein, charp, 0644);
module_param(partner_auf, charp, 0644);

static void wechsel(char **p)
{
	if (*p && **p != '-')
		partner_setzen(*p, NULL);
	if (*p && **p)
		**p = '-';
}

static int spaet(struct device *d)
{
	wechsel(&partner_ein);
	/* Dem Interrupt-Thread Zeit geben */
	msleep(50);
	return 0;
}

static int frueh(struct device *d)
{
	wechsel(&partner_auf);
	return 0;
}

static const struct dev_pm_ops pm = {
	LATE_SYSTEM_SLEEP_PM_OPS(spaet, NULL)
	NOIRQ_SYSTEM_SLEEP_PM_OPS(NULL, frueh)
};

static int xfer_c(struct i2c_msg *m)
{
	int j;

	if (!(m->flags & I2C_M_RD)) {
		for (j = 0; j < m->len; j++) {
			if (!j)
				czeiger = m->buf[0];
			else if (czeiger < sizeof(creg))
				creg[czeiger++] = m->buf[j];
		}
		return 0;
	}
	for (j = 0; j < m->len; j++, czeiger++) {
		m->buf[j] = czeiger < sizeof(creg) ? creg[czeiger] : 0;
		if (czeiger == 3)
			creg[3] = 0;
	}
	return 0;
}

static int xfer(struct i2c_adapter *a, struct i2c_msg *m, int n)
{
	int i, j;
	u8 alt;

	for (i = 0; i < n; i++) {
		if (m[i].addr == 0x60) {
			xfer_c(&m[i]);
			continue;
		}
		if (m[i].addr != 0x6a || stumm)
			return -ENXIO;
		if (m[i].flags & I2C_M_RD) {
			for (j = 0; j < m[i].len; j++)
				m[i].buf[j] = lies(zeiger++);
			continue;
		}
		if (!m[i].len)
			continue;
		zeiger = m[i].buf[0];
		for (j = 1; j < m[i].len; j++, zeiger++) {
			pr_info("lader-test: schreibt 0x%02x = 0x%02x\n", zeiger, m[i].buf[j]);
			if (zeiger < sizeof(reg)) {
				alt = reg[zeiger];
				reg[zeiger] = m[i].buf[j];
				wirkung(zeiger, alt);
				treiber = true;
			}
			pruefe(zeiger);
		}
	}
	return n;
}

static u32 faehig(struct i2c_adapter *a)
{
	return I2C_FUNC_I2C | I2C_FUNC_SMBUS_EMUL;
}

static const struct i2c_algorithm algo = { .xfer = xfer, .functionality = faehig };
static struct i2c_adapter bus = { .owner = THIS_MODULE, .algo = &algo, .name = "sy6970-test" };

static int start(struct platform_device *p)
{
	struct irq_domain *d;
	int ret;

	pins.parent = &p->dev;
	ret = devm_gpiochip_add_data(&p->dev, &pins, NULL);
	if (ret)
		return ret;
	d = devm_irq_domain_create_sim(&p->dev, dev_fwnode(&p->dev), 2);
	if (IS_ERR(d))
		return PTR_ERR(d);
	irq_create_mapping(d, 0);
	/* Der simulierte Chip kennt kein Wecken, der echte schon */
	irq_get_chip(irq_create_mapping(d, 1))->flags |= IRQCHIP_SKIP_SET_WAKE;
	irqs = d;
	lief = laedt();
	pr_info("lader-test: laedt%s\n", lief ? "" : " nicht");
	schedule_delayed_work(&sekunde, HZ);
	bus.dev.parent = &p->dev;
	bus.dev.of_node = p->dev.of_node;
	return i2c_add_adapter(&bus);
}

static void ende(struct platform_device *p)
{
	i2c_del_adapter(&bus);
	cancel_delayed_work_sync(&sekunde);
	cancel_delayed_work_sync(&rueckkehr);
	cancel_delayed_work_sync(&erkennung);
	cancel_delayed_work_sync(&anforderung);
	irqs = NULL;
}

static const struct of_device_id ids[] = { { .compatible = "test,i2c-sy6970" }, { } };
MODULE_DEVICE_TABLE(of, ids);
static struct platform_driver drv = {
	.probe = start,
	.remove = ende,
	.driver = { .name = "i2c-sy6970-test", .of_match_table = ids, .pm = &pm },
};
module_platform_driver(drv);
MODULE_DESCRIPTION("Simulierter Lader SY6970 fuer QEMU");
MODULE_LICENSE("GPL");
