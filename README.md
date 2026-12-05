# Snake Game Testing

This project includes automated tests for the Thumby Snake game using Python's built-in `unittest` framework. The tests mock the Thumby buttons, display, audio, and MicroPython timing functions so they can run on a computer without a physical Thumby device.

## Prerequisites

- Python 3.9 or newer installed on your computer.
- A terminal (Command Prompt, PowerShell, Git Bash, or a VS Code terminal).
- Both the updated `snake.py` (20 FPS, 250 ms movement interval, and `next_direction` input buffer) and `test_snake.py` saved in the same directory.

No additional Python packages or Thumby hardware are required. The custom output requires the Option 1 `CustomTestResult` and `CustomTestRunner` classes and updated `unittest.main(...)` entry point in `test_snake.py`.

## Project Structure

```text
snake-project/
├── snake.py       # Updated Snake game
├── test_snake.py  # Automated test suite
└── README.md     # Testing instructions
```

## Running the Tests

1. Open a terminal and navigate to the directory containing the game and test files. Replace the example path with your actual project path:

   ```bash
   cd path/to/snake-project
   ```

2. Verify that Python is installed:

   ```bash
   python --version
   ```

3. Run all tests with the custom unittest runner:

   ```bash
   python test_snake.py
   ```

   This runs all 21 tests with readable names, aligned PASS/FAIL/ERROR results, and a custom summary. On systems using `python3`, run `python3 test_snake.py` instead. On Windows, `py test_snake.py` is another option.

   To use the standard unittest output instead, run:

   ```bash
   python -m unittest test_snake -v
   ```

   This command bypasses the custom entry point and uses the default unittest runner.

## How the Tests Work

The suite executes `snake.py` directly in an isolated namespace with mocked Thumby hardware. It uses `unittest.mock` to simulate buttons, display updates, audio, random food placement, and the MicroPython functions `time.ticks_ms()` and `time.ticks_diff()`. The simulated clock advances by 50 ms per gameplay display update, representing 20 FPS. Real countdown delays are skipped while simulated time advances.

The snake should move only once every 250 ms, even though input is checked more frequently. The tests distinguish display polls from actual movement steps and verify the `next_direction` buffer. A custom exception stops the otherwise infinite game loop at a selected point.

## Test Coverage

### Original 11 tests

| Test | Description |
| --- | --- |
| Start screen and countdown | Verifies the start screen and countdown sequence. |
| Initial movement and length | Verifies the snake moves correctly and maintains its initial length. |
| All four directions | Verifies up, down, left, and right movement. |
| Reverse direction | Verifies that immediate direction reversal is ignored. |
| Food consumption | Verifies that eating food increases the score and snake length. |
| Initial food placement | Verifies that initial food cannot overlap the snake. |
| Replacement food placement | Verifies that new food cannot overlap the snake. |
| Wall collisions | Verifies collision detection for all four walls. |
| Tail cell exception | Verifies that the snake can enter a departing tail cell when not growing. |
| Self-collision | Verifies that hitting the snake's body ends the game. |
| Restart | Verifies that restarting resets the score and snake length. |

### 10 additional timing and input tests

| Test | Description |
| --- | --- |
| Display refresh rate | Verifies 20 FPS and a 250 ms movement interval. |
| No movement before interval | Verifies the snake stays stationary before 250 ms. |
| Movement at interval | Verifies movement at 250 ms and 500 ms. |
| Input buffering | Verifies that a valid turn is saved without moving immediately. |
| Buffered direction execution | Verifies the saved turn is applied when movement is due. |
| Buffer reset | Verifies the buffer clears after movement and accepts another turn. |
| First valid input wins | Verifies a later valid input cannot overwrite a buffered turn. |
| Invalid input | Verifies an invalid reversal does not occupy the buffer. |
| Short button press | Verifies a press detected during one poll is retained until movement. |
| Restart timing and buffer | Verifies the timer, direction, and buffer reset for the next round. |

## Expected Output

With the custom runner installed, a successful run looks similar to this:

```text
============================================================
SNAKE GAME - AUTOMATED TESTS
============================================================
All four directions                                PASS
Buffer resets after movement                       PASS
Buffered direction is applied                      PASS
Display refresh rate                               PASS
First valid input wins                             PASS
Food increases score and length                    PASS
Initial food cannot overlap snake                  PASS
Initial movement and length                        PASS
Input is buffered                                  PASS
Invalid input does not fill buffer                 PASS
Movement at interval                               PASS
No movement before interval                        PASS
Replacement food cannot overlap snake              PASS
Restart resets score and length                    PASS
Restart resets timer and buffer                    PASS
Reverse direction is ignored                       PASS
Self collision                                     PASS
Short press is retained                            PASS
Start screen and countdown                         PASS
Tail cell can be entered when not growing          PASS
Wall collisions                                    PASS

============================================================
TEST SUMMARY
============================================================
Total tests:      21
Passed:           21
Failed:           0
Errors:           0
Skipped:          0
Execution time:   0.106 seconds
============================================================
ALL TESTS PASSED
============================================================
```

PASS is displayed in green and FAIL or ERROR in red in terminals that support ANSI colors. FAIL indicates an assertion failure, while ERROR indicates an unexpected exception. Failure and error details appear after the summary. Execution time varies; this is illustrative output, not a new measured run.

## Running an Individual Test

Run a single test using the custom output:

```bash
python test_snake.py SnakeTests.test_food_increases_score_and_length
```

To run just the movement timing or short-press tests:

```bash
python test_snake.py SnakeTests.test_movement_at_interval
python test_snake.py SnakeTests.test_short_press_is_retained
```

## Troubleshooting

- **Python is not recognized:** Verify Python is installed and available on your PATH. On Windows, you can also try `py test_snake.py`.
- **Default output instead of custom output:** Use `python test_snake.py` and ensure the custom runner classes and updated main statement have been added.
- **ANSI escape codes appear instead of colors:** Use an ANSI-capable terminal such as Windows Terminal, or remove the color escape sequences from the custom runner.
- **No module named test_snake:** Ensure the terminal is open in the directory containing `test_snake.py`.
- **snake.py not found:** Ensure the original game file is named `snake.py` and is in the same directory as `test_snake.py`.

- **Tests fail after updating the test file:** Make sure `snake.py` is the updated version using `setFPS(20)`, `move_interval = 250`, `time.ticks_ms()`, `time.ticks_diff()`, and `next_direction`. The older 4 FPS version is incompatible with this suite.
- **MicroPython timing functions are unavailable on desktop Python:** The test suite mocks these functions automatically. Run `test_snake.py` through `unittest`, rather than running `snake.py` directly on your computer.

## Testing Limitations

These tests execute the original game code using simulated hardware. They do not verify physical button responsiveness, actual display quality, physical audio playback, or the full-screen winning condition. The clock is simulated and does not validate actual frame timing, timer wraparound, or physical input latency. A short press is tested only if it is detected during a simulated poll; presses occurring entirely between polls may still be missed. Physical hardware testing must be performed separately on the Thumby device.
