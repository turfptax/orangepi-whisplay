#!/usr/bin/env python3
"""Patch WhisPlay.py to add Orange Pi Zero 2W support."""

import sys

filepath = '/home/turfptax/Whisplay/Driver/WhisPlay.py'

with open(filepath, 'r') as f:
    content = f.read()

# ---- 1. Platform detection: add OrangePi ----
content = content.replace(
    '            elif "Radxa" in model:\n                return "radxa", model',
    '            elif "Radxa" in model:\n                return "radxa", model\n            elif "OrangePi" in model or "Orange Pi" in model:\n                return "orangepi", model'
)

# ---- 2. Compatible string check for orangepi ----
content = content.replace(
    '            if "radxa" in compat.lower():',
    '            if "orangepi" in compat.lower() or "xunlong" in compat.lower():\n                parts = compat.split(\'\\0\')\n                model = parts[0] if parts else "Unknown Orange Pi"\n                return "orangepi", model\n            if "radxa" in compat.lower():'
)

# ---- 3. GPIO import for orangepi ----
content = content.replace(
    'elif PLATFORM == "radxa":\n    import gpiod',
    'elif PLATFORM in ("radxa", "orangepi"):\n    import gpiod'
)

# ---- 4. Add Orange Pi Zero 2W pin map ----
orangepi_map = '''
# Based on Allwinner H618 Orange Pi Zero 2W
# gpiochip1 (300b000.pinctrl, 288 lines): PA=0, PB=32, PC=64, PD=96, PE=128, PF=160, PG=192, PH=224, PI=256
# gpiochip0 (7022000.pinctrl, 32 lines): PL=0-31
ORANGEPI_ZERO2W_PIN_MAP = {
    3:  (1, 264),   # PI8  - I2C1_SDA
    5:  (1, 263),   # PI7  - I2C1_SCL
    7:  (1, 269),   # PI13 - GPIO4 / PWM2
    8:  (1, 224),   # PH0  - UART0_TX
    10: (1, 225),   # PH1  - UART0_RX
    11: (1, 226),   # PH2  - GPIO17
    12: (1, 257),   # PI1  - GPIO18
    13: (1, 227),   # PH3  - GPIO27
    15: (1, 261),   # PI5  - GPIO22
    16: (1, 270),   # PI14 - GPIO23 / PWM3
    18: (1, 228),   # PH4  - GPIO24
    19: (1, 231),   # PH7  - SPI0_MOSI
    21: (1, 232),   # PH8  - SPI0_MISO
    22: (1, 262),   # PI6  - GPIO25
    23: (1, 230),   # PH6  - SPI0_SCLK
    24: (1, 229),   # PH5  - SPI0_CE0
    26: (1, 233),   # PH9  - SPI0_CE1
    27: (1, 266),   # PI10 - I2C2_SDA
    28: (1, 265),   # PI9  - I2C2_SCL
    29: (1, 256),   # PI0  - GPIO5
    31: (1, 271),   # PI15 - GPIO6
    32: (1, 267),   # PI11 - GPIO12 / PWM0
    33: (1, 268),   # PI12 - GPIO13 / PWM1
    35: (1, 258),   # PI2  - GPIO19
    36: (1, 76),    # PC12 - GPIO16
    37: (1, 272),   # PI16 - GPIO26
    38: (1, 260),   # PI4  - GPIO20
    40: (1, 259),   # PI3  - GPIO21
}

'''

# Insert after RADXA_CUBIE_A7Z_PIN_MAP closing
marker = "RADXA_CUBIE_A7Z_PIN_MAP = {"
idx = content.find(marker)
if idx >= 0:
    brace_count = 0
    i = idx
    while i < len(content):
        if content[i] == '{':
            brace_count += 1
        elif content[i] == '}':
            brace_count -= 1
            if brace_count == 0:
                eol = content.find('\n', i)
                content = content[:eol+1] + orangepi_map + content[eol+1:]
                break
        i += 1

# ---- 5. Add orangepi board detection function ----
content = content.replace(
    'def _detect_radxa_board():',
    '''def _detect_orangepi_board():
    """Detect specific Orange Pi board variant from device tree model string"""
    try:
        with open("/proc/device-tree/model", "r") as f:
            model = f.read().strip('\\0').strip().lower()
            if "zero 2w" in model or "zero2w" in model:
                return "zero2w"
    except Exception:
        pass
    return "zero2w"


def _detect_radxa_board():'''
)

