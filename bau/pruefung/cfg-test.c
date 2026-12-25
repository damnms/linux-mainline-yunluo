// SPDX-License-Identifier: GPL-2.0-only
/*
 * cfg-test: laesst den WLAN-Treiber /lib/firmware/wifi.cfg einlesen und vergleicht jeden Eintrag
 * mit der Datei. Braucht wlan_drv_gen4m_6789, aber keine Funkeinheit. Die Funktionen sind nicht
 * exportiert, ihre Adressen kommen aus /proc/kallsyms: insmod cfg-test.ko init=0x... get=0x...
 */
#include <linux/firmware.h>
#include <linux/module.h>
#include <linux/platform_device.h>
#include <linux/string.h>
#include <linux/vmalloc.h>

/* Dieselben Typen wie im Treiber: CFI vergleicht sie beim Aufruf */
struct ADAPTER;

static unsigned long init, get;
module_param(init, ulong, 0);
module_param(get, ulong, 0);

static int __init laden(void)
{
	u32 (*cfg_init)(struct ADAPTER *adapter, u8 *buf, u32 len, u32 flags) = (void *)init;
	u32 (*cfg_get)(struct ADAPTER *adapter, const s8 *key, s8 *value, s8 *def, u32 flags) = (void *)get;
	struct platform_device *dev;
	const struct firmware *fw;
	char *text = NULL, *rest, *zeile;
	struct ADAPTER *adapter = NULL;
	int n = 0, falsch = 0, ret;

	if (!init || !get)
		return -EINVAL;
	dev = platform_device_register_simple("cfg-test", -1, NULL, 0);
	if (IS_ERR(dev))
		return PTR_ERR(dev);
	ret = request_firmware(&fw, "wifi.cfg", &dev->dev);
	if (ret)
		goto weg;
	ret = -ENOMEM;
	adapter = vzalloc(SZ_16M);	/* reichlich fuer struct ADAPTER, dahinter eine Schutzseite */
	text = kmemdup_nul(fw->data, fw->size, GFP_KERNEL);
	if (!adapter || !text)
		goto frei;
	/* Der Treiber zerlegt den Puffer an Ort und Stelle, die Zeilen werden danach neu gelesen. */
	cfg_init(adapter, text, fw->size, 0);
	memcpy(text, fw->data, fw->size);
	rest = text;
	while ((zeile = strsep(&rest, "\n"))) {
		char name[32], soll[128], ist[128] = "";

		if (sscanf(zeile, "%31s %127s", name, soll) != 2)
			continue;
		n++;
		if (cfg_get(adapter, name, ist, "", 0) || strcmp(ist, soll)) {
			falsch++;
			pr_info("cfg-test: %s ist '%s' statt '%s'\n", name, ist, soll);
		}
		if (!strcmp(name, "Country"))
			pr_info("cfg-test: Land %s\n", ist);
	}
	pr_info("cfg-test: %d Eintraege, %d falsch\n", n, falsch);
	ret = 0;
frei:
	kfree(text);
	vfree(adapter);
	release_firmware(fw);
weg:
	platform_device_unregister(dev);
	return ret;
}
module_init(laden);
static void __exit weg(void) { }
module_exit(weg);
MODULE_DESCRIPTION("wifi.cfg im WLAN-Treiber gegen die Datei pruefen");
MODULE_LICENSE("GPL");
