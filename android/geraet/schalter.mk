# SPDX-License-Identifier: Apache-2.0
# Schalter fuer den Bau. kopieren.sh liest sie auch
# Thermal-Dienst ins System legen, alles andere als "true" laesst ihn ganz weg. Gebremst wird auch ohne ihn, das macht der Kernel
YUNLUO_THERMAL := true
# Widevine L3 aus Dateien des eigenen Geraets ins System legen, alles andere als "true" laesst es ganz weg.
# An und aus ohne neuen Bau: bau/android-start.sh ... ohne-widevine
YUNLUO_WIDEVINE := true
# Vulkan (PanVK) ins System legen, alles andere als "true" laesst es ganz weg. Im System ist es zuerst aus, siehe vulkan/vulkan.rc
YUNLUO_VULKAN := true
# Schluesselspeicher im TEE ins System legen, alles andere als "true" laesst ihn ganz weg. Eingebaut ist er aus.
# An ohne neuen Bau: bau/android-start.sh ... tee
YUNLUO_TEE := true
