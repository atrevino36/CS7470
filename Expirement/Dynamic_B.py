# Snake memory and timing experiment for physical Thumby (MicroPython).
# Run via Fast Execute; collect CSV rows from the Shell after each game.
import thumby
import time
import random
import machine
import gc
from array import array
from machine import Pin

FPS = 20
PREALLOCATED = False  # False = original dynamic snake storage
CAPACITY = 180
MAX_FRAMES = 3000
MAX_MOVES = 1000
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


# Both modes expose the same operations to the game loop.
class SnakeStorage:
    def __init__(self, preallocated):
        self.fixed = preallocated
        self.length = 3
        if self.fixed:
            # One byte per coordinate; allocated before gameplay.
            self.x = bytearray(CAPACITY)
            self.y = bytearray(CAPACITY)
            self.start = 0
            self.x[0], self.y[0] = 32, 20
            self.x[1], self.y[1] = 28, 20
            self.x[2], self.y[2] = 24, 20
        else:
            self.cells = [[32, 20], [28, 20], [24, 20]]

    def head_x(self):
        return self.x[self.start] if self.fixed else self.cells[0][0]

    def head_y(self):
        return self.y[self.start] if self.fixed else self.cells[0][1]

    def contains(self, x, y, include_tail=True):
        # The departing tail is safe to enter when the snake is not growing.
        end = self.length if include_tail else self.length - 1
        if self.fixed:
            for i in range(end):
                j = (self.start + i) % CAPACITY
                if self.x[j] == x and self.y[j] == y:
                    return True
        else:
            for i in range(end):
                if self.cells[i][0] == x and self.cells[i][1] == y:
                    return True
        return False

    def move(self, x, y, growing):
        if self.fixed:
            # Circular buffer: reuse a slot instead of allocating a new list.
            self.start = (self.start - 1) % CAPACITY
            self.x[self.start] = x
            self.y[self.start] = y
        else:
            self.cells.insert(0, [x, y])
            if not growing:
                self.cells.pop()
        if growing:
            self.length += 1

    def draw(self):
        if self.fixed:
            for i in range(self.length):
                j = (self.start + i) % CAPACITY
                thumby.display.drawFilledRectangle(self.x[j], self.y[j], 3, 3, 1)
        else:
            for cell in self.cells:
                thumby.display.drawFilledRectangle(cell[0], cell[1], 3, 3, 1)


def spawn_food(snake):
    # Same food generation in both modes; no allocation of a food list.
    while True:
        x = random.randint(0, 17) * 4
        y = random.randint(0, 9) * 4
        if not snake.contains(x, y):
            return x, y


def timing_report(label, buffer, count, target, dropped):
    # All sorting and floating point statistics happen after gameplay.
    print('{}_samples={}, dropped={}'.format(label, count, dropped))
    if not count:
        return
    values = sorted(buffer[i] / 1000 for i in range(count))
    mean = sum(values) / count
    sd = (sum((v-mean)**2 for v in values)/(count-1))**0.5 if count > 1 else 0
    p95 = values[(95 * count + 99)//100 - 1]
    rmse = (sum((v-target)**2 for v in values)/count)**0.5
    late = sum(1 for v in values if v > target * 1.10)
    print('{}: min={:.3f} max={:.3f} mean={:.3f} SD={:.3f} p95={:.3f} RMSE={:.3f} ms'.format(
        label, values[0], values[-1], mean, sd, p95, rmse))
    print('target_ms={:.3f}, over_target_by_10_percent={}'.format(target, late))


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
    snake = SnakeStorage(PREALLOCATED)
    dx, dy = 4, 0
    food_x, food_y = spawn_food(snake)
    score = 0
    game_over = False
    next_direction = None
    pending = None
    samples = []  # identical latency logging in both modes
    unpaired = collision = overflow = 0
    # Fixed-capacity instrumentation in BOTH modes, outside timed gameplay.
    frame_times = array('I', [0] * MAX_FRAMES)
    move_times = array('I', [0] * MAX_MOVES)
    frame_count = move_count = frame_dropped = move_dropped = 0
    previous_frame = previous_move = None
    gc.collect()
    heap_start = gc.mem_free()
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
                x = snake.head_x() + dx
                y = snake.head_y() + dy
                growing = x == food_x and y == food_y
                wall = not (0 <= x < 72 and 0 <= y < 40)
                body = not wall and snake.contains(x, y, growing)
                if wall or body:
                    if turning:
                        collision += 1
                    game_over = True
                    break
                snake.move(x, y, growing)
                # Timestamp the successful head-position update, not OLED refresh.
                movement_time = time.ticks_us()
                if previous_move is not None:
                    if move_count < MAX_MOVES:
                        move_times[move_count] = time.ticks_diff(movement_time, previous_move)
                        move_count += 1
                    else:
                        move_dropped += 1
                previous_move = movement_time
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
                if growing:
                    score += 1
                    thumby.audio.play(1000, 100)
                    if snake.length == CAPACITY:
                        game_over = True
                        break
                    food_x, food_y = spawn_food(snake)


            thumby.display.fill(0)
            thumby.display.drawFilledRectangle(food_x, food_y, 3, 3, 1)
            snake.draw()
            thumby.display.update()
            frame_now = time.ticks_us()
            # Skip the first frame: no previous gameplay frame exists.
            if previous_frame is not None:
                if frame_count < MAX_FRAMES:
                    frame_times[frame_count] = time.ticks_diff(frame_now, previous_frame)
                    frame_count += 1
                else:
                    frame_dropped += 1
            previous_frame = frame_now
    finally:
        for pin in pins:
            pin.irq(handler=None)

    heap_end = gc.mem_free()
    gc.collect()
    heap_after_gc = gc.mem_free()
    thumby.audio.play(300, 300)
    thumby.display.fill(0)
    thumby.display.drawText('GAME OVER', 6, 4, 1)
    thumby.display.drawText('Score:' + str(score), 12, 17, 1)
    thumby.display.drawText('A: Restart', 3, 29, 1)
    thumby.display.update()
    print('STORAGE MODE: {}'.format('PREALLOCATED' if PREALLOCATED else 'DYNAMIC'))
    print('Score: {}'.format(score))
    print('Free heap bytes: start={}, end={}, after_gc={}'.format(heap_start, heap_end, heap_after_gc))
    report(samples, unpaired, collision, overflow)
    timing_report('Frame', frame_times, frame_count, 1000 / FPS, frame_dropped)
    timing_report('Movement', move_times, move_count, MOVE_INTERVAL, move_dropped)
    while thumby.buttonA.pressed():
        time.sleep(0.05)
    while not thumby.buttonA.pressed():
        time.sleep(0.05)
