"""Run this file in VS Code. Click Home, choose your settings, then Start sequence."""
from slider_controls import launch  # Handles the window, USB connection and timing log.

# Each row sets a starting value in the window. You can change it before every run.
# The three columns are the label, filter number (1–4), and wait in seconds.
ROWS = [
    ("First filter",  2, 5),     # Go to filter 2 and hold for 5 seconds.
    ("Second filter", 3, 10),    # Go to filter 3 and hold for 10 seconds.
    ("Return to",     2, None),  # Finish at filter 2. None means no timed wait.
]


def sequence(slider, link, first, wait1, second, wait2, final):
    """Run once using the values selected in the window. False means stopped."""
    # Pair each filter with its own wait and visit them in order.
    for hole, seconds in [(first, wait1), (second, wait2)]:
        # Move over USB. The helper checks the position and logs the travel time.
        if slider.stop.is_set() or not slider.move(link, hole):
            return False  # Stop cancels all remaining steps.

        # Start timing after arrival. Cooling may extend a short wait.
        if not slider.wait(seconds, f"Filter {hole} hold"):
            return False  # Stop was pressed during the countdown.

    # Go to the selected return filter and stay there until another command.
    return not slider.stop.is_set() and slider.move(link, final)


# Opening the window does not move the slider. Home starts the first motion.
if __name__ == "__main__":
    launch(ROWS, sequence)
