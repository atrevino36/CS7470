# Thumby GPIO interrupt-to-polling latency experiment.
# Run on the physical Thumby using the web IDE, not desktop Python.
import thumby
import time
import machine
from machine import Pin
import math

FPS_VALUES = (4, 10, 20, 30, 60)
TRIALS = 20
TIMEOUT_MS = 8000
button = Pin(4, Pin.IN, Pin.PULL_UP)
press_time = -1

# Capture only the first electrical falling edge in each trial.
# Do not print, allocate containers, or perform display operations here.
def on_press(pin):
    global press_time
    if press_time == -1:
        press_time = time.ticks_us()


def show(line1, line2='', line3=''):
    thumby.display.fill(0)
    thumby.display.drawText(line1, 0, 2, 1)
    thumby.display.drawText(line2, 0, 15, 1)
    thumby.display.drawText(line3, 0, 28, 1)
    thumby.display.update()


def wait_release():
    # Require a stable release before arming another trial.
    while True:
        if not thumby.buttonU.pressed():
            time.sleep_ms(30)
            if not thumby.buttonU.pressed():
                return
        time.sleep_ms(5)


def trial(fps, number):
    global press_time
    show(str(fps) + ' FPS', 'Get ready', str(number) + '/' + str(TRIALS))
    wait_release()
    time.sleep_ms(250)
    wait_release()
    press_time = -1
    # Register the interrupt before displaying the prompt. Only the
    # frame after the prompt becomes visible is eligible for analysis.
    button.irq(trigger=Pin.IRQ_FALLING, handler=on_press, hard=True)
    try:
        show(str(fps) + ' FPS', 'Press UP', str(number) + '/' + str(TRIALS))
        start = time.ticks_us()
        if press_time != -1 and time.ticks_diff(press_time, start) < 0:
            # A press during the prompt's display update might be valid,
            # but exclude it to avoid counting setup time as polling delay.
            return 'early', None
        while time.ticks_diff(time.ticks_us(), start) < TIMEOUT_MS * 1000:
            # Poll exactly as the game does: once per display iteration.
            pressed = thumby.buttonU.pressed()
            detected = time.ticks_us()
            # Snapshot the interrupt timestamp atomically.
            irq_state = machine.disable_irq()
            edge = press_time
            machine.enable_irq(irq_state)
            if pressed and edge != -1:
                elapsed = time.ticks_diff(detected, edge)
                if elapsed >= 0:
                    return 'ok', elapsed / 1000
            # Once an electrical press has been captured, a released
            # button before polling counts as a missed press. A very
            # short pulse or switch bounce can also cause this result.
            if edge != -1 and not pressed:
                return 'missed', None
            thumby.display.update()
        return ('missed' if press_time != -1 else 'timeout'), None
    finally:
        button.irq(handler=None)


def summarize(values):
    if not values:
        return 'No valid samples'
    n = len(values)
    avg = sum(values) / n
    ordered = sorted(values)
    median = (ordered[(n-1)//2] + ordered[n//2]) / 2
    sd = math.sqrt(sum((x-avg)**2 for x in values) / (n-1)) if n > 1 else 0
    return 'min={:.3f} max={:.3f} mean={:.3f} median={:.3f} SD={:.3f} ms'.format(min(values), max(values), avg, median, sd)


print('THUMBY INPUT LATENCY TEST')
print('Press UP once when prompted; hold until result appears.')
print('All timings are interrupt-to-polling estimates, not mechanical latency.')
summary = []
try:
    for fps in FPS_VALUES:
        thumby.display.setFPS(fps)
        values = []
        missed = timeout = early = 0
        print('\n--- {} FPS ---'.format(fps))
        for number in range(1, TRIALS + 1):
            status, latency = trial(fps, number)
            if status == 'ok':
                values.append(latency)
                print('Trial {:02d}: {:8.3f} ms'.format(number, latency))
                show('Detected', '{:.2f} ms'.format(latency), 'Release UP')
            else:
                missed += int(status == 'missed')
                timeout += int(status == 'timeout')
                early += int(status == 'early')
                print('Trial {:02d}: {}'.format(number, status.upper()))
                show(status.upper(), 'Release UP')
            time.sleep_ms(500)
            wait_release()
        summary.append((fps, len(values), missed, timeout, early, summarize(values)))
        print(summarize(values))
    print('\n' + '=' * 52)
    print('LATENCY TEST SUMMARY')
    print('=' * 52)
    for fps, valid, missed, timeout, early, stats in summary:
        print('{} FPS | valid={} missed={} timeout={} early={}'.format(fps, valid, missed, timeout, early))
        print(stats)
    show('TEST DONE', 'See Shell')
finally:
    button.irq(handler=None)
    thumby.display.setFPS(20)
