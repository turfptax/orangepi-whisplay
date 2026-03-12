# Orange Pi Zero 2W + PiSugar WhisPlay HAT + PiSugar 3 Battery

Complete setup guide for running the **PiSugar WhisPlay HAT** (ST7789 display, WM8960 audio codec, button, RGB LED) and **PiSugar 3 battery UPS** on an **Orange Pi Zero 2W** (Allwinner H618) with Armbian.

## Hardware Stack

```
  ┌──────────────────────────┐
  │   WhisPlay HAT           │  ST7789 240x280 SPI display
  │   (top)                  │  WM8960 audio (speaker + mic)
  │                          │  Button, RGB LED
  ├──────────────────────────┤
  │   Orange Pi Zero 2W      │  Allwinner H618, 2GB RAM
  │   (middle)               │  WiFi + Bluetooth 5.0
  ├──────────────────────────┤
  │   PiSugar 3              │  Battery UPS
  │   (bottom)               │  I2C battery monitoring
  └──────────────────────────┘
```

## What This Repo Provides

- **Device tree overlays** for SPI1 display and WM8960 audio
- **WM8960 kernel module** build instructions (out-of-tree)
- **WhisPlay driver patch** for Orange Pi GPIO/SPI mapping
- **PiSugar 3 battery monitor** Python module
- **GPIO pinout reference** for the Orange Pi Zero 2W
- **Step-by-step setup guide** (this file)

## Prerequisites

- Orange Pi Zero 2W (2GB or 4GB)
- PiSugar WhisPlay HAT
- PiSugar 3 battery (optional but recommended)
- microSD card (16GB+)
- A way to flash the SD card (balenaEtcher, Rufus, `dd`, etc.)
- SSH access to the Orange Pi

---

## Step 0: Flash the Operating System

We use **Armbian** (Ubuntu Noble Server) — a lightweight, well-supported Linux distribution for ARM boards. Do **not** use the official Orange Pi OS images — they have outdated kernels and poor community support.

### Download Armbian

