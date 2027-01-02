#
# SPDX-License-Identifier: Apache-2.0
#

DEVICE_PATH := device/xiaomi/yunluo_mainline

TARGET_SUPPORTS_SUSPEND := true
TARGET_ENABLE_FBKEYBOARD := false

# Mesa auf der Mali (panfrost), Bild ueber mediatek-drm
TARGET_GRAPHICS := mesa
TARGET_GRAPHICS_EGL := mesa
TARGET_GRAPHICS_VULKAN := none
TARGET_GRAPHICS_ALLOCATOR_HAL := minigbm-upstream
TARGET_GRAPHICS_COMPOSER_HAL := drm_hwcomposer

# Ton ueber alsa-lib und UCM; das Profil der Karte liegt in ucm/
TARGET_AUDIO_HAL := mainline
TARGET_AUDIO_MAINLINE_UCM_PROFILES := base
# H.264, HEVC und VP9 in Hardware ueber die Request API (android/video-hal/HINWEISE.md)
TARGET_MEDIA_C2_HAL := ffmpeg
# H.264 kodiert ein zweiter Dienst, nur mit Encoder: siehe unten, Schalter in vendor.prop
# Kameras ueber libcamera mit Software-ISP (android/kamera-hal/HINWEISE.md)
TARGET_CAMERA_PROVIDER_HAL := libcamera
TARGET_BLUETOOTH_HAL := default-aidl
# Als Datei statt APEX, damit das eigene Overlay in /vendor/etc/wifi gilt
TARGET_HOSTAPD_AND_WPA_SUPPLICANT_FORM := legacy
TARGET_HAS_VIBRATOR := false
TARGET_HEALTH_HAL := default-aidl
# Kein Dienst aus dem gemeinsamen Baum, siehe power/
TARGET_POWER_HAL := yunluo
TARGET_LIGHT_HAL_SCAN_FOR_BACKLIGHT_DEVICES := true

include $(DEVICE_PATH)/schalter.mk
include $(DEVICE_PATH)/widevine/widevine.mk
include $(DEVICE_PATH)/tee/tee.mk
ifeq ($(YUNLUO_VULKAN),true)
include $(DEVICE_PATH)/vulkan/vulkan.mk
endif
ifeq ($(YUNLUO_THERMAL),true)
include $(DEVICE_PATH)/thermal/thermal.mk
endif

# Updates ueber Androids update_engine: Sie schreibt immer den Slot, der nicht laeuft. Beide Systeme passen ganz in super, deshalb
# ohne Snapshots (Virtual A/B). Das Paket baut android/ota/bauen.sh, das Startbild kommt dort dazu
AB_OTA_UPDATER := true
AB_OTA_PARTITIONS := system system_ext product vendor
TARGET_BOOT_HAL := default

PRODUCT_USE_DYNAMIC_PARTITIONS := true
TARGET_FOLLOWS_LATEST_SHIPPING_API_LEVEL := true
TARGET_FOLLOWS_LATEST_VINTF_TARGET_LEVEL := true
PRODUCT_OTA_ENFORCE_VINTF_KERNEL_REQUIREMENTS := false

# Wie media_codecs_ffmpeg_c2.xml aus device/mainline/common, aber VP9 bis 4096x4096 und mit c2.v4l2.avc.encoder. Der erste Eintrag gilt, deshalb vor inherit-product.
PRODUCT_COPY_FILES += $(DEVICE_PATH)/media_codecs_c2.xml:$(TARGET_COPY_OUT_VENDOR)/etc/media_codecs_c2.xml

$(call inherit-product, device/mainline/common/mainline_common.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/emulated_storage.mk)
$(call inherit-product, frameworks/native/build/phone-xhdpi-6144-dalvik-heap.mk)

DEVICE_PACKAGE_OVERLAYS += $(DEVICE_PATH)/overlay-framework

# Der Kernel hat kein /dev/ashmem: ohne memfd spielen Apps mit targetSdk unter 37 kein Video ab. Aus /vendor darf das niemand setzen
PRODUCT_PRODUCT_PROPERTIES += sys.use_memfd=true

PRODUCT_CHARACTERISTICS := tablet
PRODUCT_AAPT_CONFIG := normal large xlarge
TARGET_SCREEN_WIDTH := 1200
TARGET_SCREEN_HEIGHT := 2000

PRODUCT_PACKAGES += \
    TetheringResOverlayYunluoMainline \
    UpdaterResOverlayYunluoMainline \
    WifiResOverlayYunluoMainline \
    fstab.yunluo \
    fstab.yunluo.ramdisk \
    init.yunluo.rc \
    iw_vendor \
    ueventd.yunluo.rc \
    connsys \
    libcamera_configuration.yaml \
    yunluo-WIFI \
    yunluo-BT_Addr \
    yunluo-firmware-mt6789 \
    yunluo-funk.sh \
    yunluo-kmsglog \
    yunluo-module.sh \
    yunluo-slotgut

