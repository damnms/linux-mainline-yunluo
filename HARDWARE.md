# Hardware of the Redmi Pad and its state with mainline Linux

State: 29 December 2026, one tablet with 4 GB of memory and panel `0x36`. Some tests ran with earlier versions of the patches, see [which state was tested](README.md#status). "Vendor node" is the path in the devicetree of Xiaomi's kernel, without `/soc/`. The closed parts and what is known about them are in [HELP-WANTED.md](HELP-WANTED.md#closed-parts).

| State | Meaning |
|---|---|
| **works** | implemented and tested on the tablet |
| **partly** | a part of the function is missing or was not tested on the tablet |
| **untested** | implemented and built, not tested on the tablet |
| **missing** | the hardware can do it, the software here cannot |
| **not needed** | the tablet works without it |

## SoC

| Part | Vendor node | State | Notes |
|---|---|---|---|
| CPU 6× Cortex-A55, 2× Cortex-A76 | `/cpus` | works | |
| CPU clock and voltage | `performance-controller@0011bc00` | works | `mediatek-cpufreq-hw`, throttles at 85 °C |
| CPU idle states | `/cpus/idle-states` | partly | core, cluster and MCUSYS off work. The deeper states while the system is awake saved nothing and are off |
| Interrupt controller, timers | `systimer@10017000` | works | |
| PMU of the CPU | `pmu`, `dsu-pmu-0` | partly | works with `simpleperf`; `arm_dsu_pmu` has to be loaded by hand |
| Clocks | several | partly | the clocks of ISP, IPE and CAM_RAWB are not in the devicetree |
| Power domains | `power-controller@10006000` | partly | the driver knows all of them, ISP, IPE and CAM_RAWB are not in the devicetree |
| Pin control, external interrupts | `pinctrl` | works | |
| Watchdog, restart mode | `watchdog@10007000` | works | |
| PMIC wrapper, MT6366 | `pwrap@10026000` | works | regulators, keys, ADC, sound |
| eFuse | `efuse@11c10000` | works | |
| Temperature sensors of the SoC (LVTS) | `lvts@1100B000` | works | without patch `mainline/0048` all of them were missing after 3 of 43 boots, with it after none of 111. Without `mainline/0090` they return no value after the first deep sleep; Android also starts without them |
| Board sensors 1 to 4 | `/thermal-ntc1` to `4` | works | battery, case and charger; the sensor in the PMIC is missing |
| Limits when hot | `/charger-cooler`, `/backlight-cooler` | partly | battery, case and board slow down CPU, GPU and charging in steps, tested with a simulated temperature. The backlight takes at most 80, 50 and 32 % of the brightness when the case reaches 41, 43 and 46 °C, 1 % every 5 s, `mainline/0042`, tested by lowering the first temperature. 15 minutes of video at full brightness brought the case to 32 °C. Xiaomi does this in its own Android with values that are not known: these come from another Xiaomi device |
| Limits when the battery is weak | `/low_battery_throttling`, `/pbm`, `/bp_thl` | works | below 3250 mV the CPU slows down to 900 MHz; below 3100 mV or above 7 A the GPU slows down to 467 MHz as well. Tested with raised thresholds |
| GPU Mali-G57 MC2 | `mali@13000000` | works | `panfrost`, 390 to 1003 MHz with the voltages of the vendor kernel, throttles at 75 °C; OpenGL ES 3.2 with the Android Extension Pack, WebGL 1 and 2. One page fault after an app was killed, see [known problems](BUILDING.md#known-problems). Vulkan (PanVK) is off by default, the switch is in the display settings and needs a restart. With it on, the settings and the clock draw through Vulkan, WebGL and WebGPU run. 1650 of the 1654 Vulkan tests that apply passed; it is not certified |
| Helper processors SSPM, MCUPM | `/sspm@10400000`, `/mcupm@0c540000` | not needed | the firmware of the bootloader runs, Linux does not talk to it |
| Memory and core voltage scaling (DVFSRC) | `dvfsrc@10012000` | works | follows the requests of display, GPU, decoder, encoder, camera and microSD. Current of the whole tablet before and after: awake with the display off 66.7 and 48.7 mA, home screen 178.7 and 158.0 mA, video 1080p60 383 and 371 mA, 1440p60 364 and 359 mA |
| Bandwidth control | `interconnect`, `/mmdvfs` | works | part of the scaling above, the display had no underrun |
| Deep sleep of the SoC (SPM) | `sleep@10006000` | partly | standby is `s2idle` with WiFi: 39 mA with steps A and B, 36 mA with C, 10 mA over one hour with D: memory in self-refresh, the 26 MHz oscillator off 94 % of the time, measured with MediaTek's radio drivers. With the open ones 9.9 mA and 91 % over one hour. USB was switched off as a wakeup source for these measurements. The tablet woke up from 50 such sleeps with working USB. A to D are on by default; the power key, a double tap and the USB cable wake the tablet up, the cover was not tested |
| Clock gating by hardware (DCM) | `/dcm@10001000` | works | the bootloader sets all switches, Linux leaves them alone |
| Spread spectrum | `/fhctl@1000ce00` | missing | |
| DMA (CQDMA, UART) | `cq_dma@10212000` | missing | |
| Serial ports | `serial@11002000` | not needed | not reachable on the tablet |
| IOMMU, SMI | `iommu@14016000` | works | display, decoder, encoder, camera. Earlier kernels sometimes reported one read fault when the display turned on; none in the last 120 times |
| Command queue (GCE) | `gce@10228000` | missing | not needed: the display works without it |
| Sensor hub (SCP) | `scp@10500000` | not needed | the sensors are connected to the CPU directly |
| Video processor (VCP) | `vcp@1ec00000` | not needed | decoder and encoder do not need it |
| Real-time clock | in the MT6366 | works | Xiaomi counts the years from 1968 |
| Random generator | `/hwrng` | works | through the firmware |
| Crash log (ramoops) | `/reserved-memory` | not needed | set up, but every restart is a full reset by the PMIC and the memory loses its contents. The log of a crash is in `/data/vendor/kernellog` |

## Battery and charging

| Part | Vendor node | State | Notes |
|---|---|---|---|
| Charger Silergy SY6970 | `i2c@11017000/bq2589x@6A` | works | driver `bq25890`; 1.5 A at a PC port that offers it, 0.5 A at others, 2 A from a 5 V charger |
| Fast charging with 9 V | `/pe`, `/pe2`, `/pdc` | partly | Quick Charge 2.0 with the currents of Xiaomi's kernel: 2.05 A at 9 V, up to 3.6 A into the battery. On the tablet tested with 1.5 A at 9 V, which gave 2.3 A into the battery, and with one charger; the full current with a simulated charger only. Pump Express is not used, and Xiaomi's kernel does not use it either: its driver for this charger chip lacks the functions for it |
| Coulomb counter | `mtk_gauge` in the MT6366 | works | level, current and learned capacity; the scale was not checked against the charger |
| Protection by temperature | `/lk_charger` | works | with simulated temperatures; the real ones reached 32 °C while charging |
| Battery ID | `bat_id_adc` | missing | one fixed table |

## Display

| Part | Vendor node | State | Notes |
|---|---|---|---|
| Panel `0x36`, DSI over C-PHY | `dsi@14013000/panel1@0` | works | 1200 × 2000, 90 and 60 Hz |
| Panels `0x44`, two versions | `panel2@0`, `panel3@0` | untested | built in with the values of Xiaomi's kernel. The kernel picks the panel, its supply voltage and the touch firmware by the name the bootloader passes. The commands were compared in QEMU, no such tablet was here |
| Memory size, 4 or 6 GB | `/memory` | partly | taken from the bootloader, with all areas it has reserved. 4 GB works, 6 GB ran only in QEMU |
| Display path OVL0 to DITHER | `disp_ovl0@14005000` … | works | |
| Picture improvement (AAL, COLOR) | `disp_aal0@1400c000` | works | colours with the register values of Xiaomi's system. Dark areas get brighter from 8000 lx on, by a model of 45 pictures measured on Xiaomi's system, on average 8 of 255 steps away from it. Tested with simulated light, not in the sun |
| OVL0_2L, RSZ0, WDMA0 | `disp_ovl0_2l@14006000` … | not needed | the GPU does this work |
| Backlight KTZ8866 | `i2c@1101a000/gate_ic@11` | works | also the panel supply, off in standby. Brightness table and full current of Xiaomi's kernel, `mainline/0040`: 2048 steps, the slider reaches the last one |

## Input and sensors

| Part | Vendor node | State | Notes |
|---|---|---|---|
| Touchscreen NT36523 | `spi0@1100a000/novatek@0` | works | ten fingers, firmware from the own tablet |
| Tap to wake | same | works | a double tap, off by default. The touch controller and the panel keep their supplies in standby for it. It costs about 3 mA in standby: 12.6 and 14.8 mA with it, 9.9 to 10.9 without, measured over 100 s each with WiFi off |
| Power key | `mt6366keys/power` | works | turns the screen on and wakes the tablet from deep sleep with steps A to D |
| Volume keys | `mt6366keys/home`, `kp@10010000` | works | used in the recovery |
| Cover switch | `/gpio-keys/hall_key` | untested | |
| Accelerometer, Bosch, ID `0x10` | `spi2@11012000` | works | registers like the BMA422, the exact model is unknown |
| Step counter | same | partly | Android's sensor service counts from the acceleration, only while an app asks; it does not wake the tablet for it. Tested with computed data, not by walking. The sensor refuses the files of Bosch that count steps, see [HELP-WANTED.md](HELP-WANTED.md#step-counter) |
| Light sensor BU27030 | I2C 1, 0x38 | works | the factor for the cover glass is an estimate |
| Proximity sensor SX9325 at the antennas | I2C 1, 0x28 | partly | all three electrodes measure, the effect of a hand was not tested. Android shows it as the sensor `mainline.sensor.sar` with three values, not as a proximity sensor, because it is not at the screen. It sleeps until an app uses it. Nothing lowers the transmit power with it, see [HELP-WANTED.md](HELP-WANTED.md#proximity-sensor-at-the-antennas) |

## Video and cameras

| Part | Vendor node | State | Notes |
|---|---|---|---|
| Video decoder | `vdec@16000000` | works | H.264, HEVC, VP9 up to 2560 × 1440, HEVC and VP9 also with 10 bit; 63 clips bit-exact against software. AV1 in software |
| Video encoder | `venc@17000000` | works | H.264 and HEVC up to 1080p at 30 fps, HEVC also with constant quality for HEIC pictures. At low bit rates H.264 is worse than the software encoder, about 6 dB in a 640 × 360 call |
| JPEG encoder, scaler (MDP) | `jpgenc@17030000`, `mdp@1f000000` | missing | nothing in this Android would use them, see [HELP-WANTED.md](HELP-WANTED.md) |
| Rear camera GC08A3 | `i2c@11eb2000/camera_main@20` | works | 8 MP photos, 1080p video at 30 fps with the full field of view, from 1632x1224 binned in the sensor. In low light 8 raw images are merged to one photo, and videos are smoothed over time |
| Front camera HI846 | `i2c@11eb1000/camera_sub@40` | works | same, four sizes up to 3264 × 2448 |
| Autofocus motor | `i2c@11eb2000/camera_main_af@18` | works | |
| Camera EEPROMs | `camera_eeprom0@51` | partly | values of one tablet are fixed in the tuning files |
| Camera receiver SENINF, CAMSV | `seninf1@1a004000`, `camsv2_legacy@1a092000` | works | under load an earlier driver once warned about a buffer at the stop; the fix is only tested in QEMU. With a busy GPU and 3264x2448: 9964 pictures in 10 minutes without an overrun of the FIFO |
| Camera ISP, first stage (CAM A) | `cam1_legacy@1a030000` | partly | crops and scales the picture of one camera. Preview and video of the camera app do not need it, as both sensors deliver small pictures; it serves sizes in between, such as 1280x960. Colours and noise reduction stay on the CPU. If it stops, the CPU takes over after 2.3 s |
| Camera ISP, the rest | `dip_a0@15021000` … | missing | no open driver; libcamera's software ISP is used |

## Sound

| Part | Vendor node | State | Notes |
|---|---|---|---|
| Audio front end, codec in the MT6366 | `mt6789-afe-pcm@11210000` | works | |
| 4 amplifiers SIA8159 | `i2c@11015000/sipa_i2c@28` … | works | |
| 2 microphones | `sound` | works | several apps can record at the same time |
| Analog headphones at USB-C | `i2c@1101a000/et7480@42`, `accdet` | untested | sound, microphone and three buttons are built in. On the tablet the switch goes to audio and back, and Android changes the output. No adapter was here, see [HELP-WANTED.md](HELP-WANTED.md#analog-headphones-at-usb-c) |
| Voice over Bluetooth | `mtk-btcvsd-snd@18050000` | works | microphone and output of a headset in calls, with mSBC and CVSD, `mainline/0240`; only with the open drivers. LC3 and older headsets were not tried, CVSD was forced with a headset that also knows mSBC |

## Radio

There are two sets of drivers: the open ones, `mt7615e` and `btmtkuart` with `mainline/0170` to `0187`, `0239` and `0240`, and MediaTek's as modules, see `treiber/`. The boot image picks one of them, the open ones are the default, see [BUILDING.md](BUILDING.md#open-drivers-for-wifi-and-bluetooth). Both need the same closed firmware from the own tablet. [HELP-WANTED.md](HELP-WANTED.md#wifi-and-bluetooth) says what the open ones lack.

The column "State" holds for both sets unless the notes say something else.

| Part | Vendor node | State | Notes |
|---|---|---|---|
| WiFi | `wifi@18000000`, `consys@18002000` | works | 5 GHz with WPA3 at 433 Mbit/s; 2.4 GHz is slow while a USB cable to a computer is connected, as with the normal build. Open driver: 240 to 322 Mbit/s to the tablet and 182 to 220 from it, 114 and 164 at -66 dBm, 10 minutes in each direction without a pause, MediaTek's 239 to the tablet; reconnects with the screen off, the connection survives a short sleep; Android sets the country, with the limits of 232 countries and never above those of `regulatory.db` |
| Bluetooth | `btif@1100c000` | works | a headset connects and gets music with LDAC at 990 kbit/s, no packet lost. A mouse and a DAC work for a tester, a keyboard was not tried. Voice is a block of its own, see "Voice over Bluetooth" |
| Hotspot | – | partly | starts on 2.4 GHz with WPA2 and WPA3, with the open driver also on 5 GHz with 80 MHz; another device sees it. No device has joined it yet. With the open driver it runs beside the WiFi connection, on the same channel or, if that one needs radar detection, on another; tested beside channel 100. With MediaTek's driver the WiFi connection ends while it runs |
| Wi-Fi Direct | – | partly | open driver only: search, and a group on 2.4 and 5 GHz beside a WiFi connection. No second device has joined yet |
| Sleep of the radio | – | works | open driver: the radio's processor sleeps, the 26 MHz oscillator is off 91 % of the time with both radios on. In 4 of 10 starts of one test and in none of 25 later ones an answer to the sleep command arrived cut off; the driver catches that, see [HELP-WANTED.md](HELP-WANTED.md#wifi-and-bluetooth) |
| Miracast | – | missing | |

## USB and storage

| Part | Vendor node | State | Notes |
|---|---|---|---|
| USB device | `usb0@11200000` | works | adb, MTP, accessory mode (Android Open Accessory 2); without DMA |
| USB host, 5 V output | same | works | USB sound cards played for a tester. A TempoTec March III (high speed, 192 kHz) was silent although the tablet sent the music, until its cable was plugged in again; it has played with every cable since, the cause is open. A DAC crackled quietly up to TEST11, because the CPU has to load every packet within 125 us and was late at times. `mainline/0237` and `0238` use the queue of the controller instead since TEST12, as the stock system does. As a gadget the tablet lost no packet with it, under load on all CPUs. A tester plays 192 kHz without a crackle. Up to TEST12 the tablet could restart when a sound card stopped, for example with Poweramp; `mainline/0236` corrects this. Unplugging a sound card while it plays was tested with emulated transfers. Sticks, mice and network adapters were not tried. With TEST6 a PC did not see the tablet after a sound card until a restart; `mainline/0106` and `0109` are meant to correct this, tested in QEMU only. Do not connect a hub with a power supply of its own: a voltage from outside below 5.3 V is not recognized |
| USB-C port controller WUSB3801 | `i2c@11e00000/wusb3801@60` | works | tested at a PC, the other role with a USB sound card |
| Internal storage UFS 2.2 | `ufshci@11270000` | works | the clocks stop when it has nothing to do: awake with the display off the tablet draws 46 instead of 58 mA, measured three times in turns. The storage itself does not sleep while the system is awake |
| Encryption in the UFS controller | same | works | 280 MB/s when writing, 940 MB/s when reading. The CPU gives 280 and 271 MB/s and takes over when the engine is missing at the start; the format is the same |
| microSD | `mmc@11240000` | works | up to SDR104, 84 MiB/s; a file through the file system is written at 48 MB/s and read at 76 MB/s. Asks for 650 mV core voltage while the card is accessed, like the vendor kernel. Android shows a card once the tablet is unlocked |

## Security

| Part | Vendor node | State | Notes |
|---|---|---|---|
| Secure world (MICROTRUST) | `/utos` | partly | off by default. Android starts with its KeyMint and Gatekeeper. With `tee-schreiben` a PIN works, also after a restart and after deep sleep, as does the waiting time after wrong PINs. Without it a PIN cannot be set |
| RPMB | in the UFS | partly | reads work. The driver refuses all writes by default; with the switch `tee-schreiben` the TEE may write, only the key of the RPMB stays locked. **Writes cannot be undone**, and both slots share the RPMB, see [BUILDING.md](BUILDING.md#key-store-in-the-tee) |
| Widevine | – | partly | L3 starts, playback not tested |
| Crypto blocks of the SoC | `dxcc_sec@10210000` … | not needed | belong to the secure world |

## Nodes without hardware

For those who compare the devicetrees: Xiaomi's describes these parts, too, but the tablet does not have them. A bound driver in the vendor kernel proves nothing, the one of `lm3643` never reads the chip.

| Part | Checked how |
|---|---|
| Flash LED `lm3643` | no answer on I2C, also with its enable pin on; no LED at the camera |
| Amplifier `rt5512`, regulator `rt5133`, USB-C chip `fusb303` | no answer on I2C; the vendor kernel binds no driver |
| Touch `gt9886`, `gt9896s` | no answer on I2C from the `gt9886`; the touch controller is the NT36523 |
| Fingerprint reader | a node without pins or bus |
| Infrared sender | Xiaomi's system has no service for it |
| Vibration motor | Xiaomi's system has no service for it; the regulator `vibr` supplies the focus motor |
| Active pen | enabled only for the two Goodix controllers |