# ---- 6. __init__ platform check ----
content = content.replace(
    '        elif self.platform == "radxa":\n            self._init_radxa()\n        else:\n            raise RuntimeError(f"Unsupported platform: {self.platform}")',
    '        elif self.platform in ("radxa", "orangepi"):\n            self._init_radxa()\n        else:\n            raise RuntimeError(f"Unsupported platform: {self.platform}")'
)

# ---- 7. _init_radxa: detect orangepi and pick pin map ----
content = content.replace(
    '    def _init_radxa(self):\n        self._radxa_board = _detect_radxa_board()\n\n        if self._radxa_board == "cubie-a7z":\n            pin_map = RADXA_CUBIE_A7Z_PIN_MAP\n        else:\n            pin_map = RADXA_ZERO3_PIN_MAP',
    '    def _init_radxa(self):\n        if self.platform == "orangepi":\n            self._radxa_board = _detect_orangepi_board()\n            pin_map = ORANGEPI_ZERO2W_PIN_MAP\n        else:\n            self._radxa_board = _detect_radxa_board()\n            if self._radxa_board == "cubie-a7z":\n                pin_map = RADXA_CUBIE_A7Z_PIN_MAP\n            else:\n                pin_map = RADXA_ZERO3_PIN_MAP'
)

# ---- 8. SPI bus selection for orangepi ----
content = content.replace(
    '        # Initialize SPI (board-specific SPI bus)\n        self.spi = spidev.SpiDev()\n        if self._radxa_board == "cubie-a7z":',
    '        # Initialize SPI (board-specific SPI bus)\n        self.spi = spidev.SpiDev()\n        if self.platform == "orangepi":\n            self.spi.open(0, 0)  # SPI0, CS0 (Allwinner H618 Orange Pi)\n            self.spi.max_speed_hz = 48_000_000\n        elif self._radxa_board == "cubie-a7z":'
)

# ---- 9-13. Replace all remaining "radxa" platform checks with ("radxa", "orangepi") ----
# These are the cross-platform helpers and cleanup
replacements = [
    ('elif self.platform == "radxa":\n            # Radxa uses software PWM mode',
     'elif self.platform in ("radxa", "orangepi"):\n            # Radxa/OrangePi uses software PWM mode'),
    ('        if self.platform == "rpi":\n            GPIO.output(pin, GPIO.HIGH if value else GPIO.LOW)\n        elif self.platform == "radxa":',
     '        if self.platform == "rpi":\n            GPIO.output(pin, GPIO.HIGH if value else GPIO.LOW)\n        elif self.platform in ("radxa", "orangepi"):'),
    ('        if self.platform == "rpi":\n            return GPIO.input(pin)\n        elif self.platform == "radxa":',
     '        if self.platform == "rpi":\n            return GPIO.input(pin)\n        elif self.platform in ("radxa", "orangepi"):'),
    ('        if self.platform == "rpi":\n            GPIO.cleanup()\n        elif self.platform == "radxa":',
     '        if self.platform == "rpi":\n            GPIO.cleanup()\n        elif self.platform in ("radxa", "orangepi"):'),
]

for old, new in replacements:
    content = content.replace(old, new)

# Also fix the backlight PWM creation lines that reference "radxa"
content = content.replace(
    '                elif self.platform == "radxa":\n                    led_line = self._gpio_lines[self.LED_PIN]\n                    self.backlight_pwm = SoftPWM(led_line.set_value, 1000, stop_value=1)',
    '                elif self.platform in ("radxa", "orangepi"):\n                    led_line = self._gpio_lines[self.LED_PIN]\n                    self.backlight_pwm = SoftPWM(led_line.set_value, 1000, stop_value=1)',
    1  # Only replace first occurrence
)

# Fix set_backlight_mode too
content = content.replace(
    '            elif self.platform == "radxa":\n                led_line = self._gpio_lines[self.LED_PIN]\n                self.backlight_pwm = SoftPWM(led_line.set_value, 1000, stop_value=1)',
    '            elif self.platform in ("radxa", "orangepi"):\n                led_line = self._gpio_lines[self.LED_PIN]\n                self.backlight_pwm = SoftPWM(led_line.set_value, 1000, stop_value=1)'
)

# Fix the error message for pin map lookup
content = content.replace(
    'raise RuntimeError(f"Physical pin {pin} is not defined in Radxa Zero 3W pin map")',
    'raise RuntimeError(f"Physical pin {pin} is not defined in pin map for {self.platform}")'
)

with open(filepath, 'w') as f:
    f.write(content)

print("SUCCESS: WhisPlay.py patched for Orange Pi Zero 2W support!")
print(f"Platform detection: orangepi")
print(f"Pin map: ORANGEPI_ZERO2W_PIN_MAP (gpiochip1, H618)")
print(f"SPI: spidev0.0")
