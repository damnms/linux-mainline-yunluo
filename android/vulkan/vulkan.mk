#
# SPDX-License-Identifier: Apache-2.0
#

# Vulkan (PanVK) fuer Apps. Nur mit YUNLUO_VULKAN := true in schalter.mk, eingebunden in device.mk.
# Im System eingebaut, aber aus: Ohne ro.hardware.vulkan sucht Android vulkan.mt6789.so und findet nichts
# YunluoVulkan ist der Schalter dazu in den Einstellungen unter Display
PRODUCT_PACKAGES += \
    vulkan.panfrost \
    YunluoVulkan

# Die Merkmale liest Android nur, wenn vulkan.rc die SKU setzt.
# Stufe 0: Geometrie- und Tessellations-Shader fehlen. Keine Angabe zur dEQP-Stufe, die Tests sind nicht vollstaendig gelaufen
PRODUCT_COPY_FILES += \
    $(DEVICE_PATH)/vulkan/vulkan.rc:$(TARGET_COPY_OUT_SYSTEM_EXT)/etc/init/yunluo-vulkan.rc \
    frameworks/native/data/etc/android.hardware.vulkan.level-0.xml:$(TARGET_COPY_OUT_VENDOR)/etc/permissions/sku_vulkan/android.hardware.vulkan.level.xml \
    frameworks/native/data/etc/android.hardware.vulkan.compute-0.xml:$(TARGET_COPY_OUT_VENDOR)/etc/permissions/sku_vulkan/android.hardware.vulkan.compute.xml \
    frameworks/native/data/etc/android.hardware.vulkan.version-1_4.xml:$(TARGET_COPY_OUT_VENDOR)/etc/permissions/sku_vulkan/android.hardware.vulkan.version.xml
