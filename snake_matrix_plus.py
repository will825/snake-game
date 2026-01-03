import time
import random
import RPi.GPIO as GPIO

from luma.core.interface.serial import spi, noop
from luma.led_matrix.device import max7219
from luma.core.render import canvas

from luma.core.virtual import viewport
from luma.core.legacy import text
from luma.core.legacy.font import proportional, LCD_FONT

# -------------------------
# CONFIG
# -------------------------

# If your text is upside down, try rotate=2 first.
# rotate: 0, 1, 2, 3 (each is 90 degrees)
DISPLAY_ROTATE = 2

# Scrolling speed (bigger = slower)
SCROLL_SPEED = 0.06

# Joystick behavior
DEADZONE = 35        # bigger deadzone reduces drift (try 30–50)
TURN_COOLDOWN = 0.10 # seconds; prevents rapid flip-flopping

# Sound
BUZZER_ENABLED = True
ACTIVE_BUZZER = False   # True if your buzzer just beeps on HIGH; False if passive piezo
BUZZER_PIN = 18         # BCM 18 (PWM-capable)

# -------------------------
# GPIO (BCM)
# -------------------------
ADC_CS  = 17
ADC_CLK = 22
ADC_DI  = 27
ADC_DO  = 24   # MUST be through divider (5V->3.3V)

JOY_SW    = 5   # optional restart/stop (active-low)
START_BTN = 6   # Start/Stop button (active-low)

# -------------------------
# Display (MAX7219)
# -------------------------
serial = spi(port=0, device=0, gpio=noop())  # CE0
device = max7219(serial, width=8, height=8, rotate=DISPLAY_ROTATE)
device.contrast(18)

W, H = 8, 8

# -------------------------
# Sound helpers
# -------------------------
_pwm = None

def sound_setup():
    global _pwm
    if not BUZZER_ENABLED:
        return
    GPIO.setup(BUZZER_PIN, GPIO.OUT, initial=0)
    if not ACTIVE_BUZZER:
        _pwm = GPIO.PWM(BUZZER_PIN, 440)
        _pwm.start(0)

def sound_cleanup():
    global _pwm
    if _pwm is not None:
        _pwm.stop()
        _pwm = None
    if BUZZER_ENABLED:
        GPIO.output(BUZZER_PIN, 0)

def beep_active(dur=0.05):
    GPIO.output(BUZZER_PIN, 1)
    time.sleep(dur)
    GPIO.output(BUZZER_PIN, 0)

def tone(freq=880, dur=0.05, duty=50):
    # Passive buzzer tone using PWM
    global _pwm
    if not BUZZER_ENABLED:
        return
    if ACTIVE_BUZZER:
        beep_active(dur)
        return
    if _pwm is None:
        return
    _pwm.ChangeFrequency(freq)
    _pwm.ChangeDutyCycle(duty)
    time.sleep(dur)
    _pwm.ChangeDutyCycle(0)

def s_turn():
    # subtle click
    tone(660, 0.02, duty=25)

def s_food():
    tone(988, 0.05)
    tone(1319, 0.05)

def s_game_over():
    tone(330, 0.10)
    tone(220, 0.18)

def s_start_stop():
    tone(880, 0.06)

# -------------------------
# ADC0834 setup + read
# -------------------------
def setup_gpio():
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)

    GPIO.setup(ADC_CS, GPIO.OUT, initial=1)
    GPIO.setup(ADC_CLK, GPIO.OUT, initial=0)
    GPIO.setup(ADC_DI, GPIO.OUT, initial=0)
    GPIO.setup(ADC_DO, GPIO.IN)

    GPIO.setup(JOY_SW, GPIO.IN, pull_up_down=GPIO.PUD_UP)
    GPIO.setup(START_BTN, GPIO.IN, pull_up_down=GPIO.PUD_UP)

    sound_setup()