# Power-HAL nur fuer "Zum Aktivieren tippen". Die Statistik kam bisher aus demselben APEX wie der ersetzte Dienst
PRODUCT_PACKAGES += \
    android.hardware.power-service.yunluo \
    android.hardware.power.stats-service.example

# Videoencoder: Codec2-Dienst fuer zustandsbehaftete V4L2-Treiber, Instanz "default" neben "ffmpeg"
PRODUCT_PACKAGES += \
    android.hardware.media.c2-service-v4l2 \
    android.hardware.media.c2-extended-seccomp_policy \
    libc2plugin_store.vendor

PRODUCT_COPY_FILES += \
    frameworks/native/data/etc/android.hardware.bluetooth_le.xml:$(TARGET_COPY_OUT_VENDOR)/etc/permissions/android.hardware.bluetooth_le.xml \
    frameworks/native/data/etc/android.hardware.opengles.aep.xml:$(TARGET_COPY_OUT_VENDOR)/etc/permissions/android.hardware.opengles.aep.xml \
    frameworks/native/data/etc/android.hardware.touchscreen.multitouch.jazzhand.xml:$(TARGET_COPY_OUT_VENDOR)/etc/permissions/android.hardware.touchscreen.multitouch.jazzhand.xml \
    frameworks/native/data/etc/android.hardware.usb.accessory.xml:$(TARGET_COPY_OUT_VENDOR)/etc/permissions/android.hardware.usb.accessory.xml \
    frameworks/native/data/etc/android.hardware.wifi.passpoint.xml:$(TARGET_COPY_OUT_VENDOR)/etc/permissions/android.hardware.wifi.passpoint.xml \
    frameworks/native/data/etc/android.software.telecom.xml:$(TARGET_COPY_OUT_VENDOR)/etc/permissions/android.software.telecom.xml \
    frameworks/native/data/etc/android.hardware.camera.autofocus.xml:$(TARGET_COPY_OUT_VENDOR)/etc/permissions/android.hardware.camera.autofocus.xml \
    frameworks/native/data/etc/android.hardware.sensor.light.xml:$(TARGET_COPY_OUT_VENDOR)/etc/permissions/android.hardware.sensor.light.xml \
    frameworks/native/data/etc/android.hardware.sensor.stepcounter.xml:$(TARGET_COPY_OUT_VENDOR)/etc/permissions/android.hardware.sensor.stepcounter.xml \
    frameworks/native/data/etc/android.hardware.sensor.stepdetector.xml:$(TARGET_COPY_OUT_VENDOR)/etc/permissions/android.hardware.sensor.stepdetector.xml \
    $(DEVICE_PATH)/kein-kompass.xml:$(TARGET_COPY_OUT_VENDOR)/etc/permissions/yunluo-kein-kompass.xml \
    $(DEVICE_PATH)/sensors.conf:$(TARGET_COPY_OUT_VENDOR)/etc/sensors/sensors.conf \
    frameworks/native/data/etc/tablet_core_hardware.xml:$(TARGET_COPY_OUT_VENDOR)/etc/permissions/tablet_core_hardware.xml \
    frameworks/native/data/etc/android.hardware.wifi.direct.xml:$(TARGET_COPY_OUT_VENDOR)/etc/permissions/android.hardware.wifi.direct.xml \
    $(DEVICE_PATH)/media_profiles_V1_0.xml:$(TARGET_COPY_OUT_VENDOR)/etc/media_profiles_V1_0.xml \
    $(DEVICE_PATH)/p2p_supplicant_overlay.conf:$(TARGET_COPY_OUT_VENDOR)/etc/wifi/p2p_supplicant_overlay.conf \
    $(DEVICE_PATH)/wpa_supplicant_overlay.conf:$(TARGET_COPY_OUT_VENDOR)/etc/wifi/wpa_supplicant_overlay.conf \
    $(DEVICE_PATH)/ucm/mt6789-mt6366.conf:$(TARGET_COPY_OUT_VENDOR)/etc/alsa/ucm2/conf.d/mt6789-mt6366/mt6789-mt6366.conf \
    $(DEVICE_PATH)/ucm/HiFi.conf:$(TARGET_COPY_OUT_VENDOR)/etc/alsa/ucm2/conf.d/mt6789-mt6366/HiFi.conf \
    $(call find-copy-subdir-files,*,$(DEVICE_PATH)/firmware,$(TARGET_COPY_OUT_VENDOR)/firmware)

# Vorlage fuer WLAN nach /vendor/etc/wifi, was davon abweicht, steht in wpa_supplicant_overlay.conf. Ohne sie geht WLAN nach dem Leeren von /data nicht an.
# Eine eigene Datei am selben Ort bricht den Bau ab: Das Modul legt seine Regel an, sobald der Namensraum sichtbar ist
PRODUCT_PACKAGES += wpa_supplicant.conf
PRODUCT_SOONG_NAMESPACES += hardware/mediatek

PRODUCT_SOONG_NAMESPACES += $(DEVICE_PATH) external/v4l2_codec2
