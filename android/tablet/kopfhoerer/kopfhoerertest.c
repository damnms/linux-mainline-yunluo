// SPDX-License-Identifier: GPL-2.0
/*
 * Test aid, not for mainline: headphones at USB-C without an adapter.
 *
 * "umschalten" sets the switches of the connector to audio for that many
 * seconds, the same way as the driver of the port does. USB is gone meanwhile.
 * "buchse" reports headphones to the sound card for that many seconds, or a
 * headset with "mikrofon"; the switches stay on USB. Both go back alone, also
 * when the module is removed. 0 goes back at once.
 */
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_platform.h>
#include <linux/usb/typec.h>
#include <linux/usb/typec_altmode.h>
#include <linux/usb/typec_mux.h>
#include <linux/workqueue.h>
#include <sound/jack.h>
#include <sound/soc.h>
#include "mtk-soc-card.h"
#include "mtk-soundcard-driver.h"

#define MAX_SECONDS	120

static struct typec_mux *mux;
static struct platform_device *card_dev;
static struct snd_soc_jack *jack;
static DEFINE_MUTEX(lock);

static bool microphone;
module_param_named(mikrofon, microphone, bool, 0644);
MODULE_PARM_DESC(mikrofon, "report a headset instead of headphones");

static int set_mode(unsigned long mode)
{
	struct typec_mux_state state = { .mode = mode };
	int ret = typec_mux_set(mux, &state);

	pr_info("kopfhoerertest: %s, %d\n", mode == TYPEC_MODE_AUDIO ? "audio" : "USB", ret);
	return ret;
}

static void usb_work_fn(struct work_struct *work)
{
	set_mode(TYPEC_STATE_USB);
}
static DECLARE_DELAYED_WORK(usb_work, usb_work_fn);

static void report(int type)
{
	pr_info("kopfhoerertest: report 0x%x\n", type);
	snd_soc_jack_report(jack, type, SND_JACK_HEADSET);
}

static void unplug_work_fn(struct work_struct *work)
{
	report(0);
}
static DECLARE_DELAYED_WORK(unplug_work, unplug_work_fn);

static int start(const char *val, struct delayed_work *back, void (*on)(void))
{
	unsigned int seconds;
	int ret = kstrtouint(val, 0, &seconds);

	if (ret)
		return ret;
	if (seconds > MAX_SECONDS)
		return -EINVAL;

	guard(mutex)(&lock);
	if (!mux || !jack)
		return -ENODEV;

	/* The way back comes first: nothing can keep it from running */
	mod_delayed_work(system_dfl_wq, back, seconds * HZ);
	if (seconds)
		on();
	return 0;
}

static void audio_on(void)
{
	set_mode(TYPEC_MODE_AUDIO);
}

static void plug(void)
{
	report(microphone ? SND_JACK_HEADSET : SND_JACK_HEADPHONE);
}

static int switch_set(const char *val, const struct kernel_param *kp)
{
	return start(val, &usb_work, audio_on);
}

static int jack_set(const char *val, const struct kernel_param *kp)
{
	return start(val, &unplug_work, plug);
}

static const struct kernel_param_ops switch_ops = { .set = switch_set };
static const struct kernel_param_ops jack_ops = { .set = jack_set };
module_param_cb(umschalten, &switch_ops, NULL, 0200);
MODULE_PARM_DESC(umschalten, "seconds with the switches on audio");
module_param_cb(buchse, &jack_ops, NULL, 0200);
MODULE_PARM_DESC(buchse, "seconds with reported headphones");

static int __init kopfhoerertest_init(void)
{
	struct device_node *port __free(device_node) =
		of_find_compatible_node(NULL, NULL, "willsemi,wusb3801");
	struct device_node *con __free(device_node) =
		of_get_child_by_name(port, "connector");
	struct device_node *sound __free(device_node) =
		of_find_compatible_node(NULL, NULL, "mediatek,mt6789-mt6366-sound");
	struct mtk_soc_card_data *data;
	struct snd_soc_card *card;
	struct typec_mux *m;

	if (!con || !sound)
		return -ENODEV;

	card_dev = of_find_device_by_node(sound);
	card = card_dev ? platform_get_drvdata(card_dev) : NULL;
	data = card ? snd_soc_card_get_drvdata(card) : NULL;
	if (!data || !data->accdet || !data->card_data->num_jacks) {
		pr_err("kopfhoerertest: the sound card has no jack\n");
		platform_device_put(card_dev);
		return -ENODEV;
	}

	m = fwnode_typec_mux_get(of_fwnode_handle(con));
	if (IS_ERR_OR_NULL(m)) {
		pr_err("kopfhoerertest: the connector has no switches\n");
		platform_device_put(card_dev);
		return m ? PTR_ERR(m) : -ENODEV;
	}

	guard(mutex)(&lock);
	jack = &data->card_data->jacks[0];
	mux = m;
	return 0;
}

static void __exit kopfhoerertest_exit(void)
{
	if (cancel_delayed_work_sync(&usb_work))
		set_mode(TYPEC_STATE_USB);
	if (cancel_delayed_work_sync(&unplug_work))
		report(0);
	typec_mux_put(mux);
	platform_device_put(card_dev);
}

module_init(kopfhoerertest_init);
module_exit(kopfhoerertest_exit);
MODULE_DESCRIPTION("Test of the headphones at USB-C without an adapter");
MODULE_LICENSE("GPL");
