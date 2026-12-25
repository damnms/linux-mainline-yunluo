# SPDX-License-Identifier: Apache-2.0
# Gegenstueck zu tee.mk, eingebunden in BoardConfig.mk nach widevine-board.mk
ifeq ($(YUNLUO_TEE),true)
# Das Startbild nennt eine SKU: widevine, tee oder widevinetee
ODM_MANIFEST_SKUS += tee
ODM_MANIFEST_TEE_FILES := $(DEVICE_PATH)/tee/tee.xml
ifeq ($(YUNLUO_WIDEVINE),true)
ODM_MANIFEST_SKUS += widevinetee
ODM_MANIFEST_WIDEVINETEE_FILES := $(DEVICE_PATH)/widevine/widevine.xml $(DEVICE_PATH)/tee/tee.xml
endif
BOARD_VENDOR_SEPOLICY_DIRS += $(DEVICE_PATH)/tee/sepolicy
# Fertige Programme kommen als Kopie ins Image
BUILD_BROKEN_ELF_PREBUILT_PRODUCT_COPY_FILES := true
endif
