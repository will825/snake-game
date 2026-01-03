# Snake Game

A classic Snake game built on a Raspberry Pi using an 8x8 LED matrix,
analog joystick input, and simple sound feedback.

This project combines hardware interaction, real-time input handling,
and game logic using Python and GPIO.

## Hardware
- Raspberry Pi 3 Model B
- MAX7219 8x8 LED matrix (SunFounder kit)
- Analog joystick (via ADC0834)
- Start button
- Buzzer

## Features
- Real-time Snake gameplay on an LED matrix
- Analog joystick control
- Start/stop button
- Sound feedback using a buzzer
- Runs directly on Raspberry Pi using GPIO

## Wiring
See [`docs/wiring.md`](docs/wiring.md) for full pin mappings and hardware notes.

## Software Requirements
This project uses Python 3 and the following libraries:
- `luma.core`
- `luma.led-matrix`
- `RPi.GPIO`

Install dependencies with:
```bash
pip install -r requirements.txt```

Running the Game
Activate your virtual environment (if used), then run:
python snake_matrix_plus.py
Press the start button to begin the game.
