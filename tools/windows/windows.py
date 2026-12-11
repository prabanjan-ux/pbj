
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

    return {
        "success": True,
        "windows": windows,
        "count": len(windows),
    }

def get_active_window():
    """Get the currently active window."""
    window = gw.getActiveWindow()

    if window:
        return {
            "success": True,
            "title": window.title,
        }

    return {
        "success": False,
        "message": "No active window found.",
    }

def switch_window(title):
    """Switch focus to a specified window."""
    window = _find_window(title)

    if not window:
        return {
            "success": False,
            "message": f"Could not find {title}.",
        }

    try:
        if window.isMinimized:
            window.restore()

        window.activate()
        return {
            "success": True,
            "message": f"Switched to {window.title}.",
        }

    except Exception as e:
        return {
            "success": False,
            "message": f"Could not switch window: {e}",
        }

def minimize_window(title):
    """Minimize a specified window."""
    window = _find_window(title)

    if not window:
        return {
            "success": False,
            "message": f"Could not find {title}.",
        }

    try:
        window.minimize()
        return {
            "success": True,
            "message": f"Minimized {window.title}.",
        }

    except Exception as e:
        return {
            "success": False,
            "message": f"Could not minimize window: {e}",
        }

def maximize_window(title):
    """Maximize a specified window."""
    window = _find_window(title)

    if not window:
        return {
            "success": False,
            "message": f"Could not find {title}.",
        }

    try:
        window.maximize()
        return {
            "success": True,
            "message": f"Maximized {window.title}.",
        }

    except Exception as e:
        return {
            "success": False,
            "message": f"Could not maximize window: {e}",
        }

def restore_window(title):
    """Restore a minimized or maximized window."""
    window = _find_window(title)

    if not window:
        return {
            "success": False,
            "message": f"Could not find {title}.",
        }

    try:
        window.restore()
        return {
            "success": True,
            "message": f"Restored {window.title}.",
        }

    except Exception as e:
        return {
            "success": False,
            "message": f"Could not restore window: {e}",
        }

def minimize_active_window():
    """Minimize the currently active window."""
    window = gw.getActiveWindow()

    if not window:
        return {
            "success": False,
            "message": "No active window found.",
        }

    try:
        title = window.title
        window.minimize()
        return {
            "success": True,
            "message": f"Minimized {title}.",
        }

    except Exception as e:
        return {
            "success": False,
            "message": f"Could not minimize active window: {e}",
        }