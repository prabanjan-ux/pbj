
import pyautogui

# Safety settings
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.1

def move_mouse(x, y, duration=0.3):
    """Move mouse to specified screen coordinates."""

    try:
        pyautogui.moveTo(x, y, duration=duration)

        return {
            "success": True,
            "message": f"Mouse moved to ({x}, {y})."
        }

    except Exception as e:
        return {
            "success": False,
            "message": f"Could not move mouse: {e}"
        }

def click_mouse(x=None, y=None, clicks=1, button="left"):
    """Click at specified coordinates or current position."""

    try:
        if button not in ("left", "right", "middle"):
            return {"success": False, "message": "Invalid mouse button."}

        if clicks < 1:
            return {"success": False, "message": "Invalid click count."}

        if x is not None and y is not None:
            pyautogui.click(x=x, y=y, clicks=clicks, button=button)
        elif x is None and y is None:
            pyautogui.click(clicks=clicks, button=button)
        else:
            return {
                "success": False,
                "message": "Both x and y coordinates are required."
            }

        return {
            "success": True,
            "message": f"{button.capitalize()} click completed."
        }

    except Exception as e:
        return {
            "success": False,
            "message": f"Could not click: {e}"
        }

def double_click(x=None, y=None):
    """Perform a double-click."""

    return click_mouse(x, y, clicks=2, button="left")

def right_click(x=None, y=None):
    """Perform a right-click."""

    return click_mouse(x, y, button="right")

def scroll_mouse(direction, amount=3):
    """Scroll the mouse up or down."""

    try:
        if direction not in ("up", "down"):
            return {
                "success": False,
                "message": "Direction must be up or down."
            }

        if not isinstance(amount, int) or amount < 1:
            return {
                "success": False,
                "message": "Scroll amount must be a positive integer."
            }

        distance = amount if direction == "up" else -amount

        pyautogui.scroll(distance)

        return {
            "success": True,
            "message": f"Scrolled {direction} by {amount} units."
        }

    except Exception as e:
        return {
            "success": False,
            "message": f"Could not scroll: {e}"
        }

def drag_mouse(start_x, start_y, end_x, end_y, duration=0.5):
    """Drag the mouse from one position to another."""

    try:
        pyautogui.moveTo(start_x, start_y)
        pyautogui.dragTo(
            end_x,
            end_y,
            duration=duration,
            button="left"
        )

        return {
            "success": True,
            "message": (
                f"Dragged from ({start_x}, {start_y}) "
                f"to ({end_x}, {end_y})."
            )
        }

    except Exception as e:
        return {
            "success": False,
            "message": f"Could not drag mouse: {e}"
        }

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
        return {
            "success": False,
            "message": f"Could not get mouse position: {e}"
        }