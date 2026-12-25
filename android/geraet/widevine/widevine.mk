# SPDX-License-Identifier: Apache-2.0
# Widevine L3 (Streaming in SD). Nur mit YUNLUO_WIDEVINE := true in schalter.mk, eingebunden in device.mk
# Im System eingebaut, eingeschaltet wird es im Startbild: androidboot.product.hardware.sku = "widevine" in der Bootconfig.
# Die drei geschlossenen Dateien legt kopieren.sh nach vendor/xiaomi/yunluo_geschlossen, sie gehoeren in kein Repository
ifeq ($(YUNLUO_WIDEVINE),true)
PRODUCT_PACKAGES += \
    android.hardware.drm@1.0.vendor \
    android.hardware.drm@1.1.vendor \
    android.hardware.drm@1.2.vendor \
    android.hardware.drm@1.3.vendor \
    android.hardware.drm@1.4.vendor \
    hwservicemanager \
    libhidlmemory.vendor \
    libprotobuf-cpp-full-3.9.1-vendorcompat
PRODUCT_COPY_FILES += \
    $(call find-copy-subdir-files,*,vendor/xiaomi/yunluo_geschlossen/widevine/bin,$(TARGET_COPY_OUT_VENDOR)/bin) \
    $(call find-copy-subdir-files,*,vendor/xiaomi/yunluo_geschlossen/widevine/lib64,$(TARGET_COPY_OUT_VENDOR)/lib64) \
    $(DEVICE_PATH)/widevine/widevine.rc:$(TARGET_COPY_OUT_VENDOR)/etc/init/yunluo-widevine.rc
endif
