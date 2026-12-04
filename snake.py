
import thumby
import time
import random

# Initialize screen
thumby.display.setFPS(20)

# Start Screen
thumby.display.fill(0)
thumby.display.drawText("SNAKE GAME", 3, 2, 1)
thumby.display.drawText("Start?", 18, 16, 1)
thumby.display.drawText("Press A/B", 6, 29, 1)
thumby.display.update()

# Wait for A or B to be released
while thumby.buttonA.pressed() or thumby.buttonB.pressed():
    time.sleep(0.05)

# Wait for A or B to start
while not (thumby.buttonA.pressed() or thumby.buttonB.pressed()):
    time.sleep(0.05)

while True:

    # Countdown before starting the game
    for count in [3, 2, 1]:
        thumby.display.fill(0)
        thumby.display.drawText("Starting...", 0, 5, 1)
        thumby.display.drawText(str(count), 33, 20, 1)
        thumby.display.update()
        thumby.audio.play(700, 100)
        time.sleep(1)

    #Game starts
    thumby.audio.play(1200, 200)

    # Game variables
    snake = [[32, 20], [28, 20], [24, 20]]  # List of [x, y] coordinates
    dx, dy = 4, 0                           # Movement direction (4px grid)

    #Generate initial food
    food = [random.randint(0, 17) * 4, random.randint(0, 9) * 4]

    #Making sure food doesnt appear on the snake
    while food in snake:
        food = [random.randint(0,17) * 4, random.randint(0,9) *4]

    score = 0
    game_over = False

    move_interval = 250
    last_move = time.ticks_ms()
    next_direction = None

    while not game_over:

        # Handle D-pad input
        if next_direction is None:
            if thumby.buttonU.pressed() and dy == 0:
                next_direction = (0, -4)
            elif thumby.buttonD.pressed() and dy == 0:
                next_direction = (0, 4)
            elif thumby.buttonL.pressed() and dx == 0:
                next_direction = (-4, 0)
            elif thumby.buttonR.pressed() and dx == 0:
                next_direction = (4, 0)

        now = time.ticks_ms()

        if time.ticks_diff(now, last_move) >= move_interval:
            last_move = now

            if next_direction is not None:
                dx, dy = next_direction
                next_direction = None

            # Calculate new head position
            new_head = [snake[0][0] + dx, snake[0][1] + dy]

            # Check wall collisions (72x40 screen)
            if new_head[0] < 0 or new_head[0] >= 72 or new_head[1] < 0 or new_head[1] >= 40:
                game_over = True
                break

            # Check self collision
            if new_head == food:
                if new_head in snake:
                    game_over = True
                    break
            else:
                if new_head in snake[:-1]:
                    game_over = True
                    break

            snake.insert(0, new_head)

            # Check food collision
            if abs(new_head[0] - food[0]) < 4 and abs(new_head[1] - food[1]) < 4:
                score += 1
                thumby.audio.play(1000, 100)

                #Check if snake fills the entire screen
                if len(snake) == 180:
                    game_over = True
                    break

                # Spawn new food aligned to grid
                food = [random.randint(0, 17) * 4, random.randint(0, 9) * 4]

                #Making sure food doesnt appear on the snake
                while food in snake:
                    food = [random.randint(0, 17) * 4, random.randint(0, 9) * 4]

            else:
                snake.pop()

        thumby.display.fill(0)

        # Draw food
        thumby.display.drawFilledRectangle(food[0], food[1], 3, 3, 1)

        # Draw snake
        for segment in snake:
            thumby.display.drawFilledRectangle(segment[0], segment[1], 3, 3, 1)

        # Update display
        thumby.display.update()

    # Game Over Screen
    thumby.audio.play(300, 300)
    thumby.display.fill(0)
    thumby.display.drawText("GAME OVER", 6, 4, 1)
    thumby.display.drawText("Score:" + str(score), 12, 17, 1)
    thumby.display.drawText("A: Restart", 3, 29, 1)
    thumby.display.update()

    # Wait for A to be released
    while thumby.buttonA.pressed():
        time.sleep(0.05)

    # Wait for A to restart
    while not thumby.buttonA.pressed():
        time.sleep(0.05)