def adc_read(channel: int) -> int:
    if channel < 0 or channel > 3:
        raise ValueError("ADC0834 channel must be 0..3")

    odd = channel & 1
    sel = (channel >> 1) & 1

    GPIO.output(ADC_CS, 0)
    time.sleep(0.000002)

    def write_bit(bit):
        GPIO.output(ADC_DI, 1 if bit else 0)
        GPIO.output(ADC_CLK, 1)
        time.sleep(0.000002)
        GPIO.output(ADC_CLK, 0)
        time.sleep(0.000002)

    # Start(1), SGL(1), ODD, SEL
    write_bit(1)
    write_bit(1)
    write_bit(odd)
    write_bit(sel)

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
# Text scrolling (slower)
# -------------------------
def scroll_message(msg, loops=1, speed=SCROLL_SPEED):
    v = viewport(device, width=max(8, len(msg) * 6 + 8), height=8)
    with canvas(v) as draw:
        text(draw, (0, 0), msg, fill="white", font=proportional(LCD_FONT))

    for _ in range(loops):
        for x in range(v.width - 8 + 1):
            v.set_position((x, 0))
            time.sleep(speed)

# -------------------------
# Joystick calibration + direction logic
# -------------------------
def read_center(samples=40, delay=0.01):
    # Take a bunch of samples while joystick is untouched
    xs, ys = [], []
    for _ in range(samples):
        xs.append(adc_read(0))
        ys.append(adc_read(1))
        time.sleep(delay)
    cx = sum(xs) / len(xs)
    cy = sum(ys) / len(ys)
    return cx, cy

def get_direction_from_joystick(x, y, cx, cy, dead=DEADZONE):
    dx = x - cx
    dy = y - cy

    if abs(dx) < dead and abs(dy) < dead:
        return None

    # dominant axis
    if abs(dx) > abs(dy):
        return (1, 0) if dx > 0 else (-1, 0)
    else:
        return (0, 1) if dy > 0 else (0, -1)

def opposite(a, b):
    return a and b and (a[0] == -b[0] and a[1] == -b[1])

# -------------------------
# Game logic + drawing
# -------------------------
def wrap(p):
    return (p[0] % W, p[1] % H)

def place_food(snake):
    while True:
        f = (random.randrange(W), random.randrange(H))
        if f not in snake:
            return f

def draw_game(snake, food):
    with canvas(device) as draw:
        draw.point(food, fill="white")
        for p in snake:
            draw.point(p, fill="white")

def wait_for_press(pin):
    # wait for press then release (debounce)
    while GPIO.input(pin) == 1:
        time.sleep(0.01)
    while GPIO.input(pin) == 0:
        time.sleep(0.01)

def wait_for_start():
    device.clear()
    scroll_message("SNAKE", loops=1)
    scroll_message("PRESS START", loops=1)
    wait_for_press(START_BTN)
    s_start_stop()

def main():
    setup_gpio()
    random.seed()

    try:
        while True:
            # Calibrate center before each new game session
            scroll_message("CALIBRATE", loops=1, speed=0.08)
            scroll_message("LET GO", loops=1, speed=0.08)
            cx, cy = read_center()

            wait_for_start()

            snake = [(3, 4), (2, 4), (1, 4)]
            direction = (1, 0)
            food = place_food(snake)
            score = 0
            speed = 0.22

            last_turn_time = 0.0

            while True:
                # START button acts as STOP (return to title)
                if GPIO.input(START_BTN) == 0:
                    wait_for_press(START_BTN)
                    s_start_stop()
                    break

                # optional: joystick press can also stop/restart
                if GPIO.input(JOY_SW) == 0:
                    wait_for_press(JOY_SW)
                    s_start_stop()
                    break

                x = adc_read(0)
                y = adc_read(1)

                nd = get_direction_from_joystick(x, y, cx, cy)

                # IMPORTANT: direction latches.
                # Only change direction if joystick is clearly pushed AND cooldown elapsed.
                now = time.time()
                if nd and (now - last_turn_time) > TURN_COOLDOWN and not opposite(nd, direction):
                    direction = nd
                    last_turn_time = now
                    s_turn()

                head = snake[0]
                new_head = wrap((head[0] + direction[0], head[1] + direction[1]))

                # collision
                if new_head in snake:
                    s_game_over()
                    scroll_message("GAME OVER", loops=1)
                    scroll_message(f"SCORE {score}", loops=2)
                    break

                snake.insert(0, new_head)

                if new_head == food:
                    score += 1
                    s_food()
                    food = place_food(snake)
                    speed = max(0.07, speed * 0.95)
                else:
                    snake.pop()

                draw_game(snake, food)
                time.sleep(speed)

    finally:
        sound_cleanup()
        GPIO.cleanup()

if __name__ == "__main__":
    main()
