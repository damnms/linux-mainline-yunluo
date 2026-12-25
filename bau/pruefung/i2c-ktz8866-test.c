// SPDX-License-Identifier: GPL-2.0-only
/*
 * Nur fuer QEMU: I2C-Bus mit simuliertem ktz8866 an 0x11.
 * Startwerte wie unter Android gelesen, Licht an.
 * Jeder Schreibzugriff kommt als "ktz-test: schreibt 0xRR = 0xWW" ins Log.
 * Dazu die drei Pins HWEN, ENP, ENN (12, 150, 151): HWEN low loescht die
 * Register und der Chip antwortet nicht. "ALARM" heisst Bias-Ausgang an mit
 * falscher Spannung.
 */
#include <linux/gpio/driver.h>
#include <linux/i2c.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>

static u8 reg[0x16] = {
	[0x01] = 0x21, [0x02] = 0x70, [0x03] = 0xcd,
	[0x04] = 0x04, [0x05] = 0xd7,	/* 1724, Android-Stufe 818 */
	[0x08] = 0x4f, [0x09] = 0x9e, [0x0a] = 0x11,
	[0x0c] = 0x26, [0x0d] = 0x20, [0x0e] = 0x20,
	[0x10] = 0x80, [0x11] = 0x77, [0x14] = 0x44, [0x15] = 0xac,
};
static u8 zeiger;
static bool hwen = true;
static bool kaputt;	/* Chip nimmt neue Spannungen nicht an */
module_param(kaputt, bool, 0644);
/* Nur Platzhalter: andere Werte als die des Panels, die echten sind unbekannt */
static const u8 werk[0x16] = {
	[0x01] = 0x21, [0x02] = 0x01, [0x08] = 0x00, [0x09] = 0x18,
	[0x0c] = 0x24, [0x0d] = 0x1e, [0x0e] = 0x1e, [0x15] = 0x50,
};

static int pin_richtung(struct gpio_chip *c, unsigned int n)
{
	return GPIO_LINE_DIRECTION_OUT;
}

static int pin_lesen(struct gpio_chip *c, unsigned int n)
{
	return hwen;
}

static int pin_setzen(struct gpio_chip *c, unsigned int n, int wert)
{
	pr_info("ktz-test: Pin %u = %d\n", n, wert);
	if (n == 12) {
		if (hwen && !wert)
			memcpy(reg, werk, sizeof(reg));
		hwen = wert;
	}
	return 0;
}

static int pin_ausgang(struct gpio_chip *c, unsigned int n, int wert)
{
	return pin_setzen(c, n, wert);
}

static struct gpio_chip pins = {
	.label = "ktz-test-pins",
	.owner = THIS_MODULE,
	.base = -1,
	.ngpio = 160,
	.get_direction = pin_richtung,
	.direction_output = pin_ausgang,
	.get = pin_lesen,
	.set = pin_setzen,
};

static int xfer(struct i2c_adapter *a, struct i2c_msg *m, int n)
{
	int i, j;

	for (i = 0; i < n; i++) {
		if (m[i].addr != 0x11 || !hwen)
			return -ENXIO;
		if (m[i].flags & I2C_M_RD) {
			for (j = 0; j < m[i].len; j++, zeiger++)
				m[i].buf[j] = zeiger < sizeof(reg) ? reg[zeiger] : 0;
			continue;
		}
		if (!m[i].len)
			continue;
		zeiger = m[i].buf[0];
		for (j = 1; j < m[i].len; j++, zeiger++) {
			pr_info("ktz-test: schreibt 0x%02x = 0x%02x\n", zeiger, m[i].buf[j]);
			if (zeiger < sizeof(reg) && !(kaputt && zeiger >= 0x0c && zeiger <= 0x0e))
				reg[zeiger] = m[i].buf[j];
			if ((reg[9] & 6) && (reg[0xc] != 0x26 || reg[0xd] != 0x20 || reg[0xe] != 0x20))
				pr_err("ktz-test: ALARM Bias an mit %02x %02x %02x\n",
				       reg[0xc], reg[0xd], reg[0xe]);
		}
	}
	return n;
}

static u32 faehig(struct i2c_adapter *a)
{
	return I2C_FUNC_I2C | I2C_FUNC_SMBUS_EMUL;
}

static const struct i2c_algorithm algo = {
	.xfer = xfer,
	.functionality = faehig,
};

static struct i2c_adapter bus = {
	.owner = THIS_MODULE,
	.algo = &algo,
	.name = "ktz8866-test",
};

static int start(struct platform_device *p)
{
	struct device_node *np = of_get_child_by_name(p->dev.of_node, "pins");
	int ret;

	pins.parent = &p->dev;
	pins.fwnode = of_fwnode_handle(np);
	ret = devm_gpiochip_add_data(&p->dev, &pins, NULL);
	if (ret)
		return ret;
	bus.dev.parent = &p->dev;
	bus.dev.of_node = p->dev.of_node;
	return i2c_add_adapter(&bus);
}

static void ende(struct platform_device *p)
{
	i2c_del_adapter(&bus);
}

static const struct of_device_id ids[] = {
	{ .compatible = "test,i2c-ktz8866" },
	{ }
};
MODULE_DEVICE_TABLE(of, ids);

static struct platform_driver drv = {
	.probe = start,
	.remove = ende,
	.driver = { .name = "i2c-ktz8866-test", .of_match_table = ids },
};
module_platform_driver(drv);
MODULE_DESCRIPTION("Simulierter ktz8866 fuer QEMU");
MODULE_LICENSE("GPL");
