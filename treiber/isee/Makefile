# SPDX-License-Identifier: GPL-2.0
obj-m := isee.o
isee-y := tee/tee_core.o tee/tee_client_api.o tee/tee_shm.o tee/tee_shm_pool.o \
	tee/soter/core.o tee/soter/call.o \
	ut_keymaster/ut_keymaster.o \
	tz_driver/teei_fp.o tz_driver/teei_client_transfer_data.o tz_driver/teei_smc_call.o \
	tz_driver/sysfs.o tz_driver/teei_cancel_cmd.o tz_driver/fdrv.o tz_driver/notify_queue.o \
	tz_driver/switch_queue.o tz_driver/teei_keymaster.o tz_driver/teei_task_link.o tz_driver/tz_log.o \
	tz_driver/irq_register.o tz_driver/teei_client_main.o tz_driver/backward_driver.o \
	tz_vfs/fp_vendor.o tz_vfs/vfsFun.o tz_dcih/tz_dcih.o teei_fp/fp_func.o
ccflags-y := -I$(src)/common/include -I$(src)/tz_dcih -I$(src)/tz_driver/include -DUT_DMA_ZONE \
	-DCONFIG_MICROTRUST_DYNAMIC_CORE=1 -DCONFIG_MICROTRUST_FP_DRIVER=1 -DCONFIG_MICROTRUST_KEYMASTER_DRIVER=1 \
	-Wno-missing-prototypes -Wno-missing-declarations
