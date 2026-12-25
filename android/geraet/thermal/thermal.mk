#
# SPDX-License-Identifier: Apache-2.0
#

# Thermal-Dienst aus hardware/mediatek, nur mit YUNLUO_THERMAL := true in schalter.mk, eingebunden in device.mk.
# Er fragt Gehaeuse und Akku alle 2 s ab. init.yunluo.rc startet ihn, wenn die Waermezonen da sind.
# Fehlt eine Zone aus seiner Datei, bricht er ab, und Android wartet beim Start auf ihn: yunluo-module.sh laesst fehlende Zonen weg
PRODUCT_PACKAGES += android.hardware.thermal-service.mediatek
PRODUCT_COPY_FILES += $(DEVICE_PATH)/thermal/thermal_info_config.json:$(TARGET_COPY_OUT_VENDOR)/etc/thermal_info_config.json
# Dort liegen der Dienst und seine Bibliotheken. Fehlt ein Ordner, bricht der Bau nach der Analyse ab
PRODUCT_SOONG_NAMESPACES += hardware/mediatek hardware/google/interfaces hardware/google/pixel/pixelstats
