
import pyautogui
import time

# Safety settings
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.1

def type_text(text):
    """Type the given text into the currently focused application."""

    if not isinstance(text, str) or not text:
        return "Invalid or empty text."

    try:
        pyautogui.write(text, interval=0.03)
        return f"Typed: {text}"

    except Exception as e:
        return f"Could not type text: {e}"

def press_key(key):
    """Press a single keyboard key."""

    if not isinstance(key, str) or not key.strip():
        return "Invalid key."

    try:
        pyautogui.press(key.lower())
        return f"Pressed {key}."

    except Exception as e:
        return f"Could not press key: {e}"

def hotkey(*keys):
    """Execute keyboard shortcuts such as Ctrl+A or Ctrl+C."""

    if not keys:
        return "No shortcut keys provided."

    try:
        normalized_keys = [key.lower() for key in keys]
        pyautogui.hotkey(*normalized_keys)

        shortcut = "+".join(keys)
        return f"Executed {shortcut}."

    except Exception as e:
        return f"Could not execute shortcut: {e}"