#!/bin/bash
# Full setup script for WhisPlay HAT + PiSugar 3 on Orange Pi Zero 2W
# Run as root: sudo bash setup.sh

set -e

echo "============================================"
echo " Orange Pi Zero 2W + WhisPlay HAT Setup"
echo "============================================"
echo ""

# Check we're on the right hardware
if ! grep -qi "orange.pi" /proc/device-tree/model 2>/dev/null; then
    echo "WARNING: This doesn't appear to be an Orange Pi."
    echo "Model: $(cat /proc/device-tree/model 2>/dev/null || echo 'unknown')"
    read -p "Continue anyway? (y/N) " -n 1 -r
    echo
    [[ $REPLY =~ ^[Yy]$ ]] || exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# Step 1: Install system dependencies
echo ""
echo "[1/5] Installing system dependencies..."
apt-get update
apt-get install -y \
    python3-pip python3-dev python3-smbus \
    python3-spidev python3-pil \
    i2c-tools spi-tools \
    linux-headers-current-sunxi64 \
    build-essential curl

pip3 install --break-system-packages smbus2 gpiod spidev 2>/dev/null || \
    pip3 install smbus2 gpiod spidev

# Step 2: Install device tree overlays
echo ""
echo "[2/5] Installing device tree overlays..."
cp "$SCRIPT_DIR/overlays/sun50i-h616-spidev1-cs0.dtbo" /boot/dtb/allwinner/overlay/
cp "$SCRIPT_DIR/overlays/sun50i-h616-wm8960.dtbo" /boot/dtb/allwinner/overlay/

# Update armbianEnv.txt
ENVFILE="/boot/armbianEnv.txt"
if grep -q "^overlays=" "$ENVFILE"; then
    CURRENT=$(grep "^overlays=" "$ENVFILE" | sed 's/overlays=//')
    NEED_SPI=true
    NEED_I2C=true
    NEED_WM=true
    echo "$CURRENT" | grep -q "spidev1-cs0" && NEED_SPI=false
    echo "$CURRENT" | grep -q "i2c1-pi" && NEED_I2C=false
    echo "$CURRENT" | grep -q "wm8960" && NEED_WM=false

    NEW="$CURRENT"
    $NEED_SPI && NEW="$NEW spidev1-cs0"
    $NEED_I2C && NEW="$NEW i2c1-pi"
    $NEED_WM && NEW="$NEW wm8960"

    sed -i "s/^overlays=.*/overlays=$NEW/" "$ENVFILE"
else
    echo "overlays=spidev1-cs0 i2c1-pi wm8960" >> "$ENVFILE"
fi

# Ensure overlay_prefix is set
grep -q "^overlay_prefix=" "$ENVFILE" || echo "overlay_prefix=sun50i-h616" >> "$ENVFILE"

echo "Boot config updated:"
grep -E "^overlay" "$ENVFILE"

# Step 3: Build WM8960 kernel module
echo ""
echo "[3/5] Building WM8960 kernel module..."
cd "$SCRIPT_DIR/wm8960-module"
bash build.sh install

# Step 4: Verify I2C devices
echo ""
echo "[4/5] Checking I2C devices on bus 3..."
i2cdetect -y 3 2>/dev/null || echo "(I2C bus not available yet - will work after reboot)"

# Step 5: Test
echo ""
echo "[5/5] Setup complete!"
echo ""
echo "============================================"
echo " REBOOT REQUIRED"
echo "============================================"
echo ""
echo "After reboot, verify with:"
echo "  ls /dev/spidev1.0              # SPI display"
echo "  sudo i2cdetect -y 3            # I2C devices"
echo "  cat /proc/asound/cards         # Sound card"
echo "  speaker-test -c1 -tsine -l1 -D plughw:wm8960soundcard"
echo ""
read -p "Reboot now? (y/N) " -n 1 -r
echo
[[ $REPLY =~ ^[Yy]$ ]] && reboot
