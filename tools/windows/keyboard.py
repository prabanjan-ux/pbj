
import pyautogui

from tools.cancellation import action_cancelled

# Safety settings
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.1

def type_text(text):
    """Type the given text into the currently focused application."""

    if not isinstance(text, str) or not text:
        return {
            "success": False,
            "message": "Invalid or empty text.",
        }

    try:
        for offset in range(0, len(text), 8):
            if action_cancelled():
                return {
                    "success": False,
                    "message": "Action stopped by user.",
                }
            pyautogui.write(text[offset:offset + 8], interval=0.03)
        if action_cancelled():
            return {"success": False, "message": "Action stopped by user."}
        return {
            "success": True,
            "message": "Text typed successfully.",
        }


    except Exception as e:
        return {
            "success": False,
            "message": f"Could not type text: {e}",
        }

def press_key(key):
    """Press a single keyboard key."""

    if not isinstance(key, str) or not key.strip():
        return {
            "success": False,
            "message": "Invalid key.",
        }

    try:
        if action_cancelled():
            return {"success": False, "message": "Action stopped by user."}
        pyautogui.press(key.lower())
        return {
            "success": True,
            "message": f"Pressed {key}.",
        }

    except Exception as e:
        return {
            "success": False,
            "message": f"Could not press key: {e}",
        }

def hotkey(*keys):
    """Execute keyboard shortcuts such as Ctrl+A or Ctrl+C."""

    if not keys:
        return {
            "success": False,
            "message": "No shortcut keys provided.",
        }

    try:
        if action_cancelled():
            return {"success": False, "message": "Action stopped by user."}
        normalized_keys = [key.lower() for key in keys]
        pyautogui.hotkey(*normalized_keys)

        shortcut = "+".join(keys)
        return {
            "success": True,
            "message": f"Executed {shortcut}.",
        }

    except Exception as e:
        return {
            "success": False,
            "message": f"Could not execute shortcut: {e}",
        }