# Standalone Snake user study for original monochrome Thumby.
# No terminal output, IRQ timestamp tracking, or performance logging.
import thumby
import time
import random

FPS = 20
PREALLOCATED = False
CAPACITY = 180
MOVE_INTERVAL = 250  # milliseconds
thumby.display.setFPS(FPS)

buttons = (thumby.buttonU, thumby.buttonD, thumby.buttonL, thumby.buttonR)
directions = ((0, -4), (0, 4), (-4, 0), (4, 0))
pressed = [False] * 4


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
    last_move = time.ticks_ms()

    while not game_over:
        # Poll all four buttons, as in the instrumented experiment.
        # No interrupt timestamps or measurement logging are needed.
        for i in range(4):
            pressed[i] = buttons[i].pressed()

        # Buffer the first legal turn until the next movement update.
        if next_direction is None:
            for i in range(4):
                valid_axis = dy == 0 if i < 2 else dx == 0
                if pressed[i] and valid_axis:
                    next_direction = directions[i]
                    break

        # Non-blocking movement scheduling; independent of target FPS.
        now = time.ticks_ms()
        if time.ticks_diff(now, last_move) >= MOVE_INTERVAL:
            last_move = now
            if next_direction is not None:
                dx, dy = next_direction
                next_direction = None

            x = snake.head_x() + dx
            y = snake.head_y() + dy
            growing = x == food_x and y == food_y
            wall = not (0 <= x < 72 and 0 <= y < 40)
            body = not wall and snake.contains(x, y, growing)
            if wall or body:
                game_over = True
                break

            snake.move(x, y, growing)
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

    thumby.audio.play(300, 300)
    thumby.display.fill(0)
    thumby.display.drawText('GAME OVER', 6, 4, 1)
    thumby.display.drawText('Score:' + str(score), 12, 17, 1)
    thumby.display.drawText('A: Restart', 3, 29, 1)
    thumby.display.update()
    while thumby.buttonA.pressed():
        time.sleep(0.05)
    while not thumby.buttonA.pressed():
        time.sleep(0.05)
