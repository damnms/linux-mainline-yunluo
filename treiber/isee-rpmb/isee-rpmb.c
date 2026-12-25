// SPDX-License-Identifier: GPL-2.0
/*
 * Gate between teei_daemon and the replay protected memory block (RPMB).
 *
 * The daemon expects the bsg node of the RPMB logical unit, /dev/0:0:0:49476,
 * and moves RPMB frames with SG_IO: one SECURITY PROTOCOL OUT with the request,
 * for writes a second one that asks for the result, then one SECURITY PROTOCOL
 * IN with the response. Enabling bsg would open every logical unit of the flash
 * to user space, including the ones with the boot loader. This driver offers
 * just that one node, understands just these frames and passes them on through
 * the RPMB subsystem.
 *
 * The authentication key of the RPMB can be written once in the life of the
 * device. A request to do so is always refused. Data writes are refused unless
 * the module is loaded with allow_write=1 and the blocks of the TEE.
 *
 * The TEE may need several writes for one change. A gate that closes between
 * them would leave its data half written. So the budget for writes is only
 * enforced at the start of a sequence, that is after WRITE_QUIET without a
 * write. A sequence that has begun always runs to its end, only slower once
 * the budget is used up.
 */
#define pr_fmt(fmt) KBUILD_MODNAME ": " fmt

#include <linux/bsg.h>
#include <linux/delay.h>
#include <linux/fs.h>
#include <linux/jiffies.h>
#include <linux/miscdevice.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/rpmb.h>
#include <linux/slab.h>
#include <linux/uaccess.h>
#include <linux/unaligned.h>
#include <scsi/scsi_proto.h>
#include <scsi/sg.h>

#define UFS_SECURITY_PROTOCOL	0xec
#define UFS_RPMB_REGION0	0x0001
#define FRAME			sizeof(struct rpmb_frame)
#define MAX_FRAMES		64
/* jiffies stand still during suspend, a suspended sequence does not count as over */
#define WRITE_QUIET		(5 * HZ)
#define WRITE_SLOW_MS		200

static bool allow_write;
module_param(allow_write, bool, 0444);
MODULE_PARM_DESC(allow_write, "Pass authenticated data writes on to the RPMB (default: refuse)");

static ushort write_first = 1, write_last;
module_param(write_first, ushort, 0444);
MODULE_PARM_DESC(write_first, "First block that may be written (default: none)");
module_param(write_last, ushort, 0444);
MODULE_PARM_DESC(write_last, "Last block that may be written");

static uint write_budget = 500, write_refill = 30;
module_param(write_budget, uint, 0444);
MODULE_PARM_DESC(write_budget, "Writes that may be done at once (default: 500)");
module_param(write_refill, uint, 0444);
MODULE_PARM_DESC(write_refill, "Seconds until the budget grows by one write (default: 30)");

static unsigned int writes, writes_refused, key_refused;
module_param(writes, uint, 0444);
MODULE_PARM_DESC(writes, "Data writes passed on");
module_param(writes_refused, uint, 0444);
MODULE_PARM_DESC(writes_refused, "Data writes refused");
module_param(key_refused, uint, 0444);
MODULE_PARM_DESC(key_refused, "Attempts to program the authentication key, all refused");

/* All below is protected by gate_lock: one exchange at a time, for all users */
static DEFINE_MUTEX(gate_lock);
static unsigned int budget;
static unsigned long budget_time, last_write;
static bool written;

struct gate {
	struct rpmb_dev *rdev;
	u8 *req;
	unsigned int req_len;
	bool result_asked;
};

static int gate_match(struct device *dev, const void *data)
{
	return to_rpmb_dev(dev)->descr.type == RPMB_TYPE_UFS;
}

static bool write_in_range(const struct rpmb_frame *f, unsigned int n)
{
	unsigned int i, first, count;

	for (i = 0; i < n; i++) {
		first = get_unaligned_be16(&f[i].addr);
		count = max_t(unsigned int, n, get_unaligned_be16(&f[i].block_count));
		if (get_unaligned_be16(&f[i].req_resp) != RPMB_WRITE_DATA ||
		    first < write_first || first + count - 1 > write_last)
			return false;
	}
	return true;
}

static bool write_in_budget(void)
{
	unsigned long step = max(write_refill, 1U) * HZ;
	unsigned long n = (jiffies - budget_time) / step;

	budget_time += n * step;
	budget = min_t(unsigned long, budget + n, write_budget);
	if (budget)
		return true;
	if (!written || time_after(jiffies, last_write + WRITE_QUIET))
		return false;
	msleep(WRITE_SLOW_MS);
	return true;
}

