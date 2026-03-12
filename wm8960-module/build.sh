#!/bin/bash
# Build the WM8960 kernel module for Orange Pi Zero 2W (Armbian sunxi64)
#
# Prerequisites:
#   sudo apt-get install linux-headers-current-sunxi64 build-essential curl
#
# Usage:
#   ./build.sh          # Build only
#   ./build.sh install  # Build and install

set -e

KVER=$(uname -r)
KNUM=$(echo "$KVER" | sed 's/-.*//')
HEADERS="/usr/src/linux-headers-$KVER"

echo "Kernel: $KVER (base version: $KNUM)"
echo "Headers: $HEADERS"

# Check prerequisites
if [ ! -d "$HEADERS" ]; then
    echo "ERROR: Kernel headers not found. Install with:"
    echo "  sudo apt-get install linux-headers-current-sunxi64"
    exit 1
fi

# Fix Armbian kernel header version string bug
# The headers package sometimes has "6.12.58" instead of "6.12.58-current-sunxi64"
CURRENT_UTS=$(grep UTS_RELEASE "$HEADERS/include/generated/utsrelease.h" | grep -o '"[^"]*"' | tr -d '"')
if [ "$CURRENT_UTS" != "$KVER" ]; then
    echo "Fixing version string: $CURRENT_UTS -> $KVER"
    sudo sed -i "s/UTS_RELEASE \"[^\"]*\"/UTS_RELEASE \"$KVER\"/" \
        "$HEADERS/include/generated/utsrelease.h"
    sudo sed -i "s/.*/$KVER/" \
        "$HEADERS/include/config/kernel.release"
fi

# Download WM8960 source from matching kernel version
if [ ! -f wm8960.c ] || [ ! -f wm8960.h ]; then
    echo "Downloading WM8960 source from kernel v$KNUM..."
    curl -sL "https://raw.githubusercontent.com/torvalds/linux/v$KNUM/sound/soc/codecs/wm8960.c" -o wm8960.c
    curl -sL "https://raw.githubusercontent.com/torvalds/linux/v$KNUM/sound/soc/codecs/wm8960.h" -o wm8960.h

    if [ ! -s wm8960.c ]; then
        echo "ERROR: Failed to download. Trying base version..."
        # Try without patch version (e.g., v6.12 instead of v6.12.58)
        KBASE=$(echo "$KNUM" | sed 's/\.[0-9]*$//')
        curl -sL "https://raw.githubusercontent.com/torvalds/linux/v$KBASE/sound/soc/codecs/wm8960.c" -o wm8960.c
        curl -sL "https://raw.githubusercontent.com/torvalds/linux/v$KBASE/sound/soc/codecs/wm8960.h" -o wm8960.h
    fi

    if [ ! -s wm8960.c ]; then
        echo "ERROR: Could not download WM8960 source"
        exit 1
    fi
    echo "Downloaded $(wc -l < wm8960.c) lines"
fi

# Build
echo "Building snd-soc-wm8960.ko..."
make clean 2>/dev/null || true
make

# Verify
echo ""
modinfo snd-soc-wm8960.ko | grep -E "vermagic|description"
echo ""
echo "SUCCESS: snd-soc-wm8960.ko built!"

# Install if requested
if [ "$1" = "install" ]; then
    echo "Installing module..."
    make install
    sudo modprobe snd-soc-wm8960
    echo "snd-soc-wm8960" | sudo tee /etc/modules-load.d/wm8960.conf
    echo "Module installed and loaded!"
    lsmod | grep wm8960
fi
