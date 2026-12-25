# SPDX-License-Identifier: Apache-2.0
# Gegenstueck zu widevine.mk, eingebunden in BoardConfig.mk
ifeq ($(YUNLUO_WIDEVINE),true)
DEVICE_FRAMEWORK_COMPATIBILITY_MATRIX_FILE += $(DEVICE_PATH)/widevine/framework-matrix.xml
# Gilt nur, wenn das Startbild diese SKU nennt. Ohne sie kennt Android den Dienst nicht
ODM_MANIFEST_SKUS += widevine
ODM_MANIFEST_WIDEVINE_FILES := $(DEVICE_PATH)/widevine/widevine.xml
BOARD_VENDOR_SEPOLICY_DIRS += $(DEVICE_PATH)/widevine/sepolicy
# Fertige Programme kommen als Kopie ins Image
BUILD_BROKEN_ELF_PREBUILT_PRODUCT_COPY_FILES := true
endif
