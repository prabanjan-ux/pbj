
import pyperclip

def copy_to_clipboard(text):
    """Copy or replace text in the clipboard."""

    if not isinstance(text, str):
        return {
            "success": False,
            "message": "Invalid clipboard content.",
        }

    try:
        pyperclip.copy(text)
        return {
            "success": True,
            "message": "Clipboard content updated successfully.",
        }

    except Exception as e:
        return {
            "success": False,
            "message": f"Could not update clipboard: {e}",
        }

def read_clipboard():
    """Read the current clipboard content."""

    try:
        content = pyperclip.paste()
        return {
            "success": True,
            "content": content,
            "message": "Clipboard is empty." if not content else "",
        }

    except Exception as e:
        return {
            "success": False,
            "message": f"Could not read clipboard: {e}",
        }

def clear_clipboard():
    """Clear the clipboard."""

    try:
        pyperclip.copy("")
        return {
            "success": True,
            "message": "Clipboard cleared successfully.",
        }

    except Exception as e:
        return {
            "success": False,
            "message": f"Could not clear clipboard: {e}",
        }