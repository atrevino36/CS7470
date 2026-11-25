"""Desktop tests for the original Thumby snake.py (no hardware required)."""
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
    def run_game(self, directions=(), food=(0, 0), frames=None, restart=False):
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
        # Configure each D-pad button to respond to the scripted direction for this frame.
        # The lambda captures its own direction rather than the final loop value.
        for direction in 'UDLR':
            button = Mock()
            button.pressed.side_effect = lambda d=direction: (
                frame < len(directions) and directions[frame] == d
            )
            setattr(device, 'button' + direction, button)

        # Intercept display updates to observe the game after each rendered frame.
        def update():
            nonlocal frame, rounds
            # Collect text drawn since the previous update, then clear the mock history.
            labels = [c.args[0] for c in device.display.drawText.call_args_list]
            device.display.drawText.reset_mock()
            screens.extend(labels)
            # Stop at game over unless testing a restart, in which case allow two rounds.
            if 'GAME OVER' in labels:
                rounds += 1
                if not restart or rounds == 2:
                    raise StopGame
                return
            # Menu and countdown updates are not gameplay frames.
            if 'Starting...' in labels or 'SNAKE GAME' in labels:
                return
            # Copy the snake and food coordinates so later movement cannot alter old frames.
            # Each snapshot contains (snake segments, score, food position).
            snapshots.append(([p[:] for p in state['snake']], state['score'], state['food'][:]))
            frame += 1
            # Stop once the requested number of gameplay frames has been captured.
            if frames is not None and frame >= frames:
                raise StopGame
            # Safety limit to catch unexpectedly long gameplay loops.
            if frame > 2000:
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
             patch.object(time, 'sleep'), patch.object(random, 'randint', side_effect=randint):
            try:
                # Execute the original snake.py in a separate namespace to inspect its state.
                exec(compile(SOURCE.read_text(), str(SOURCE), 'exec'), state)
            # This exception signals intentional test completion, not a game failure.
            except StopGame:
                pass
        # Return the final state, recorded frames, screen labels, and hardware mock.
        return state, snapshots, screens, device

    # Test 1: Verify menu text, countdown order, frame rate, and starting sound.
    def test_start_screen_and_countdown(self):
        _, _, screens, device = self.run_game(frames=1)
        self.assertEqual(screens[:9], ['SNAKE GAME', 'Start?', 'Press A/B',
                         'Starting...', '3', 'Starting...', '2', 'Starting...', '1'])
        device.display.setFPS.assert_called_once_with(4)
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


# Run all tests when this file is executed directly with Python.
if __name__ == '__main__':
    unittest.main()
