// SPDX-License-Identifier: GPL-2.0-only
/* Nur fuer QEMU: SPI-Controller mit simuliertem NT36523 dahinter. */
#include <linux/firmware.h>
#include <linux/interrupt.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/spi/spi.h>
#include <linux/unaligned.h>
#include <linux/vmalloc.h>
#include <linux/workqueue.h>

#define EV 0x2fe00
static int fehlstarts = 1;
module_param(fehlstarts, int, 0444);

static u8 *ram;
static u32 seite;
static int irq, zaehler;
static struct device *geraet;

/* Adressen und Laengen stammen aus dem Xiaomi-Verfahren (touch/pruefung). */
static const struct { u32 bin, ram, len; } teil[] = {
	{ 0x200, 0, 75516 }, { 0x22000, 0x20000, 46680 },
	{ 0, 0x2b658, 256 }, { 0x100, 0x2b758, 256 },
};

static bool firmware_gut(void)
{
	const struct firmware *f;
	bool gut = true;
	int i;

	if (request_firmware_direct(&f, "novatek_nt36523_L83_fw01.bin", geraet))
		return false;
	for (i = 0; i < ARRAY_SIZE(teil); i++)
		if (memcmp(ram + teil[i].ram, f->data + teil[i].bin, teil[i].len)) {
			pr_err("chip-test: Teil %d falsch\n", i);
			gut = false;
		}
#define PRUEF(was, bed) do { if (!(bed)) { pr_err("chip-test: " was " falsch\n"); gut = false; } } while (0)
	PRUEF("ILM-Ziel", get_unaligned_le24(ram + 0x3f128) == 0);
	PRUEF("ILM-Laenge", get_unaligned_le24(ram + 0x3f118) == 75515);
	PRUEF("ILM-Summe", !memcmp(ram + 0x3f100, f->data + 0x18, 4));
	PRUEF("DLM-Ziel", get_unaligned_le24(ram + 0x3f12c) == 0x20000);
	PRUEF("DLM-Laenge", get_unaligned_le24(ram + 0x3f130) == 46679);
	PRUEF("DLM-Summe", !memcmp(ram + 0x3f104, f->data + 0x1c, 4));
	PRUEF("Kopie zum zweiten Chip", ram[0x3f7e8] == 0x69);
	PRUEF("Summenpruefung", ram[0x3f30e] & 0x80);
	PRUEF("Firmware-Befehl", ram[EV + 0x50] == 0xae);
	PRUEF("Zustand vorher", ram[EV + 0x60] == 0);
	release_firmware(f);
	return gut;
}

static void finger(u8 *p, int id, int x, int y)
{
	p[0] = id << 3 | 2;
	p[1] = x >> 4;
	p[2] = y >> 4;
	p[3] = (x & 15) << 4 | (y & 15);
	p[4] = 9;
	p[5] = 50;
}

static void melde(struct work_struct *w)
{
	u8 *p = ram + EV, s = 0;
	int i;

	memset(p, 0, 65);
	if (zaehler < 3)
		finger(p, 1, 100 + zaehler * 10, 1990);
	if (zaehler == 1 || zaehler == 2)
		finger(p + 6, 2, 1199, 5);
	for (i = 0; i < 64; i++)
		s += p[i];
	p[64] = -s + (zaehler == 4);	/* Meldung 4 hat eine falsche Summe */
	if (zaehler++ < 6) {
		irq_set_irqchip_state(irq, IRQCHIP_STATE_PENDING, true);
		schedule_delayed_work(to_delayed_work(w), HZ);
	}
}
static DECLARE_DELAYED_WORK(arbeit, melde);

static int transfer(struct spi_controller *c, struct spi_device *d, struct spi_transfer *t)
{
	const u8 *tx = t->tx_buf;
	u8 *rx = t->rx_buf;
	u32 a;

	if (tx[0] == 0xff) {
		seite = tx[1] << 15 | tx[2] << 7;
	} else if (tx[0] & 0x80) {
		a = seite | (tx[0] & 0x7f);
		if (a + t->len < 0x80000)
			memcpy(ram + a, tx + 1, t->len - 1);
		if (a == 0x3f0fe && tx[1] == 0x69)
			memset(ram, 0, 0x3f000);
		if (a == 0x3f10d && tx[1] == 1) {
			if (fehlstarts-- > 0) {
				pr_info("chip-test: absichtlicher Fehlstart\n");
			} else if (firmware_gut()) {
				static const u8 info[] = { 0x21, 0xde, 32, 50, 1200 >> 8, 1200 & 255, 2000 >> 8, 2000 & 255 };

				pr_info("chip-test: Firmware vollstaendig\n");
				ram[EV + 0x60] = 0xa1;
				memcpy(ram + EV + 0x78, info, sizeof(info));
				zaehler = 0;
				schedule_delayed_work(&arbeit, 12 * HZ);
			}
		}
	} else if (rx) {
		a = seite | tx[0];
		memset(rx, 0xee, 2);
		if (a + t->len < 0x80000)
			memcpy(rx + 2, ram + a, t->len - 2);
	}
	return 0;
}

static int start(struct platform_device *p)
{
	struct spi_controller *c = devm_spi_alloc_host(&p->dev, 0);

	if (!c)
		return -ENOMEM;
	geraet = &p->dev;
	irq = platform_get_irq(p, 0);
	if (irq < 0)
		return irq;
	ram = vzalloc(0x80000);
	if (!ram)
		return -ENOMEM;
	memcpy(ram + 0x3f004, (u8[]){ 0x20, 0xff, 0xff, 0x23, 0x65, 0x03 }, 6);
	c->dev.of_node = p->dev.of_node;
	c->num_chipselect = 1;
	c->mode_bits = SPI_CPOL | SPI_CPHA;
	c->transfer_one = transfer;
	return devm_spi_register_controller(&p->dev, c);
}

static const struct of_device_id ids[] = { { .compatible = "test,spi-nt36523" }, { } };
MODULE_DEVICE_TABLE(of, ids);
static struct platform_driver treiber = {
	.probe = start,
	.driver = { .name = "spi-nt36523-test", .of_match_table = ids, .suppress_bind_attrs = true },
};
builtin_platform_driver(treiber);
MODULE_DESCRIPTION("Simulierter Touch-Chip");
MODULE_LICENSE("GPL");
