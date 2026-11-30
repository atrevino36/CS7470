# Snake Game Testing

This project includes automated tests for the Thumby Snake game using Python's built-in `unittest` framework. The tests mock the Thumby buttons, display, and audio so they can run on a computer without a physical Thumby device.

## Prerequisites

- Python 3 installed on your computer.
- A terminal (Command Prompt, PowerShell, Git Bash, or a VS Code terminal).
- Both `snake.py` and `test_snake.py` saved in the same directory.

No additional Python packages or Thumby hardware are required.

## Project Structure

```text
snake-project/
├── snake.py       # Original Snake game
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

3. Run all tests using `unittest`:

   ```bash
   python -m unittest test_snake -v
   ```

   The `-m unittest` argument runs Python's built-in testing framework, `test_snake` specifies the test module, and `-v` enables verbose output so that each test name and result is displayed.

   If your system uses `python3` instead of `python`, run:

   ```bash
   python3 -m unittest test_snake -v
   ```

## Test Coverage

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

## Expected Output

When all tests pass, the terminal displays a summary similar to:

```text
----------------------------------------------------------------------
Ran 11 tests in 0.078s

OK
```

Execution time may vary. An `ok` beside an individual test indicates that it passed. A `FAIL` indicates an assertion failed, while an `ERROR` indicates an unexpected exception. The final `OK` indicates that all tests passed.

## Running an Individual Test

To run only the food consumption test, for example:

```bash
python -m unittest test_snake.SnakeTests.test_food_increases_score_and_length -v
```

## Troubleshooting

- **Python is not recognized:** Verify Python is installed and available on your PATH. On Windows, you can also try `py -m unittest test_snake -v`.
- **No module named test_snake:** Ensure the terminal is open in the directory containing `test_snake.py`.
- **snake.py not found:** Ensure the original game file is named `snake.py` and is in the same directory as `test_snake.py`.

## Testing Limitations

These tests execute the original game code using simulated hardware. They do not verify physical button responsiveness, actual display quality, physical audio playback, or the full-screen winning condition. Physical hardware testing must be performed separately on the Thumby device.
