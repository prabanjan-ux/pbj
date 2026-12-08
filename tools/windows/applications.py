import ctypes
import os
import subprocess
from ctypes import wintypes

from pathlib import Path


def launch_application(
    app_name: str,
    allowed_applications: dict,
) -> dict:
    app_name = app_name.lower().strip()
    command = allowed_applications.get(app_name)
    if not command:
        return {
            "success": False,
            "message": f"Application '{app_name}' is not allowed."
        }

    try:
        if isinstance(command, str):
            command = [command]
        if not isinstance(command, (list, tuple)) or not command:
            return {
                "success": False,
                "message": f"Invalid launch command for '{app_name}'."
            }

        command = [
            os.path.expandvars(str(argument))
            for argument in command
        ]

        if len(command) == 1 and command[0].lower().endswith(".lnk"):
            os.startfile(command[0])
        else:
            subprocess.Popen(
                command,
                shell=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

        return {
            "success": True,
            "message": f"{app_name} launched successfully."
        }

    except FileNotFoundError:
        executable = command[0]
        return {
            "success": False,
            "message": f"Executable not found: {executable}"
        }

    except Exception as e:
        return {
            "success": False,
            "message": str(e)
        }


def close_application(
    process_name: str,
    confirm: bool = False,
    force: bool = False
) -> dict:
    """
    Close an application using its process name.

    Force termination requires confirmation.
    """

    if force and not confirm:
        return {
            "success": False,
            "message": "Confirmation required for force termination."
        }

    from .processes import find_processes

    matched_processes = find_processes(process_name, exact_match=True)

    if not matched_processes:
        return {
            "success": False,
            "message": f"{process_name} is not running."
        }

    window_handles = _request_window_close(
        {process["pid"] for process in matched_processes}
    )
    if not window_handles:
        return {
            "success": False,
            "message": (
                f"No visible windows found for {process_name}; "
                "no process was terminated."
            )
        }

    return {
        "success": True,
        "message": (
            f"Close request sent to {len(window_handles)} "
            f"window(s) for {process_name}."
        )
    }


def close_application_by_title(application_name: str) -> dict:
    target = application_name.casefold().strip()
    if not target:
        return {
            "success": False,
            "message": "Application name cannot be empty."
        }

    windows = _enumerate_visible_windows()
    exact_matches = [
        window for window in windows
        if window["title"].casefold() == target
    ]
    matches = exact_matches or [
        window for window in windows
        if target in window["title"].casefold()
    ]

    if not matches:
        return {
            "success": False,
            "message": f"No visible window matched {application_name!r}."
        }

    if len(matches) > 1:
        titles = sorted({window["title"] for window in matches})
        return {
            "success": False,
            "message": (
                "More than one window matched. Specify a more exact title: "
                + ", ".join(titles[:5])
            )
        }

    window = matches[0]
    if not _post_window_close(window["handle"]):
        return {
            "success": False,
            "message": f"Windows rejected the close request for {window['title']!r}."
        }

    return {
        "success": True,
        "message": f"Close request sent to {window['title']!r}."
    }


def _request_window_close(process_ids: set) -> list:
    return [
        window["handle"]
        for window in _enumerate_visible_windows()
        if window["process_id"] in process_ids
        and _post_window_close(window["handle"])
    ]


def _enumerate_visible_windows() -> list:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    is_window_visible = user32.IsWindowVisible
    is_window_visible.argtypes = (wintypes.HWND,)
    is_window_visible.restype = wintypes.BOOL
    callback_type = ctypes.WINFUNCTYPE(
        wintypes.BOOL,
        wintypes.HWND,
        wintypes.LPARAM,
    )

    get_window_process_id = user32.GetWindowThreadProcessId
    get_window_process_id.argtypes = (
        wintypes.HWND,
        ctypes.POINTER(wintypes.DWORD),
    )
    get_window_process_id.restype = wintypes.DWORD

    get_window_text_length = user32.GetWindowTextLengthW
    get_window_text_length.argtypes = (wintypes.HWND,)
    get_window_text_length.restype = ctypes.c_int

    get_window_text = user32.GetWindowTextW
    get_window_text.argtypes = (
        wintypes.HWND,
        wintypes.LPWSTR,
        ctypes.c_int,
    )
    get_window_text.restype = ctypes.c_int

    windows = []

    def visit_window(hwnd, _):
        if not is_window_visible(hwnd):
            return True

        process_id = wintypes.DWORD()
        get_window_process_id(hwnd, ctypes.byref(process_id))
        text_length = get_window_text_length(hwnd)
        if text_length <= 0:
            return True

        title_buffer = ctypes.create_unicode_buffer(text_length + 1)
        get_window_text(hwnd, title_buffer, len(title_buffer))
        title = title_buffer.value.strip()
        if title:
            windows.append({
                "handle": hwnd,
                "process_id": process_id.value,
                "title": title,
            })
        return True

    enum_windows = user32.EnumWindows
    enum_windows.argtypes = (callback_type, wintypes.LPARAM)
    enum_windows.restype = wintypes.BOOL
    callback = callback_type(visit_window)
    if not enum_windows(callback, 0):
        raise ctypes.WinError(ctypes.get_last_error())

    return windows


def _post_window_close(hwnd) -> bool:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    post_message = user32.PostMessageW
    post_message.argtypes = (
        wintypes.HWND,
        wintypes.UINT,
        wintypes.WPARAM,
        wintypes.LPARAM,
    )
    post_message.restype = wintypes.BOOL
    return bool(post_message(hwnd, 0x0010, 0, 0))


def is_application_running(process_name: str) -> dict:
    from .processes import find_processes

    running = bool(find_processes(process_name, exact_match=True))

    return {
        "success": True,
        "running": running,
        "message": (
            f"{process_name} is running."
            if running
            else f"{process_name} is not running."
        )
    }


def discover_applications() -> dict:
    """
    Discover application shortcuts from Windows Start Menu.
    This does not grant permission to launch discovered applications.
    """

    start_menu_paths = [
        Path(os.environ["APPDATA"]) /
        "Microsoft/Windows/Start Menu/Programs",

        Path(os.environ["PROGRAMDATA"]) /
        "Microsoft/Windows/Start Menu/Programs"
    ]

    discovered = set()

    for directory in start_menu_paths:

        if not directory.exists():
            continue

        for shortcut in directory.rglob("*.lnk"):
            discovered.add(shortcut.stem)

    return {
        "success": True,
        "applications": sorted(discovered),
        "count": len(discovered)
    }