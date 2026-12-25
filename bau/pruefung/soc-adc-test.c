// SPDX-License-Identifier: GPL-2.0-only
/*
 * Nur fuer QEMU: Messwandler des SoC mit den Fuehlern auf der Platine.
 * mv: Spannung je Kanal, 900 mV sind 25 Grad. stumm: antwortet nicht.
 */
#include <linux/iio/iio.h>
#include <linux/module.h>
#include <linux/platform_device.h>

static int mv[5] = { 900, 900, 900, 900, 900 };
module_param_array(mv, int, NULL, 0644);
static bool stumm;
module_param(stumm, bool, 0644);

static int lies(struct iio_dev *d, const struct iio_chan_spec *c, int *val, int *val2, long m)
{
	if (stumm)
		return -ETIMEDOUT;
	*val = mv[c->channel];
	return IIO_VAL_INT;
}
static const struct iio_info info = { .read_raw = lies };

#define KANAL(n) { .type = IIO_VOLTAGE, .indexed = 1, .channel = n, \
		   .info_mask_separate = BIT(IIO_CHAN_INFO_PROCESSED) }
static const struct iio_chan_spec kanaele[] = { KANAL(0), KANAL(1), KANAL(2), KANAL(3), KANAL(4) };

static int start(struct platform_device *p)
{
	struct iio_dev *d = devm_iio_device_alloc(&p->dev, 0);

	if (!d)
		return -ENOMEM;
	d->name = "soc-adc-test";
	d->info = &info;
	d->channels = kanaele;
	d->num_channels = ARRAY_SIZE(kanaele);
	return devm_iio_device_register(&p->dev, d);
}

static const struct of_device_id ids[] = { { .compatible = "test,soc-adc" }, { } };
MODULE_DEVICE_TABLE(of, ids);
static struct platform_driver drv = {
	.probe = start,
	.driver = { .name = "soc-adc-test", .of_match_table = ids },
};
module_platform_driver(drv);
MODULE_DESCRIPTION("Simulierter Messwandler des SoC fuer QEMU");
MODULE_LICENSE("GPL");
