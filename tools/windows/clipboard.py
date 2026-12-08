
import pyperclip

def copy_to_clipboard(text):
    """Copy or replace text in the clipboard."""

    if not isinstance(text, str):
        return "Invalid clipboard content."

    try:
        pyperclip.copy(text)
        return "Clipboard content updated successfully."

    except Exception as e:
        return f"Could not update clipboard: {e}"

def read_clipboard():
    """Read the current clipboard content."""

    try:
        content = pyperclip.paste()
        return content if content else "Clipboard is empty."

    except Exception as e:
        return f"Could not read clipboard: {e}"

def clear_clipboard():
    """Clear the clipboard."""

    try:
        pyperclip.copy("")
        return "Clipboard cleared successfully."

    except Exception as e:
        return f"Could not clear clipboard: {e}"