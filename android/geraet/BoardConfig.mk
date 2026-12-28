#
# SPDX-License-Identifier: Apache-2.0
#

DEVICE_PATH := device/xiaomi/yunluo_mainline

include device/mainline/common/BoardConfigMainlineCommon.mk

# MT8781: 2x Cortex-A76, 6x Cortex-A55
TARGET_ARCH := arm64
TARGET_ARCH_VARIANT := armv8-2a-dotprod
TARGET_CPU_ABI := arm64-v8a
TARGET_CPU_VARIANT := cortex-a55
TARGET_BOARD_PLATFORM := mt6789
TARGET_BOOTLOADER_BOARD_NAME := yunluo

# Kernel und Startabbild baut yunluo-mainline: die Ramdisk steckt im Kernel.
TARGET_NO_KERNEL := true
TARGET_NO_RECOVERY := true
TARGET_NO_KERNEL_OVERRIDE := true
TARGET_KERNEL_SOURCE := device/xiaomi/yunluo-kernel/kernel-headers
BOARD_RAMDISK_USE_LZ4 := false
BOARD_VENDOR_KERNEL_MODULES := $(wildcard $(DEVICE_PATH)/module/*.ko)
# Nichts von selbst laden: yunluo-module.sh haelt die Reihenfolge ein
BOARD_VENDOR_KERNEL_MODULES_LOAD := false
BOARD_DO_NOT_STRIP_VENDOR_MODULES := true

BOARD_AVB_ENABLE := false
BOARD_FLASH_BLOCK_SIZE := 262144
BOARD_USES_METADATA_PARTITION := true
BOARD_SUPER_PARTITION_SIZE := 8589934592
BOARD_SUPER_PARTITION_GROUPS := main
# Beide Slots teilen sich super, ein Update braucht Platz fuer zwei ganze Systeme: die Haelfte ohne 4 MiB
BOARD_MAIN_SIZE := 4290772992
BOARD_MAIN_PARTITION_LIST := system system_ext product vendor
BOARD_SYSTEMIMAGE_FILE_SYSTEM_TYPE := ext4
BOARD_SYSTEM_EXTIMAGE_FILE_SYSTEM_TYPE := ext4
BOARD_PRODUCTIMAGE_FILE_SYSTEM_TYPE := ext4
BOARD_VENDORIMAGE_FILE_SYSTEM_TYPE := ext4
# Platz fuer Google-Apps, die man selbst im Recovery dazulegt (MindTheGapps braucht rund 690 MiB in product), dieselben Werte wie bei
# allen Geraeten von LineageOS. MINIMAL, weil zwei ganze Systeme in super passen muessen. Ohne die Datei sind Platz und Inodes fast 0
BOARD_PRODUCTIMAGE_MINIMAL_PARTITION_RESERVED_SIZE := true
include vendor/lineage/config/BoardConfigReservedSize.mk
# Mit reserviertem Platz packt der Bau die Abbilder sonst als "sparse", unsere Skripte und delta_generator brauchen sie roh
TARGET_USERIMAGES_SPARSE_EXT_DISABLED := true
TARGET_COPY_OUT_SYSTEM_EXT := system_ext
TARGET_COPY_OUT_PRODUCT := product
TARGET_COPY_OUT_VENDOR := vendor
TARGET_USERIMAGES_USE_EXT4 := true
TARGET_USERIMAGES_USE_F2FS := true

TARGET_SCREEN_DENSITY := 280
TARGET_VENDOR_PROP += $(DEVICE_PATH)/vendor.prop
TARGET_SYSTEM_EXT_PROP += $(DEVICE_PATH)/system_ext.prop

BOARD_MESA3D_GALLIUM_DRIVERS := panfrost
$(call soong_config_set,minigbm_upstream,platform,generic)

# Regeln fuer dieses Geraet. Durchgesetzt oder nur meldend entscheidet androidboot.selinux im Startbild
BOARD_VENDOR_SEPOLICY_DIRS += $(DEVICE_PATH)/sepolicy/vendor
include $(DEVICE_PATH)/widevine/widevine-board.mk
include $(DEVICE_PATH)/tee/tee-board.mk
SYSTEM_EXT_PRIVATE_SEPOLICY_DIRS += $(DEVICE_PATH)/sepolicy/private
