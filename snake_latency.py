# Instrumented Snake for physical Thumby (MicroPython).
# Run via Fast Execute; collect CSV rows from the Shell after each game.
import thumby
import time
import random
import machine
from machine import Pin

FPS = 20
MOVE_INTERVAL = 250  # milliseconds; keep fixed across experiments
MAX_SAMPLES = 200    # limit memory use per game
thumby.display.setFPS(FPS)

# Original monochrome Thumby D-pad, in the game's priority order.
buttons = (thumby.buttonU, thumby.buttonD, thumby.buttonL, thumby.buttonR)
names = ('UP', 'DOWN', 'LEFT', 'RIGHT')
directions = ((0, -4), (0, 4), (-4, 0), (4, 0))
pins = tuple(Pin(n, Pin.IN, Pin.PULL_UP) for n in (4, 6, 3, 5))
edges = [-1, -1, -1, -1]

# Each handler stores the latest falling edge in a preallocated list.
# No printing, floating-point arithmetic or container allocation in IRQs.
def irq_up(pin):
    edges[0] = time.ticks_us()

def irq_down(pin):
    edges[1] = time.ticks_us()

def irq_left(pin):
    edges[2] = time.ticks_us()

def irq_right(pin):
    edges[3] = time.ticks_us()

handlers = (irq_up, irq_down, irq_left, irq_right)


def poll_buttons():
    # Snapshot states and edge times together. Consume edges each poll so
    # an ignored or released button cannot contribute an old timestamp.
    # Preallocated buffers are used while interrupts are disabled.
    state = machine.disable_irq()
    try:
        for i in range(4):
            pressed[i] = buttons[i].pressed()
            detected[i] = time.ticks_us()
            captured[i] = edges[i]
            edges[i] = -1
    finally:
        machine.enable_irq(state)


pressed = [False] * 4
detected = [0] * 4
captured = [-1] * 4


def spawn_food(snake):
    food = [random.randint(0, 17) * 4, random.randint(0, 9) * 4]
    while food in snake:
        food = [random.randint(0, 17) * 4, random.randint(0, 9) * 4]
    return food


def report(samples, unpaired, collision, overflow):
    # Print only after gameplay so USB serial output does not stall polling.
    print('\nSNAKE INPUT-TO-MOVEMENT LATENCY')
    print('FPS={}, move_interval_ms={}'.format(FPS, MOVE_INTERVAL))
    print('trial,direction,detection_ms,processing_ms,total_ms')
    for i, (name, detection, processing, total) in enumerate(samples):
        print('{},{},{:.3f},{:.3f},{:.3f}'.format(
            i + 1, name, detection / 1000, processing / 1000, total / 1000))
    print('Valid samples: {}'.format(len(samples)))
    print('Accepted turns without fresh edge: {}'.format(unpaired))
    print('Accepted turns ending in collision: {}'.format(collision))
    print('Valid samples beyond storage limit: {}'.format(overflow))
    if samples:
        for column, label in ((1, 'Detection'), (2, 'Processing'), (3, 'Total')):
            values = sorted(row[column] / 1000 for row in samples)
            n = len(values)
            mean = sum(values) / n
            median = (values[(n-1)//2] + values[n//2]) / 2
            sd = (sum((v-mean)**2 for v in values)/(n-1))**0.5 if n > 1 else 0
            print('{}: min={:.3f} max={:.3f} mean={:.3f} median={:.3f} SD={:.3f} ms'.format(
                label, values[0], values[-1], mean, median, sd))


thumby.display.fill(0)
thumby.display.drawText('SNAKE GAME', 3, 2, 1)
thumby.display.drawText('Start?', 18, 16, 1)
thumby.display.drawText('Press A/B', 6, 29, 1)
thumby.display.update()
while thumby.buttonA.pressed() or thumby.buttonB.pressed():
    time.sleep(0.05)
while not (thumby.buttonA.pressed() or thumby.buttonB.pressed()):
    time.sleep(0.05)

while True:
    for count in (3, 2, 1):
        thumby.display.fill(0)
        thumby.display.drawText('Starting...', 0, 5, 1)
        thumby.display.drawText(str(count), 33, 20, 1)
        thumby.display.update()
        thumby.audio.play(700, 100)
        time.sleep(1)
    thumby.audio.play(1200, 200)
    snake = [[32, 20], [28, 20], [24, 20]]
    dx, dy = 4, 0
    food = spawn_food(snake)
    score = 0
    game_over = False
    next_direction = None
    pending = None
    samples = []
    unpaired = collision = overflow = 0
    last_move = time.ticks_ms()

    try:
        # Enable interrupts only during gameplay.
        for i in range(4):
            edges[i] = -1
            pins[i].irq(trigger=Pin.IRQ_FALLING, handler=handlers[i], hard=True)
        while not game_over:
            poll_buttons()
            # Preserve original direction priority and one-turn buffer.
            if next_direction is None:
                for i in range(4):
                    valid_axis = dy == 0 if i < 2 else dx == 0
                    if pressed[i] and valid_axis:
                        next_direction = directions[i]
                        press_time = captured[i]
                        detected_time = detected[i]
                        # Held inputs can still turn the snake, but only
                        # inputs with a fresh falling edge are timed.
                        if press_time != -1 and time.ticks_diff(detected_time, press_time) >= 0:
                            pending = (names[i], press_time, detected_time)
                        else:
                            pending = None
                            unpaired += 1
                        break

            now = time.ticks_ms()
            if time.ticks_diff(now, last_move) >= MOVE_INTERVAL:
                last_move = now
                turning = next_direction is not None
                if turning:
                    dx, dy = next_direction
                    next_direction = None
                new_head = [snake[0][0] + dx, snake[0][1] + dy]
                wall = not (0 <= new_head[0] < 72 and 0 <= new_head[1] < 40)
                body = new_head in (snake if new_head == food else snake[:-1])
                if wall or body:
                    if turning:
                        collision += 1
                    game_over = True
                    break
                snake.insert(0, new_head)
                # Timestamp the successful head-position update, not OLED refresh.
                movement_time = time.ticks_us()
                if pending is not None:
                    name, press_time, detected_time = pending
                    detection_latency = time.ticks_diff(detected_time, press_time)
                    processing_latency = time.ticks_diff(movement_time, detected_time)
                    total_latency = time.ticks_diff(movement_time, press_time)
                    if len(samples) < MAX_SAMPLES:
                        samples.append((name, detection_latency, processing_latency, total_latency))
                    else:
                        overflow += 1
                pending = None
                if abs(new_head[0] - food[0]) < 4 and abs(new_head[1] - food[1]) < 4:
                    score += 1
                    thumby.audio.play(1000, 100)
                    if len(snake) == 180:
                        game_over = True
                        break
                    food = spawn_food(snake)
                else:
                    snake.pop()

            thumby.display.fill(0)
            thumby.display.drawFilledRectangle(food[0], food[1], 3, 3, 1)
            for segment in snake:
                thumby.display.drawFilledRectangle(segment[0], segment[1], 3, 3, 1)
            thumby.display.update()
    finally:
        for pin in pins:
            pin.irq(handler=None)

    thumby.audio.play(300, 300)
    thumby.display.fill(0)
    thumby.display.drawText('GAME OVER', 6, 4, 1)
    thumby.display.drawText('Score:' + str(score), 12, 17, 1)
    thumby.display.drawText('A: Restart', 3, 29, 1)
    thumby.display.update()
    report(samples, unpaired, collision, overflow)
    while thumby.buttonA.pressed():
        time.sleep(0.05)
    while not thumby.buttonA.pressed():
        time.sleep(0.05)
