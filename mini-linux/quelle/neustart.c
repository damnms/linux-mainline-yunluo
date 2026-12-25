// SPDX-License-Identifier: GPL-2.0-only
// Neustart mit Zielangabe, z. B. "bootloader". Ohne Angabe normaler Neustart.
#include <linux/reboot.h>
#include <stdio.h>
#include <sys/syscall.h>
#include <unistd.h>

int main(int argc, char **argv)
{
	sync();
	syscall(SYS_reboot, LINUX_REBOOT_MAGIC1, LINUX_REBOOT_MAGIC2,
		argc > 1 ? LINUX_REBOOT_CMD_RESTART2 : LINUX_REBOOT_CMD_RESTART,
		argc > 1 ? argv[1] : NULL);
	perror("reboot");
	return 1;
}
