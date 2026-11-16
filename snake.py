import thumby
import time
import random

# Initialize screen
thumby.display.setFPS(10)

# Game variables
snake = [[32, 20], [28, 20], [24, 20]]  # List of [x, y] coordinates
dx, dy = 4, 0                           # Movement direction (4px grid)
food = [random.randint(2, 66) & ~3, random.randint(2, 36) & ~3]
score = 0
game_over = False

while not game_over:
    thumby.display.fill(0)

    # Handle D-pad input
    if thumby.buttonU.pressed() and dy == 0:
        dx, dy = 0, -4
    elif thumby.buttonD.pressed() and dy == 0:
        dx, dy = 0, 4
    elif thumby.buttonL.pressed() and dx == 0:
        dx, dy = -4, 0
    elif thumby.buttonR.pressed() and dx == 0:
        dx, dy = 4, 0

    # Calculate new head position
    new_head = [snake[0][0] + dx, snake[0][1] + dy]

    # Check wall collisions (72x40 screen)
    if new_head[0] < 0 or new_head[0] >= 72 or new_head[1] < 0 or new_head[1] >= 40:
        game_over = True

    # Check self collision
    if new_head in snake:
        game_over = True

    snake.insert(0, new_head)

    # Check food collision
    if abs(new_head[0] - food[0]) < 4 and abs(new_head[1] - food[1]) < 4:
        score += 1
        # Spawn new food aligned to grid
        food = [random.randint(1, 16) * 4, random.randint(1, 9) * 4]
    else:
        snake.pop()

    # Draw food
    thumby.display.drawFilledRectangle(food[0], food[1], 3, 3, 1)

    # Draw snake
    for segment in snake:
        thumby.display.drawFilledRectangle(segment[0], segment[1], 3, 3, 1)

    # Update display
    thumby.display.update()

# Game Over Screen
thumby.display.fill(0)
thumby.display.drawText("GAME OVER", 6, 8, 1)
thumby.display.drawText("Score:" + str(score), 12, 22, 1)
thumby.display.update()
time.sleep(2)