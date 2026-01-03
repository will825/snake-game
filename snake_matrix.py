import time
import random
import RPi.GPIO as GPIO

from luma.core.interface.serial import spi, noop
from luma.led_matrix.device import max7219
from luma.core.render import canvas

# -------------------------
# GPIO pin choices (BCM)
# -------------------------
ADC_CS  = 17
ADC_CLK = 22
ADC_DI  = 27
ADC_DO  = 24  # NOTE: MUST be through the divider!

JOY_SW  = 5   # joystick pushbutton (active-low with pull-up)

# -------------------------
# ADC0834 bit-bang read
# Channels: 0..3 map to CH0..CH3
# Command sequence: Start(1), SGL(1), ODD, SEL
# -------------------------
def adc_setup():
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)

    GPIO.setup(ADC_CS, GPIO.OUT, initial=1)
    GPIO.setup(ADC_CLK, GPIO.OUT, initial=0)
    GPIO.setup(ADC_DI, GPIO.OUT, initial=0)
    GPIO.setup(ADC_DO, GPIO.IN)

    GPIO.setup(JOY_SW, GPIO.IN, pull_up_down=GPIO.PUD_UP)

def adc_read(channel: int) -> int:
    if channel < 0 or channel > 3:
        raise ValueError("ADC0834 channel must be 0..3")

    odd = channel & 1
    sel = (channel >> 1) & 1

    GPIO.output(ADC_CS, 0)
    time.sleep(0.000002)

    # helper to clock out one bit on DI
    def write_bit(bit):
        GPIO.output(ADC_DI, 1 if bit else 0)
        GPIO.output(ADC_CLK, 1)
        time.sleep(0.000002)
        GPIO.output(ADC_CLK, 0)
        time.sleep(0.000002)

    # Start bit = 1
    write_bit(1)
    # Single-ended = 1
    write_bit(1)
    # ODD
    write_bit(odd)
    # SEL
    write_bit(sel)

    # Read 8 bits (MSB first)
    value = 0
    for _ in range(8):
        GPIO.output(ADC_CLK, 1)
        time.sleep(0.000002)
        GPIO.output(ADC_CLK, 0)
        time.sleep(0.000002)
        value = (value << 1) | GPIO.input(ADC_DO)

    GPIO.output(ADC_CS, 1)
    return value

# -------------------------
# MAX7219 setup (SPI)
# -------------------------
serial = spi(port=0, device=0, gpio=noop())  # CE0
device = max7219(serial, width=8, height=8, rotate=0)
device.contrast(12)  # 0..255

# -------------------------
# Snake helpers
# -------------------------
W, H = 8, 8

def wrap(p):
    return (p[0] % W, p[1] % H)

def place_food(snake):
    while True:
        f = (random.randrange(W), random.randrange(H))
        if f not in snake:
            return f

def get_direction_from_joystick(x, y, dead=25):
    # x,y are 0..255
    # center around ~128
    dx = x - 128
    dy = y - 128

    # deadzone: ignore small movement
    if abs(dx) < dead and abs(dy) < dead:
        return None

    # choose dominant axis
    if abs(dx) > abs(dy):
        return (1, 0) if dx > 0 else (-1, 0)
    else:
        return (0, 1) if dy > 0 else (0, -1)

def opposite(a, b):
    return a and b and (a[0] == -b[0] and a[1] == -b[1])

def draw(snake, food):
    with canvas(device) as draw:
        # draw food
        draw.point(food, fill="white")
        # draw snake
        for p in snake:
            draw.point(p, fill="white")

# -------------------------
# Main game
# -------------------------
def main():
    adc_setup()

    snake = [(3, 4), (2, 4), (1, 4)]
    direction = (1, 0)
    food = place_food(snake)

    speed = 0.20  # seconds per tick

    try:
        while True:
            # read joystick
            x = adc_read(0)  # CH0 = VRx
            y = adc_read(1)  # CH1 = VRy
            nd = get_direction_from_joystick(x, y)

            if nd and not opposite(nd, direction):
                direction = nd

            # button press = restart
            if GPIO.input(JOY_SW) == 0:
                snake = [(3, 4), (2, 4), (1, 4)]
                direction = (1, 0)
                food = place_food(snake)
                time.sleep(0.25)

            head = snake[0]
            new_head = wrap((head[0] + direction[0], head[1] + direction[1]))

            # collision with self => reset
            if new_head in snake:
                snake = [(3, 4), (2, 4), (1, 4)]
                direction = (1, 0)
                food = place_food(snake)
                continue

            snake.insert(0, new_head)

            if new_head == food:
                food = place_food(snake)
                speed = max(0.07, speed * 0.97)  # speed up gradually
            else:
                snake.pop()

            draw(snake, food)
            time.sleep(speed)

    finally:
        GPIO.cleanup()

if __name__ == "__main__":
    main()

