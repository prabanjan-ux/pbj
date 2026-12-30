import math
import pyautogui

from tools.cancellation import action_cancelled, wait_or_cancel

# Safety settings
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.1


def _move_to(x, y, duration):
    if action_cancelled():
        return False
    if duration == 0:
        pyautogui.moveTo(x, y)
        return not action_cancelled()

    start_x, start_y = pyautogui.position()
    steps = max(1, math.ceil(duration / 0.05))
    original_pause = pyautogui.PAUSE
    pyautogui.PAUSE = 0
    try:
        for step in range(1, steps + 1):
            if action_cancelled():
                return False
            fraction = step / steps
            pyautogui.moveTo(
                round(start_x + (x - start_x) * fraction),
                round(start_y + (y - start_y) * fraction),
            )
            if wait_or_cancel(duration / steps):
                return False
    finally:
        pyautogui.PAUSE = original_pause
    return True


def _cancelled_result():
    return {"success": False, "message": "Action stopped by user."}


def move_mouse(x, y, duration=0.3):
    """Move mouse to specified screen coordinates."""

    try:
        if not isinstance(x, int) or not isinstance(y, int):
            return {"success": False, "message": "Coordinates must be integers."}

        if not math.isfinite(duration) or duration < 0:
            return {"success": False, "message": "Duration must be a finite non-negative number."}

        if not _move_to(x, y, duration):
            return _cancelled_result()

        return {
            "success": True,
            "message": f"Mouse moved to ({x}, {y})."
        }

    except Exception as e:
        return {"success": False, "message": f"Could not move mouse: {e}"}


def click_mouse(x=None, y=None, clicks=1, button="left"):
    """Click at specified coordinates or current position."""

    try:
        if action_cancelled():
            return _cancelled_result()
        if button not in ("left", "right", "middle"):
            return {"success": False, "message": "Invalid mouse button."}

        if not isinstance(clicks, int) or clicks < 1:
            return {"success": False, "message": "Invalid click count."}

        if (x is None) != (y is None):
            return {
                "success": False,
                "message": "Both x and y coordinates are required."
            }

        if x is not None:
            if not isinstance(x, int) or not isinstance(y, int):
                return {"success": False, "message": "Coordinates must be integers."}

        pyautogui.click(x=x, y=y, clicks=clicks, button=button)

        return {
            "success": True,
            "message": f"{button.capitalize()} click completed."
        }

    except Exception as e:
        return {"success": False, "message": f"Could not click: {e}"}


def double_click(x=None, y=None):
    """Perform a double-click."""
    return click_mouse(x, y, clicks=2, button="left")


def right_click(x=None, y=None):
    """Perform a right-click."""
    return click_mouse(x, y, button="right")


def scroll_mouse(direction, amount=3):
    """Scroll the mouse up or down."""

    try:
        if action_cancelled():
            return _cancelled_result()
        if direction not in ("up", "down"):
            return {"success": False, "message": "Direction must be up or down."}

        if not isinstance(amount, int) or amount < 1:
            return {"success": False, "message": "Scroll amount must be positive."}

        distance = amount if direction == "up" else -amount
        pyautogui.scroll(distance)

        return {
            "success": True,
            "message": f"Scrolled {direction} by {amount} units."
        }

    except Exception as e:
        return {"success": False, "message": f"Could not scroll: {e}"}


def drag_mouse(start_x, start_y, end_x, end_y, duration=0.5):
    """Drag the mouse from one position to another."""

    try:
        coordinates = (start_x, start_y, end_x, end_y)

        if not all(isinstance(value, int) for value in coordinates):
            return {"success": False, "message": "Coordinates must be integers."}

        if not math.isfinite(duration) or duration < 0:
            return {"success": False, "message": "Duration must be a finite non-negative number."}
        if action_cancelled():
            return _cancelled_result()

        pyautogui.moveTo(start_x, start_y)
        original_pause = pyautogui.PAUSE
        pyautogui.PAUSE = 0
        pressed = False
        try:
            pyautogui.mouseDown(button="left")
            pressed = True
            steps = max(1, math.ceil(duration / 0.05))
            for step in range(1, steps + 1):
                if action_cancelled():
                    return _cancelled_result()
                fraction = step / steps
                pyautogui.moveTo(
                    round(start_x + (end_x - start_x) * fraction),
                    round(start_y + (end_y - start_y) * fraction),
                )
                if duration and wait_or_cancel(duration / steps):
                    return _cancelled_result()
            if action_cancelled():
                return _cancelled_result()
        finally:
            try:
                if pressed:
                    pyautogui.mouseUp(button="left")
            finally:
                pyautogui.PAUSE = original_pause

        return {
            "success": True,
            "message": f"Dragged from ({start_x}, {start_y}) to ({end_x}, {end_y})."
        }

    except Exception as e:
        return {"success": False, "message": f"Could not drag mouse: {e}"}


def get_mouse_position():
    """Get the current mouse coordinates."""

    try:
        x, y = pyautogui.position()

        return {
            "success": True,
            "x": x,
            "y": y,
            "message": f"Mouse is currently at ({x}, {y})."
        }

    except Exception as e:
        return {"success": False, "message": f"Could not get mouse position: {e}"}