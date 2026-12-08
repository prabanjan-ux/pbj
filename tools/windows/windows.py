
import pygetwindow as gw

def _find_window(title):
    """Find a window using a case-insensitive title match."""
    title = title.lower()

    for window in gw.getAllWindows():
        if title in window.title.lower():
            return window

    return None

def get_all_windows():
    """Get all currently open windows."""
    windows = []

    for window in gw.getAllWindows():
        if window.title.strip():
            windows.append({
                "title": window.title,
                "hwnd": window._hWnd
            })

    return windows

def get_active_window():
    """Get the currently active window."""
    window = gw.getActiveWindow()

    if window:
        return window.title

    return "No active window found."

def switch_window(title):
    """Switch focus to a specified window."""
    window = _find_window(title)

    if not window:
        return f"Could not find {title}."

    try:
        if window.isMinimized:
            window.restore()

        window.activate()
        return f"Switched to {window.title}."

    except Exception as e:
        return f"Could not switch window: {e}"

def minimize_window(title):
    """Minimize a specified window."""
    window = _find_window(title)

    if not window:
        return f"Could not find {title}."

    try:
        window.minimize()
        return f"Minimized {window.title}."

    except Exception as e:
        return f"Could not minimize window: {e}"

def maximize_window(title):
    """Maximize a specified window."""
    window = _find_window(title)

    if not window:
        return f"Could not find {title}."

    try:
        window.maximize()
        return f"Maximized {window.title}."

    except Exception as e:
        return f"Could not maximize window: {e}"

def restore_window(title):
    """Restore a minimized or maximized window."""
    window = _find_window(title)

    if not window:
        return f"Could not find {title}."

    try:
        window.restore()
        return f"Restored {window.title}."

    except Exception as e:
        return f"Could not restore window: {e}"

def minimize_active_window():
    """Minimize the currently active window."""
    window = gw.getActiveWindow()

    if not window:
        return "No active window found."

    try:
        title = window.title
        window.minimize()
        return f"Minimized {title}."

    except Exception as e:
        return f"Could not minimize active window: {e}"