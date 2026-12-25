// SPDX-License-Identifier: GPL-2.0
/*
 * Nur fuer QEMU: schickt WRITE(10) und UNMAP an eine LUN von host0 (Vorgabe 2),
 * vorbei an Blockschicht und sd. Die Schreibsperre im UFS-Kern (bringup_ro,
 * write_lun) muss beide ablehnen. Das Modul wird nur in den QEMU-Bau gelegt.
 */
#include <linux/module.h>
#include <linux/slab.h>
#include <scsi/scsi_device.h>
#include <scsi/scsi_host.h>
#include <scsi/scsi_proto.h>

static int lun = 2;
module_param(lun, int, 0444);
static int lba;
module_param(lba, int, 0444);

static int start(void)
{
	/* Vorgabe LBA 0, ein Block zu 4 KiB: der Bereich der GPT */
	const u8 schreiben[10] = { WRITE_10, 0, 0, 0, lba >> 8, lba, 0, 0, 1, 0 };
	static const u8 freigeben[10] = { UNMAP, 0, 0, 0, 0, 0, 0, 0, 24, 0 };
	struct Scsi_Host *h = scsi_host_lookup(0);
	struct scsi_device *sd;
	u8 *puffer;
	int r;

	if (!h)
		return -ENODEV;
	sd = scsi_device_lookup(h, 0, 0, lun);
	if (!sd) {
		scsi_host_put(h);
		return -ENODEV;
	}
	puffer = kzalloc(4096, GFP_KERNEL);
	if (puffer) {
		r = scsi_execute_cmd(sd, schreiben, REQ_OP_DRV_OUT, puffer, 4096,
				     10 * HZ, 1, NULL);
		pr_info("ufs-schreibtest: WRITE(10) -> 0x%x\n", r);
		/* UNMAP-Parameterliste: ein Bereich, 1 Block */
		memset(puffer, 0, 24);
		puffer[1] = 22;
		puffer[3] = 16;
		puffer[14] = lba >> 8;
		puffer[15] = lba;
		puffer[19] = 1;
		r = scsi_execute_cmd(sd, freigeben, REQ_OP_DRV_OUT, puffer, 24,
				     10 * HZ, 1, NULL);
		pr_info("ufs-schreibtest: UNMAP -> 0x%x\n", r);
		kfree(puffer);
	}
	scsi_device_put(sd);
	scsi_host_put(h);
	return 0;
}

static void ende(void)
{
}

module_init(start);
module_exit(ende);
MODULE_DESCRIPTION("QEMU-Test der UFS-Schreibsperre");
MODULE_LICENSE("GPL");
