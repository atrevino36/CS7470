#include <Thumby.h>

Thumby thumby = Thumby();

// Grid settings: 2x2 pixel blocks fit cleanly inside the 72x40 display
const int BLOCK_SIZE = 2;
const int GRID_W = THUMBY_SCREEN_WIDTH / BLOCK_SIZE;   // 36 columns
const int GRID_H = THUMBY_SCREEN_HEIGHT / BLOCK_SIZE;  // 20 rows
const int MAX_SNAKE_LEN = 120;

struct Point {
  int x;
  int y;
};

Point snake[MAX_SNAKE_LEN];
int snakeLength = 3;
int dirX = 1;
int dirY = 0;

Point food;
int score = 0;
bool gameOver = false;

unsigned long lastMoveTime = 0;
int moveInterval = 130; // Speed in milliseconds (lower is faster)

void spawnFood() {
  bool onSnake = true;
  while (onSnake) {
    onSnake = false;
    food.x = random(0, GRID_W);
    food.y = random(0, GRID_H);
    for (int i = 0; i < snakeLength; i++) {
      if (snake[i].x == food.x && snake[i].y == food.y) {
        onSnake = true;
        break;
      }
    }
  }
}

void resetGame() {
  snakeLength = 3;
  int startX = GRID_W / 2;
  int startY = GRID_H / 2;

  for (int i = 0; i < snakeLength; i++) {
    snake[i].x = startX - i;
    snake[i].y = startY;
  }

  dirX = 1;
  dirY = 0;
  score = 0;
  moveInterval = 130;
  gameOver = false;
  spawnFood();
}

void setup() {
  thumby.begin();
  randomSeed(analogRead(26)); // Seed random generator from floating RP2040 pin
  resetGame();
}

void handleInput() {
  if (thumby.isPressed(BUTTON_U) && dirY == 0) {
    dirX = 0;
    dirY = -1;
  } else if (thumby.isPressed(BUTTON_D) && dirY == 0) {
    dirX = 0;
    dirY = 1;
  } else if (thumby.isPressed(BUTTON_L) && dirX == 0) {
    dirX = -1;
    dirY = 0;
  } else if (thumby.isPressed(BUTTON_R) && dirX == 0) {
    dirX = 1;
    dirY = 0;
  }
}

void updateGame() {
  Point nextHead = { snake[0].x + dirX, snake[0].y + dirY };

  // Check wall collisions
  if (nextHead.x < 0 || nextHead.x >= GRID_W || nextHead.y < 0 || nextHead.y >= GRID_H) {
    gameOver = true;
    thumby.play(220, 200); // Low game-over tone
    return;
  }

  // Check self collisions
  for (int i = 0; i < snakeLength; i++) {
    if (snake[i].x == nextHead.x && snake[i].y == nextHead.y) {
      gameOver = true;
      thumby.play(220, 200);
      return;
    }
  }

  // Shift body segments
  for (int i = snakeLength; i > 0; i--) {
    snake[i] = snake[i - 1];
  }
  snake[0] = nextHead;

  // Check if food was eaten
  if (nextHead.x == food.x && nextHead.y == food.y) {
    if (snakeLength < MAX_SNAKE_LEN - 1) {
      snakeLength++;
    }
    score++;
    if (moveInterval > 55) {
      moveInterval -= 3; // Slightly increase speed
    }
    thumby.play(880, 50); // High eat-food beep
    spawnFood();
  }
}

void drawBlock(int gx, int gy) {
  int px = gx * BLOCK_SIZE;
  int py = gy * BLOCK_SIZE;
  thumby.drawPixel(px, py, 1);
  thumby.drawPixel(px + 1, py, 1);
  thumby.drawPixel(px, py + 1, 1);
  thumby.drawPixel(px + 1, py + 1, 1);
}

void drawGame() {
  thumby.clear();

  if (gameOver) {
    thumby.setCursor(10, 8);
    thumby.print("GAME OVER");
    thumby.setCursor(14, 18);
    thumby.print("Score: ");
    thumby.print(score);
    thumby.setCursor(6, 29);
    thumby.print("Press A/B");
  } else {
    // Draw food
    drawBlock(food.x, food.y);

    // Draw snake
    for (int i = 0; i < snakeLength; i++) {
      drawBlock(snake[i].x, snake[i].y);
    }
  }

  thumby.update();
}

void loop() {
  if (gameOver) {
    drawGame();
    if (thumby.isPressed(BUTTON_A) || thumby.isPressed(BUTTON_B)) {
      delay(200);
      resetGame();
    }
    return;
  }

  handleInput();

  if (millis() - lastMoveTime >= moveInterval) {
    lastMoveTime = millis();
    updateGame();
    drawGame();
  }
}