# Wiring Reference (BCM)

GPIO numbering uses **BCM mode**.

This project uses a MAX7219 8x8 LED DOT matrix, an analog joystick read through an ADC0834,
a start button, and a buzzer.

## Raspberry Pi SPI (MAX7219 LED Matrix)
The display is configured as:
- `spi(port=0, device=0)` → **CE0**

| MAX7219 Pin | Raspberry Pi |
|------------|--------------|
| VCC        | 5V (or 3.3V depending on your module) |
| GND        | GND |
| DIN        | SPI MOSI (GPIO 10) |
| CLK        | SPI SCLK (GPIO 11) |
| CS / LOAD  | SPI CE0 (GPIO 8) |

## ADC0834 (Analog Joystick)
ADC pins are bit-banged via GPIO:

| ADC0834 Pin / Signal | Raspberry Pi GPIO |
|----------------------|-------------------|
| CS                   | GPIO 17 |
| CLK                  | GPIO 22 |
| DI (data in)         | GPIO 27 |
| DO (data out)        | GPIO 24 *(use voltage divider: 5V → 3.3V)* |

## Joystick + Buttons
| Part | Signal | Raspberry Pi GPIO |
|------|--------|-------------------|
| Joystick switch | JOY_SW (active-low) | GPIO 5 |
| Start button | START_BTN (active-low) | GPIO 6 |

## Buzzer
| Part | Signal | Raspberry Pi GPIO |
|------|--------|-------------------|
| Buzzer | BUZZER_PIN | GPIO 18 |

## Notes
- Enable SPI: `raspi-config` → Interface Options → SPI → Enable
- Ensure all components share a common ground.
- If your MAX7219 module is powered from 5V, confirm its logic-level compatibility with the Pi.
- ADC0834 DO line must be reduced to 3.3V logic using a voltage divider.
