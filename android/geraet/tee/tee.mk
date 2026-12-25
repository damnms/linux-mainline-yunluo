# SPDX-License-Identifier: Apache-2.0
# Schluesselspeicher und Gatekeeper im TEE. Nur mit YUNLUO_TEE := true in schalter.mk, eingebunden in device.mk
# Im System eingebaut, aus ohne das Wort "tee" im Startbild (bau/android-start.sh): dann laeuft alles wie ohne diese Dateien.
# Die geschlossenen Dateien legt kopieren.sh nach vendor/xiaomi/yunluo_geschlossen, sie gehoeren in kein Repository
ifeq ($(YUNLUO_TEE),true)
PRODUCT_PACKAGES += \
    android.hardware.gatekeeper-service.beanpod \
    android.hardware.security.keymint-V3-ndk.vendor \
    android.hardware.security.rkp-V3-ndk.vendor \
    android.hardware.security.secureclock-V1-ndk.vendor \
    android.hardware.security.sharedsecret-V1-ndk.vendor \
    lib_android_keymaster_keymint_utils.vendor \
    libcppbor_external.vendor \
    libcppcose_rkp.vendor \
    libkeymaster_messages.vendor \
    libkeymaster_portable.vendor \
    libkeymint.vendor
PRODUCT_COPY_FILES += \
    $(call find-copy-subdir-files,*,vendor/xiaomi/yunluo_geschlossen/tee/bin,$(TARGET_COPY_OUT_VENDOR)/bin) \
    $(call find-copy-subdir-files,*,vendor/xiaomi/yunluo_geschlossen/tee/lib64,$(TARGET_COPY_OUT_VENDOR)/lib64) \
    $(call find-copy-subdir-files,*,vendor/xiaomi/yunluo_geschlossen/tee/thh,$(TARGET_COPY_OUT_VENDOR)/thh) \
    $(DEVICE_PATH)/tee/keystore-100.xml:$(TARGET_COPY_OUT_ODM)/etc/permissions/sku_tee/android.hardware.hardware_keystore.xml \
    $(DEVICE_PATH)/tee/keystore-100.xml:$(TARGET_COPY_OUT_ODM)/etc/permissions/sku_widevinetee/android.hardware.hardware_keystore.xml \
    $(DEVICE_PATH)/tee/tee.rc:$(TARGET_COPY_OUT_VENDOR)/etc/init/yunluo-tee.rc
endif