static int gate_request(struct gate *g, const void __user *from, unsigned int len)
{
	const struct rpmb_frame *f;
	u16 type;

	if (!len || len % FRAME || len > MAX_FRAMES * FRAME)
		return -EINVAL;

	/* The request for the result of a write comes on top of the write. */
	if (len == FRAME && g->req_len) {
		struct rpmb_frame *r __free(kfree) = memdup_user(from, FRAME);

		if (IS_ERR(r))
			return PTR_ERR(no_free_ptr(r));
		if (get_unaligned_be16(&r->req_resp) == RPMB_RESULT_READ) {
			f = (struct rpmb_frame *)g->req;
			if (get_unaligned_be16(&f->req_resp) != RPMB_WRITE_DATA)
				return -EINVAL;
			g->result_asked = true;
			return 0;
		}
	}

	g->req_len = 0;
	g->result_asked = false;
	if (copy_from_user(g->req, from, len))
		return -EFAULT;

	f = (struct rpmb_frame *)g->req;
	type = get_unaligned_be16(&f->req_resp);
	switch (type) {
	case RPMB_GET_WRITE_COUNTER:
	case RPMB_READ_DATA:
		if (len != FRAME)
			return -EINVAL;
		if (type == RPMB_READ_DATA)
			pr_debug("read of %u blocks at block %u\n",
				 get_unaligned_be16(&f->block_count),
				 get_unaligned_be16(&f->addr));
		break;
	case RPMB_WRITE_DATA:
		if (!allow_write || !write_in_range(f, len / FRAME) || !write_in_budget()) {
			writes_refused++;
			pr_notice_ratelimited("write to block %u refused, budget %u\n",
					      get_unaligned_be16(&f->addr), budget);
			return -EPERM;
		}
		break;
	case RPMB_PROGRAM_KEY:
		key_refused++;
		pr_err("request to program the authentication key refused\n");
		return -EPERM;
	default:
		pr_err("unknown request 0x%04x refused\n", type);
		return -EINVAL;
	}
	g->req_len = len;
	return 0;
}

static int gate_response(struct gate *g, void __user *to, unsigned int len)
{
	const struct rpmb_frame *f = (struct rpmb_frame *)g->req;
	bool write;
	int ret;

	if (!g->req_len || !len || len % FRAME || len > MAX_FRAMES * FRAME)
		return -EINVAL;

	write = get_unaligned_be16(&f->req_resp) == RPMB_WRITE_DATA;
	if (write && !g->result_asked)
		return -EINVAL;

	u8 *resp __free(kfree) = kzalloc(len, GFP_KERNEL);
	if (!resp)
		return -ENOMEM;

	ret = rpmb_route_frames(g->rdev, g->req, g->req_len, resp, len);
	if (write) {
		writes++;
		budget -= !!budget;
		last_write = jiffies;
		written = true;
		pr_info("write of %u frames at block %u: %d, result 0x%04x\n",
			(unsigned int)(g->req_len / FRAME),
			get_unaligned_be16(&f->addr), ret,
			get_unaligned_be16(&((struct rpmb_frame *)resp)->result));
	}
	g->req_len = 0;
	g->result_asked = false;
	if (ret)
		return ret < 0 ? ret : -EIO;

	return copy_to_user(to, resp, len) ? -EFAULT : 0;
}

static long gate_ioctl(struct file *file, unsigned int cmd, unsigned long arg)
{
	struct sg_io_v4 __user *uhdr = (void __user *)arg;
	struct gate *g = file->private_data;
	struct sg_io_v4 hdr;
	u8 cdb[12];
	bool out;

	if (cmd != SG_IO)
		return -ENOTTY;
	if (copy_from_user(&hdr, uhdr, sizeof(hdr)))
		return -EFAULT;
	if (hdr.guard != 'Q' || hdr.protocol != BSG_PROTOCOL_SCSI ||
	    hdr.subprotocol != BSG_SUB_PROTOCOL_SCSI_CMD || hdr.request_len != sizeof(cdb))
		return -EINVAL;
	if (copy_from_user(cdb, u64_to_user_ptr(hdr.request), sizeof(cdb)))
		return -EFAULT;
	if (cdb[1] != UFS_SECURITY_PROTOCOL || get_unaligned_be16(&cdb[2]) != UFS_RPMB_REGION0)
		return -EPERM;

	if (cdb[0] == SECURITY_PROTOCOL_OUT && hdr.dout_xfer_len && !hdr.din_xfer_len)
		out = true;
	else if (cdb[0] == SECURITY_PROTOCOL_IN && hdr.din_xfer_len && !hdr.dout_xfer_len)
		out = false;
	else
		return -EPERM;

	guard(mutex)(&gate_lock);
	return out ? gate_request(g, u64_to_user_ptr(hdr.dout_xferp), hdr.dout_xfer_len) :
		     gate_response(g, u64_to_user_ptr(hdr.din_xferp), hdr.din_xfer_len);
}

static int gate_open(struct inode *inode, struct file *file)
{
	struct gate *g __free(kfree) = kzalloc(sizeof(*g), GFP_KERNEL);

	if (!g)
		return -ENOMEM;
	g->req = kmalloc(MAX_FRAMES * FRAME, GFP_KERNEL);
	if (!g->req)
		return -ENOMEM;
	g->rdev = rpmb_dev_find_device(NULL, NULL, gate_match);
	if (!g->rdev) {
		kfree(g->req);
		return -ENXIO;
	}
	file->private_data = no_free_ptr(g);
	return 0;
}

static int gate_release(struct inode *inode, struct file *file)
{
	struct gate *g = file->private_data;

	rpmb_dev_put(g->rdev);
	kfree_sensitive(g->req);
	kfree(g);
	return 0;
}

static const struct file_operations gate_fops = {
	.owner = THIS_MODULE,
	.open = gate_open,
	.release = gate_release,
	.unlocked_ioctl = gate_ioctl,
};

static struct miscdevice gate_dev = {
	.minor = MISC_DYNAMIC_MINOR,
	.name = "0:0:0:49476",
	.fops = &gate_fops,
	.mode = 0660,
};

static int __init gate_init(void)
{
	budget = write_budget;
	budget_time = jiffies;
	return misc_register(&gate_dev);
}
module_init(gate_init);

static void __exit gate_exit(void)
{
	misc_deregister(&gate_dev);
}
module_exit(gate_exit);

MODULE_DESCRIPTION("RPMB gate for the Microtrust TEE daemon");
MODULE_LICENSE("GPL");