1. Go to the [Armbian Orange Pi Zero 2W page](https://www.armbian.com/orangepi-zero2w/)
2. Download **Ubuntu Noble** — Server variant (CLI only, no desktop)
   - Direct link: look for `Armbian_community_*.img.xz` with `noble` in the name
   - At time of writing, kernel version is **6.12.x** (sunxi64)
3. **Do not** use Debian Bookworm — Ubuntu Noble has better package support for this setup

### Flash to SD Card

**Windows** (recommended: [balenaEtcher](https://etcher.balena.io/)):
1. Download and install [balenaEtcher](https://etcher.balena.io/)
2. Click "Flash from file" and select the `.img.xz` file (no need to extract)
3. Select your SD card
4. Click "Flash!" and wait

**Linux/macOS** (using `dd`):
```bash
# Find your SD card device (be VERY careful — wrong device = data loss)
lsblk

# Flash (replace sdX with your actual device)
xzcat Armbian_community_*.img.xz | sudo dd of=/dev/sdX bs=1M status=progress
sync
```

**Alternative flashers:** [Rufus](https://rufus.ie/) (Windows), [Raspberry Pi Imager](https://www.raspberrypi.com/software/) (cross-platform)

### First Boot

1. Insert the SD card into the Orange Pi Zero 2W
2. Connect a USB-C power supply (5V/2A minimum)
3. **First boot requires a monitor + keyboard** connected via micro-HDMI and USB
4. Armbian will prompt you to:
   - Set the root password
   - Create a regular user account
   - Choose your shell (bash recommended)
5. Once logged in, connect to WiFi:

```bash
# Scan for networks
sudo nmcli dev wifi list

# Connect (replace with your SSID and password)
sudo nmcli dev wifi connect "YourNetworkName" password "YourPassword"

# Verify connection and get IP address
ip addr show wlan0
```

### Enable SSH

SSH is enabled by default on Armbian, but verify:

```bash
sudo systemctl status ssh
# Should show "active (running)"

# If not running:
sudo systemctl enable --now ssh
```

Now you can disconnect the monitor/keyboard and SSH in from another machine:

```bash
ssh your_username@<ip_address>
```

### Set Up SSH Keys (Recommended)

From your computer (not the Orange Pi):

```bash
# Generate a key if you don't have one
ssh-keygen -t ed25519

# Copy it to the Orange Pi
ssh-copy-id your_username@<ip_address>

# Windows users without ssh-copy-id:
# SSH into the Pi manually, then run:
#   mkdir -p ~/.ssh
#   echo "YOUR_PUBLIC_KEY_HERE" >> ~/.ssh/authorized_keys
#   chmod 600 ~/.ssh/authorized_keys
```

---

## Quick Start

```bash
# Clone this repo on the Orange Pi
git clone https://github.com/turfptax/orangepi-whisplay.git
cd orangepi-whisplay

# Run the full setup script
sudo bash setup.sh
```

Or follow the manual steps below.

---

## Step-by-Step Setup

### 1. Install System Dependencies

```bash
sudo apt-get update
sudo apt-get install -y \
    python3-pip python3-dev python3-smbus \
    python3-spidev python3-pil \
    i2c-tools spi-tools \
    linux-headers-current-sunxi64 \
    build-essential git
```

### 2. Install Device Tree Overlays

The Orange Pi Zero 2W requires custom device tree overlays because:
- **SPI0** is used by onboard NOR flash — the header pins are **SPI1**
- **SPI1 CS0** (pin PH5) needs explicit pin muxing (default overlay only muxes CS1)
- **WM8960** audio codec needs the Allwinner AHUB I2S system enabled

```bash
# Copy overlays to the boot partition
sudo cp overlays/sun50i-h616-spidev1-cs0.dtbo /boot/dtb/allwinner/overlay/
sudo cp overlays/sun50i-h616-wm8960.dtbo /boot/dtb/allwinner/overlay/

# Add overlays to boot config
# Edit /boot/armbianEnv.txt and add to the overlays line:
#   overlays=spidev1-cs0 i2c1-pi wm8960
sudo nano /boot/armbianEnv.txt
```

Your `armbianEnv.txt` should include:
```
overlay_prefix=sun50i-h616
overlays=spidev1-cs0 i2c1-pi wm8960
```

> **Note:** The `overlay_prefix` auto-prepends `sun50i-h616-` to each overlay name.

### 3. Build and Install the WM8960 Kernel Module

The default Armbian kernel for sunxi64 does not include the WM8960 codec driver. We build it out-of-tree:

```bash
cd wm8960-module

# Fix kernel header version string (Armbian bug)
KVER=$(uname -r)
sudo sed -i "s/UTS_RELEASE \"[^\"]*\"/UTS_RELEASE \"$KVER\"/" \
    /usr/src/linux-headers-$KVER/include/generated/utsrelease.h
sudo sed -i "s/.*/$KVER/" \
    /usr/src/linux-headers-$KVER/include/config/kernel.release

# Build the module
make

# Install it
sudo make install
sudo modprobe snd-soc-wm8960

# Auto-load on boot
echo "snd-soc-wm8960" | sudo tee /etc/modules-load.d/wm8960.conf
```

### 4. Reboot and Verify

```bash
sudo reboot
```

After reboot, verify everything:

```bash
# Check SPI device exists
ls /dev/spidev1.0
# Expected: /dev/spidev1.0

# Check I2C devices
sudo i2cdetect -y 3
# Expected: 0x1a (WM8960), 0x57 (PiSugar 3), 0x68 (RTC)

# Check sound card
cat /proc/asound/cards
# Expected: wm8960soundcard

# Test speaker
speaker-test -c 1 -t sine -l 1 -D plughw:wm8960soundcard

# Test recording (2 seconds)
arecord -D plughw:wm8960soundcard -d 2 -f S16_LE -r 16000 /tmp/test.wav
aplay -D plughw:wm8960soundcard /tmp/test.wav
```

### 5. Patch the WhisPlay Driver

If you're using the [PiSugar WhisPlay driver](https://github.com/PiSugar/Whisplay), patch it for Orange Pi support:

```bash
# Clone the WhisPlay driver if you haven't already
# git clone https://github.com/PiSugar/Whisplay.git ~/Whisplay

# Apply the patch
python3 patches/orangepi_whisplay_patch.py
```

This adds:
- `"orangepi"` platform detection
- `ORANGEPI_ZERO2W_PIN_MAP` with correct gpiochip1 line numbers
- SPI1 bus selection (instead of SPI0)
- All platform checks updated to include `"orangepi"`

### 6. PiSugar 3 Battery Monitor (Optional)

```bash
sudo pip3 install smbus2

# Test battery reading
python3 -c "
from pisugar3 import BatteryMonitor
bat = BatteryMonitor()
print(bat.get_status())
bat.stop()
"
```

---

## GPIO Pinout Reference

```
  Function       | H618 Pin | Chip:Line | HEADER | Chip:Line | H618 Pin | Function
  ---------------+----------+-----------+--------+-----------+----------+----------
         3.3V    |          |           |  1  2  |           |          | 5V
  I2C1 SDA       |   PI8    |   1:264   |  3  4  |           |          | 5V
  I2C1 SCL       |   PI7    |   1:263   |  5  6  |           |          | GND
  RST (display)  |   PI13   |   1:269   |  7  8  |   PH0     |  1:224   | UART0 TX
         GND     |          |           |  9  10 |   PH1     |  1:225   | UART0 RX
  BUTTON         |   PH2    |   1:226   | 11  12 |   PI1     |  1:257   | I2S0 BCLK
  DC (display)   |   PH3    |   1:227   | 13  14 |           |          | GND
  LED/Backlight  |   PI5    |   1:261   | 15  16 |   PI14    |  1:270   | RGB Blue
         3.3V    |          |           | 17  18 |   PH4     |  1:228   | RGB Green
  SPI1 MOSI      |   PH7    |   1:231   | 19  20 |           |          | GND
  SPI1 MISO      |   PH8    |   1:232   | 21  22 |   PI6     |  1:262   | RGB Red
  SPI1 SCLK      |   PH6    |   1:230   | 23  24 |   PH5     |  1:229   | SPI1 CS0
         GND     |          |           | 25  26 |   PH9     |  1:233   | SPI1 CS1
  I2C2 SDA       |   PI10   |   1:266   | 27  28 |   PI9     |  1:265   | I2C2 SCL
  I2S0 MCLK      |   PI0    |   1:256   | 29  30 |           |          | GND
                 |   PI15   |   1:271   | 31  32 |   PI11    |  1:267   | PWM0
  PWM1           |   PI12   |   1:268   | 33  34 |           |          | GND
  I2S0 LRCLK     |   PI2    |   1:258   | 35  36 |   PC12    |  1:76    |
                 |   PI16   |   1:272   | 37  38 |   PI4     |  1:260   | I2S0 DOUT
         GND     |          |           | 39  40 |   PI3     |  1:259   | I2S0 DIN
```

All GPIO pins are on **gpiochip1** (`300b000.pinctrl`). Use `gpiod` (libgpiod) for GPIO access — `RPi.GPIO` is not compatible.

### I2C Bus Mapping

| Linux Bus | Hardware | Header Pins | Devices |
|-----------|----------|-------------|---------|
| i2c-0 | HDMI DDC | Internal | HDMI |
| i2c-1 | r-i2c | Internal | PMIC (AXP313a @ 0x36) |
| i2c-2 | i2c3 | Internal | AC200 PHY |
| **i2c-3** | **i2c1** | **Pins 3/5** | **WM8960 (0x1a), PiSugar 3 (0x57), RTC (0x68)** |

### SPI Bus Mapping

| Linux Bus | Hardware | Header Pins | Usage |
|-----------|----------|-------------|-------|
| spi0 | SPI0 | Internal (PC0-PC4) | Onboard NOR flash - DO NOT USE |
| **spi1** | **SPI1** | **Pins 19/21/23/24** | **WhisPlay ST7789 display** |

---

## Troubleshooting

### Display not working
- Check SPI device: `ls /dev/spidev1.0`
- If missing, verify `spidev1-cs0` is in your overlays
- Check dmesg for pinmux conflicts: `dmesg | grep -i spi`

### No sound card
- Check WM8960 module: `lsmod | grep wm8960`
- If not loaded: `sudo modprobe snd-soc-wm8960`
- Check dmesg: `dmesg | grep -i wm8960`
- Verify I2C: `sudo i2cdetect -y 3` (should show 0x1a)

### WM8960 module won't load (version mismatch)
- Check vermagic: `modinfo snd-soc-wm8960 | grep vermagic`
- Must match: `uname -r`
- Fix headers and rebuild (see Step 3)

### GPIO "Device or resource busy"
- A previous process may still hold GPIO lines
- Kill it: `sudo pkill -f WhisPlay`
- Or reboot

### Battery reads -1% or 0mV
- I2C bus contention — battery retries should handle this
- Verify PiSugar 3 is detected: `sudo i2cdetect -y 3 | grep 57`

---

## Technical Details

### Why SPI1 instead of SPI0?
On the Orange Pi Zero 2W, SPI0's pins (PC0-PC4) are connected to the onboard SPI NOR flash. The header exposes SPI1 (PH5-PH8). The default Armbian `spidev1_1` overlay only configures CS1 (PH9/pin 26), but the WhisPlay HAT uses CS0 (PH5/pin 24), so we need the custom `spidev1-cs0` overlay.

### Why build WM8960 out-of-tree?
The mainline and Armbian kernels for sunxi64 don't enable `CONFIG_SND_SOC_WM8960`. Rather than rebuilding the entire kernel, we download the driver source from the matching kernel version and build just that module. The Armbian kernel headers package has a version string bug (`6.12.58` vs `6.12.58-current-sunxi64`) that we fix before building.

### Audio Architecture
The H618 uses Allwinner's AHUB (Audio Hub) architecture with BSP drivers (`snd_soc_sunxi_ahub`). The WM8960 overlay enables the AHUB I2S channel, DAM (Digital Audio Matrix), and creates a `wm8960soundcard` ALSA device. I2S0 pins (PI0-PI4) are muxed to the header for audio data.

---

## Related Projects

- **[Cortex](https://github.com/turfptax/cortex)** — Wearable AI memory system: MCP server and CLI for Cortex Link (ESP32) and Cortex Core (Pi Zero)
- **[Cortex Core](https://github.com/turfptax/cortex-core)** — The Pi-side brain: STT, display UI, audio, BLE, and HTTP API
- **[Cortex Link](https://github.com/turfptax/cortex-link)** — KeyMaster BLE server for Waveshare ESP32-S3-LCD-1.47 with OTA updates
- **[Cortex Plugin](https://github.com/turfptax/cortex-plugin)** — Claude Code plugin for the Cortex wearable AI memory system
- **[Cortex Voice Training](https://github.com/turfptax/cortex-voice-training)** — Fine-tune Whisper on Cortex recordings for improved STT accuracy
- **[OpenMuscle Hub](https://github.com/Open-Muscle/OpenMuscle-Hub)** — Open-source muscle sensing platform for wearable computing and prosthetics
- **[PiSugar WhisPlay](https://github.com/PiSugar/Whisplay)** — WhisPlay HAT driver (display, audio, GPIO)

---

## License

MIT License. Device tree overlays and scripts are provided as-is.

The WM8960 kernel module source is from the Linux kernel (GPL v2).
