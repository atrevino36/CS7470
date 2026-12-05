"""Desktop tests for the timed Thumby snake.py (no hardware required)."""
import unittest
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock, patch
import sys
import random
import time

# Locate the original game relative to this test file, not the terminal directory.
SOURCE = Path(__file__).with_name('snake.py')


# The game has an infinite outer loop, so use a custom exception to stop it safely.
class StopGame(Exception):
    """Stop the otherwise infinite game after a selected display update."""


class SnakeTests(unittest.TestCase):
    def run_game(self, directions=(), food=(0, 0), frames=None, restart=False,
                 poll_directions=None, poll_frames=None, poll_ms=50):
        """Run actual game code with scripted buttons and grid-cell food positions."""
        # Create a fake Thumby module so the game can run without physical hardware.
        device = ModuleType('thumby')
        device.display = Mock()
        device.audio = Mock()
        # Store the game globals, frame snapshots, screen text, and input counters.
        state = {}
        snapshots = []
        screens = []
        frame = 0
        rounds = 0
        a_calls = 0
        clock = 0
        poll = 0
        polls = []
        previous_move = None

        # The game reads a MicroPython millisecond clock. Advance it deterministically
        # on display updates, rather than waiting for real time on the computer.
        def ticks_ms():
            return clock

        def ticks_diff(now, then):
            return now - then

        def sleep(seconds):
            nonlocal clock
            clock += round(seconds * 1000)

        # Simulate releasing and pressing A to pass the start and restart screens.
        def press_a():
            nonlocal a_calls
            a_calls += 1
            # Released, then pressed, both at startup and at restart.
            return a_calls % 2 == 0

        # Configure A and B; B stays unpressed throughout these tests.
        device.buttonA = Mock()
        device.buttonA.pressed.side_effect = press_a
        device.buttonB = Mock()
        device.buttonB.pressed.return_value = False
        # By default, script directions per movement; optionally script individual polls.
        # The lambda captures its own direction rather than the final loop value.
        for direction in 'UDLR':
            button = Mock()
            button.pressed.side_effect = lambda d=direction: (
                (poll_directions.get(poll) == d if poll_directions is not None
                 else frame < len(directions) and directions[frame] == d)
            )
            setattr(device, 'button' + direction, button)

        # Intercept display updates to observe the game after each rendered frame.
        def update():
            nonlocal frame, rounds, clock, poll, previous_move
            # Collect text drawn since the previous update, then clear the mock history.
            labels = [c.args[0] for c in device.display.drawText.call_args_list]
            device.display.drawText.reset_mock()
            screens.extend(labels)
            # Stop at game over unless testing a restart, in which case allow two rounds.
            if 'GAME OVER' in labels:
                previous_move = None
                rounds += 1
                if not restart or rounds == 2:
                    raise StopGame
                return
            # Menu and countdown updates are not gameplay frames.
            if 'Starting...' in labels or 'SNAKE GAME' in labels:
                return
            # Record every display poll, including frames where the snake does not move.
            # Copy mutable coordinates to preserve earlier observations.
            polls.append({'time': clock, 'round': rounds,
                          'head': state['snake'][0][:],
                          'length': len(state['snake']), 'score': state['score'],
                          'direction': (state['dx'], state['dy']),
                          'buffer': state['next_direction'],
                          'last_move': state['last_move']})
            # Keep the original tests focused on movement steps, not display frames.
            # The first poll of each round establishes the initial timer value.
            if previous_move is not None and state['last_move'] != previous_move:
                snapshots.append(([p[:] for p in state['snake']], state['score'], state['food'][:]))
                frame += 1
            previous_move = state['last_move']
            poll += 1
            clock += poll_ms
            if poll_frames is not None and poll >= poll_frames:
                raise StopGame
            # Stop once the requested number of gameplay frames has been captured.
            if frames is not None and frame >= frames:
                raise StopGame
            # Safety limit to catch unexpectedly long gameplay loops.
            if poll > 10000:
                raise AssertionError('Game exceeded frame limit')

        # Replace the real screen update with our frame-monitoring function.
        device.display.update.side_effect = update
        # Supply predictable random values in x/y grid-cell pairs (each cell is 4 pixels).
        food_values = iter(food)
        # Return scripted food coordinates, defaulting to zero when the sequence ends.
        def randint(low, high):
            value = next(food_values, 0)
            # Check that the scripted value is within the requested random range.
            self.assertTrue(low <= value <= high)
            return value

        # Temporarily inject fake hardware, skip real delays, and control food placement.
        # The patches are automatically undone when the game finishes.
        with patch.dict(sys.modules, {'thumby': device}), \
             patch.object(time, 'sleep', side_effect=sleep), \
             patch.object(time, 'ticks_ms', side_effect=ticks_ms, create=True), \
             patch.object(time, 'ticks_diff', side_effect=ticks_diff, create=True), \
             patch.object(random, 'randint', side_effect=randint):
            try:
                # Execute the original snake.py in a separate namespace to inspect its state.
                exec(compile(SOURCE.read_text(), str(SOURCE), 'exec'), state)
            # This exception signals intentional test completion, not a game failure.
            except StopGame:
                pass
        # Return the final state, recorded frames, screen labels, and hardware mock.
        state['_test_polls'] = polls
        return state, snapshots, screens, device

    # Test 1: Verify menu text, countdown order, frame rate, and starting sound.
    def test_start_screen_and_countdown(self):
        _, _, screens, device = self.run_game(frames=1)
        self.assertEqual(screens[:9], ['SNAKE GAME', 'Start?', 'Press A/B',
                         'Starting...', '3', 'Starting...', '2', 'Starting...', '1'])
        device.display.setFPS.assert_called_once_with(20)
        device.audio.play.assert_any_call(1200, 200)

    # Test 2: Verify the snake moves right by four pixels without growing.
    def test_initial_movement_and_length(self):
        _, frames, _, _ = self.run_game(frames=1)
        self.assertEqual(frames[0][0], [[36, 20], [32, 20], [28, 20]])
        self.assertEqual(frames[0][1], 0)

    # Test 3: Move up, left, down, and right on consecutive frames.
    def test_all_four_directions(self):
        _, frames, _, _ = self.run_game('ULDR', frames=4)
        self.assertEqual([f[0][0] for f in frames], [[32,16],[28,16],[28,20],[32,20]])

    # Test 4: Reject left while moving right, and down while moving up.
    def test_reverse_direction_is_ignored(self):
        _, frames, _, _ = self.run_game('LUD', frames=3)
        self.assertEqual([f[0][0] for f in frames], [[36,20],[36,16],[36,12]])

    # Test 5: Place food at (36, 20), directly in front of the starting head.
    def test_food_increases_score_and_length(self):
        _, frames, _, device = self.run_game(food=(9,5,0,0), frames=1)
        # Eating food should add one segment, increment the score, and play a sound.
        self.assertEqual(len(frames[0][0]), 4)
        self.assertEqual(frames[0][1], 1)
        device.audio.play.assert_any_call(1000,100)

    # Test 6: Try two occupied starting cells before supplying an empty cell (0, 0).
    def test_initial_food_cannot_overlap_snake(self):
        _, frames, _, _ = self.run_game(food=(8,5,7,5,0,0), frames=1)
        self.assertEqual(frames[0][2], [0,0])

    # Test 7: After eating, try spawning food on the new head and body before an empty cell.
    def test_replacement_food_cannot_overlap_snake(self):
        _, frames, _, _ = self.run_game(food=(9,5,9,5,8,5,0,0), frames=1)
        self.assertEqual(frames[0][2], [0,0])

    # Test 8: Check the right, top, bottom, and left screen boundaries separately.
    def test_wall_collisions(self):
        for directions, expected in [('', [72,20]), ('U',[32,-4]),
                                      ('D',[32,40]), ('UL',[ -4,16])]:
            # Subtests identify which wall failed without skipping the remaining cases.
            with self.subTest(directions=directions):
                state, _, screens, device = self.run_game(directions)
                # Verify game termination, the out-of-bounds head, screen text, and sound.
                self.assertTrue(state['game_over'])
                self.assertEqual(state['new_head'], expected)
                self.assertIn('GAME OVER', screens)
                device.audio.play.assert_any_call(300,300)

    # Test 9: Moving into the current tail cell is legal when that tail is about to move.
    def test_tail_cell_can_be_entered_when_not_growing(self):
        _, frames, _, _ = self.run_game('RULD', food=(9,5,0,0), frames=4)
        self.assertEqual(frames[-1][0][0], [32,20])
        self.assertEqual(len(frames[-1][0]), 4)

    # Test 10: Eat twice, then turn into a body segment that is not the departing tail.
    def test_self_collision(self):
        state, _, screens, _ = self.run_game('RULD', food=(9,5,9,4,0,0))
        self.assertTrue(state['game_over'])
        self.assertEqual(state['new_head'], [32,20])
        self.assertIn(state['new_head'], state['snake'][:-1])
        # The game-over screen should preserve the score earned before the collision.
        self.assertIn('Score:2', screens)

    # Test 11: Finish a round with one point, restart, and finish with zero points.
    def test_restart_resets_score_and_length(self):
        _, frames, screens, _ = self.run_game(food=(9,5,0,0,0,0), restart=True)
        # Two game-over screens confirm that the second round actually ran.
        self.assertEqual(screens.count('GAME OVER'), 2)
        self.assertIn('Score:1', screens)
        self.assertIn('Score:0', screens)
        # Confirm that the restarted snake has its original length and score.
        self.assertEqual(len(frames[-1][0]), 3)
        self.assertEqual(frames[-1][1], 0)


    # Test 12: Check the display rate separately from the movement interval.
    def test_display_refresh_rate(self):
        state, _, _, device = self.run_game(poll_frames=1)
        device.display.setFPS.assert_called_once_with(20)
        self.assertEqual(state['move_interval'], 250)

    # Test 13: At 0, 50, 100, 150 and 200 ms the snake must remain stationary.
    def test_no_movement_before_interval(self):
        state, frames, _, _ = self.run_game(poll_frames=5)
        self.assertEqual(frames, [])
        self.assertTrue(all(p['head'] == [32, 20] for p in state['_test_polls']))

    # Test 14: Move exactly at the 250 ms boundary and again at 500 ms.
    def test_movement_at_interval(self):
        state, frames, _, _ = self.run_game(poll_frames=11)
        polls = state['_test_polls']
        self.assertEqual(polls[5]['time'] - polls[0]['time'], 250)
        self.assertEqual(polls[5]['head'], [36, 20])
        self.assertEqual(polls[9]['head'], [36, 20])
        self.assertEqual(polls[10]['head'], [40, 20])
        self.assertEqual(len(frames), 2)

    # Test 15: A turn detected between movement steps is saved, not applied early.
    def test_input_is_buffered(self):
        state, _, _, _ = self.run_game(poll_directions={1: 'U'}, poll_frames=2)
        self.assertEqual(state['next_direction'], (0, -4))
        self.assertEqual((state['dx'], state['dy']), (4, 0))
        self.assertEqual(state['snake'][0], [32, 20])

    # Test 16: Apply the saved direction only when movement is due.
    def test_buffered_direction_is_applied(self):
        state, _, _, _ = self.run_game(poll_directions={1: 'U'}, poll_frames=6)
        self.assertEqual(state['snake'][0], [32, 16])
        self.assertEqual((state['dx'], state['dy']), (0, -4))

    # Test 17: Clear the buffer after movement so another turn can be accepted.
    def test_buffer_resets_after_movement(self):
        state, _, _, _ = self.run_game(poll_directions={1: 'U', 6: 'L'}, poll_frames=7)
        polls = state['_test_polls']
        self.assertIsNone(polls[5]['buffer'])
        self.assertEqual(polls[6]['buffer'], (-4, 0))

    # Test 18: A later valid button press must not overwrite the first saved turn.
    def test_first_valid_input_wins(self):
        state, _, _, _ = self.run_game(poll_directions={1: 'U', 2: 'D'}, poll_frames=6)
        self.assertEqual(state['_test_polls'][2]['buffer'], (0, -4))
        self.assertEqual(state['snake'][0], [32, 16])

    # Test 19: An invalid reversal must not occupy the buffer or block a legal turn.
    def test_invalid_input_does_not_fill_buffer(self):
        state, _, _, _ = self.run_game(poll_directions={1: 'L', 2: 'U'}, poll_frames=6)
        polls = state['_test_polls']
        self.assertIsNone(polls[1]['buffer'])
        self.assertEqual(polls[2]['buffer'], (0, -4))
        self.assertEqual(state['snake'][0], [32, 16])

    # Test 20: A press detected during just one poll survives release before movement.
    def test_short_press_is_retained(self):
        state, _, _, _ = self.run_game(poll_directions={0: 'D'}, poll_frames=6)
        polls = state['_test_polls']
        self.assertEqual(polls[4]['buffer'], (0, 4))
        self.assertEqual(polls[4]['head'], [32, 20])
        self.assertEqual(polls[5]['head'], [32, 24])

    # Test 21: A restart establishes a fresh timer, direction and empty input buffer.
    def test_restart_resets_timer_and_buffer(self):
        state, _, _, _ = self.run_game(restart=True, poll_directions={1: 'U'})
        second = [p for p in state['_test_polls'] if p['round'] == 1]
        self.assertEqual(second[0]['last_move'], second[0]['time'])
        self.assertIsNone(second[0]['buffer'])
        self.assertEqual(second[0]['direction'], (4, 0))
        self.assertEqual(second[0]['head'], [32, 20])
        self.assertEqual(second[4]['head'], [32, 20])
        self.assertEqual(second[5]['head'], [36, 20])


    # Custom test result class for cleaner terminal output
class CustomTestResult(unittest.TextTestResult):

    def getDescription(self, test):
        # Convert the method name into readable text
        name = test._testMethodName
        name = name.removeprefix("test_")
        name = name.replace("_", " ")

        return name.capitalize()

    def startTest(self, test):
        # Register the test without printing the default description
        unittest.TestResult.startTest(self, test)

    def addSuccess(self, test):
        unittest.TestResult.addSuccess(self, test)

        # Display successful tests in green
        print(f"{self.getDescription(test):<50} "
              f"\033[92mPASS\033[0m")

    def addFailure(self, test, err):
        unittest.TestResult.addFailure(self, test, err)

        # Display failed tests in red
        print(f"{self.getDescription(test):<50} "
              f"\033[91mFAIL\033[0m")

    def addError(self, test, err):
        unittest.TestResult.addError(self, test, err)

        # Display unexpected errors in red
        print(f"{self.getDescription(test):<50} "
              f"\033[91mERROR\033[0m")


# Custom test runner for displaying a summary
class CustomTestRunner(unittest.TextTestRunner):

    def run(self, test):

        print("=" * 60)
        print("SNAKE GAME - AUTOMATED TESTS")
        print("=" * 60)

        # Record the starting time
        start_time = time.perf_counter()

        # Execute all tests
        result = self._makeResult()
        result.startTestRun()

        try:
            test(result)
        finally:
            result.stopTestRun()

        # Calculate execution time and results
        elapsed = time.perf_counter() - start_time
        total = result.testsRun
        failures = len(result.failures)
        errors = len(result.errors)
        skipped = len(result.skipped)
        passed = total - failures - errors - skipped

        # Display the test summary
        print("\n" + "=" * 60)
        print("TEST SUMMARY")
        print("=" * 60)

        print(f"Total tests:      {total}")
        print(f"Passed:           {passed}")
        print(f"Failed:           {failures}")
        print(f"Errors:           {errors}")
        print(f"Skipped:          {skipped}")
        print(f"Execution time:   {elapsed:.3f} seconds")

        print("=" * 60)

        if result.wasSuccessful():
            print("\033[92mALL TESTS PASSED\033[0m")
        else:
            print("\033[91mTESTS FAILED\033[0m")

            # Display detailed failure and error information
            result.printErrors()

        print("=" * 60)

        return result

# Run all tests when this file is executed directly with Python.
if __name__ == "__main__":
    unittest.main(
        testRunner=CustomTestRunner(
            resultclass=CustomTestResult,
            verbosity=2
        )
    )