import ctypes
import os
import subprocess

from ctypes import wintypes
from pathlib import Path

from . import processes as process_manager


# ==========================================================
# 1. APPLICATION CONFIGURATION
# ==========================================================

APPLICATION_ALLOWLIST = {

    "chrome": [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    ],

    "edge": [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    ],

    "vscode": [
        r"C:\Users\praba\AppData\Local\Programs\Microsoft VS Code\Code.exe"
    ],

    "pycharm": ["pycharm64.exe"],

    "chatgpt": [
        "explorer.exe",
        r"shell:AppsFolder\OpenAI.ChatGPT-Desktop_2p2nqsd0c76g0!ChatGPT"
    ],

    "notepad": ["notepad.exe"],

    "calculator": ["calc.exe"],

    "explorer": ["explorer.exe"],

    "task manager": ["taskmgr.exe"],

    "cmd": ["cmd.exe"],

    "powershell": ["powershell.exe"],

    "word": [
        r"C:\Program Files\Microsoft Office\root\Office16\WINWORD.EXE"
    ],

    "excel": [
        r"C:\Program Files\Microsoft Office\root\Office16\EXCEL.EXE"
    ],

    "powerpoint": [
        r"C:\Program Files\Microsoft Office\root\Office16\POWERPNT.EXE"
    ],

    "telegram": [
        "explorer.exe",
        r"shell:AppsFolder\TelegramMessengerLLP.TelegramDesktop_t4vj0pshhgkwm!Telegram.TelegramDesktop.Store"
    ]
}


APPLICATION_ALIASES = {

    "google chrome": "chrome",
    "chrome browser": "chrome",

    "microsoft edge": "edge",
    "edge browser": "edge",

    "visual studio code": "vscode",
    "vs code": "vscode",

    "microsoft word": "word",
    "ms word": "word",
    "word app": "word",

    "microsoft excel": "excel",
    "ms excel": "excel",

    "microsoft powerpoint": "powerpoint",
    "ms powerpoint": "powerpoint",
    "power point": "powerpoint",

    "telegram desktop": "telegram",
    "telegram app": "telegram",

    "chat gpt": "chatgpt",
    "chatgpt desktop": "chatgpt",

    "windows calculator": "calculator",
    "taskmgr": "task manager"
}


APPLICATION_PROCESS_NAMES = {

    "chrome": "chrome.exe",
    "edge": "msedge.exe",
    "vscode": "Code.exe",
    "pycharm": "pycharm64.exe",
    "chatgpt": "ChatGPT.exe",
    "notepad": "notepad.exe",
    "calculator": "CalculatorApp.exe",
    "explorer": "explorer.exe",
    "task manager": "Taskmgr.exe",
    "cmd": "cmd.exe",
    "powershell": "powershell.exe",
    "word": "WINWORD.EXE",
    "excel": "EXCEL.EXE",
    "powerpoint": "POWERPNT.EXE",
    "telegram": "Telegram.exe"
}


# ==========================================================
# 2. NORMALIZE APPLICATION NAME
# ==========================================================

def normalize_application_name(application: str) -> str:

    if not isinstance(application, str):
        raise ValueError("Application name must be a string.")

    application = application.casefold().strip()
    if application.endswith(".exe"):
        application = application[:-4].strip()

    return APPLICATION_ALIASES.get(
        application,
        application
    )


# ==========================================================
# 3. LAUNCH APPLICATION
# ==========================================================

def launch_application(
    app_name: str,
    allowed_applications: dict = None
) -> dict:

    app_name = normalize_application_name(app_name)

    allowed_applications = (
        allowed_applications
        if allowed_applications is not None
        else APPLICATION_ALLOWLIST
    )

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
                "message": "Invalid launch command."
            }

        command = [
            os.path.expandvars(str(argument))
            for argument in command
        ]

        if (
            len(command) == 1
            and command[0].lower().endswith(".lnk")
        ):

            os.startfile(command[0])

        else:

            subprocess.Popen(
                command,
                shell=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )

        return {
            "success": True,
            "message": f"{app_name} launched successfully."
        }

    except FileNotFoundError:

        return {
            "success": False,
            "message": f"Executable not found: {command[0]}"
        }

    except Exception as error:

        return {
            "success": False,
            "message": str(error)
        }


# ==========================================================
# 4. CLOSE APPLICATION BY PROCESS NAME
# ==========================================================

def close_application(process_name: str) -> dict:

    if not process_name or not process_name.strip():
        return {
            "success": False,
            "message": "Process name cannot be empty."
        }

    matched_processes = process_manager.find_processes(
        process_name,
        exact_match=True
    )

    if not matched_processes:
        return {
            "success": False,
            "message": f"{process_name} is not running."
        }

    process_ids = {
        process["pid"]
        for process in matched_processes
    }

    closed_windows = _request_window_close(process_ids)

    if not closed_windows:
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
            f"Close request sent to {len(closed_windows)} "
            f"window(s) for {process_name}."
        )
    }


# ==========================================================
# 5. CLOSE APPLICATION BY WINDOW TITLE
# ==========================================================

def close_application_by_title(
    application_name: str
) -> dict:

    target = application_name.casefold().strip()

    if not target:
        return {
            "success": False,
            "message": "Application name cannot be empty."
        }

    windows = _enumerate_visible_windows()

    matches = [
        window for window in windows
        if window["title"].casefold() == target
    ]

    if not matches:
        matches = [
            window for window in windows
            if target in window["title"].casefold()
        ]

    if not matches:
        return {
            "success": False,
            "message": f"No visible window matched '{application_name}'."
        }

    if len(matches) > 1:
        return {
            "success": False,
            "message": "More than one window matched. Specify a more exact title."
        }

    window = matches[0]

    if not _post_window_close(window["handle"]):
        return {
            "success": False,
            "message": "Windows rejected the close request."
        }

    return {
        "success": True,
        "message": f"Close request sent to '{window['title']}'."
    }


# ==========================================================
# 6. REQUEST WINDOW CLOSE
# ==========================================================

def _request_window_close(process_ids: set) -> list:

    closed_windows = []

    for window in _enumerate_visible_windows():

        if window["process_id"] not in process_ids:
            continue

        if _post_window_close(window["handle"]):
            closed_windows.append(window["handle"])

    return closed_windows


# ==========================================================
# 7. ENUMERATE VISIBLE WINDOWS
# ==========================================================

def _enumerate_visible_windows() -> list:

    user32 = ctypes.WinDLL("user32", use_last_error=True)

    is_window_visible = user32.IsWindowVisible
    is_window_visible.argtypes = (wintypes.HWND,)
    is_window_visible.restype = wintypes.BOOL

    callback_type = ctypes.WINFUNCTYPE(
        wintypes.BOOL,
        wintypes.HWND,
        wintypes.LPARAM
    )

    get_window_process_id = user32.GetWindowThreadProcessId
    get_window_process_id.argtypes = (
        wintypes.HWND,
        ctypes.POINTER(wintypes.DWORD)
    )
    get_window_process_id.restype = wintypes.DWORD

    get_window_text_length = user32.GetWindowTextLengthW
    get_window_text_length.argtypes = (wintypes.HWND,)
    get_window_text_length.restype = ctypes.c_int

    get_window_text = user32.GetWindowTextW
    get_window_text.argtypes = (
        wintypes.HWND,
        wintypes.LPWSTR,
        ctypes.c_int
    )
    get_window_text.restype = ctypes.c_int

    windows = []

    def visit_window(hwnd, _):

        if not is_window_visible(hwnd):
            return True

        process_id = wintypes.DWORD()

        get_window_process_id(
            hwnd,
            ctypes.byref(process_id)
        )

        text_length = get_window_text_length(hwnd)

        if text_length <= 0:
            return True

        title_buffer = ctypes.create_unicode_buffer(
            text_length + 1
        )

        get_window_text(
            hwnd,
            title_buffer,
            len(title_buffer)
        )

        title = title_buffer.value.strip()

        if title:
            windows.append({
                "handle": hwnd,
                "process_id": process_id.value,
                "title": title
            })

        return True

    enum_windows = user32.EnumWindows
    enum_windows.argtypes = (
        callback_type,
        wintypes.LPARAM
    )
    enum_windows.restype = wintypes.BOOL

    callback = callback_type(visit_window)

    if not enum_windows(callback, 0):
        raise ctypes.WinError(ctypes.get_last_error())

    return windows


# ==========================================================
# 8. POST WINDOW CLOSE MESSAGE
# ==========================================================

def _post_window_close(hwnd) -> bool:

    user32 = ctypes.WinDLL("user32", use_last_error=True)

    post_message = user32.PostMessageW

    post_message.argtypes = (
        wintypes.HWND,
        wintypes.UINT,
        wintypes.WPARAM,
        wintypes.LPARAM
    )

    post_message.restype = wintypes.BOOL

    WM_CLOSE = 0x0010

    return bool(
        post_message(hwnd, WM_CLOSE, 0, 0)
    )


# ==========================================================
# 9. CHECK APPLICATION STATUS
# ==========================================================

def is_application_running(
    application: str
) -> dict:

    application = normalize_application_name(application)

    process_name = APPLICATION_PROCESS_NAMES.get(application)

    if not process_name:
        return {
            "success": False,
            "message": f"Unknown application: {application}"
        }

    running = bool(
        process_manager.find_processes(
            process_name,
            exact_match=True
        )
    )

    return {
        "success": True,
        "running": running,
        "message": (
            f"{application} is running."
            if running
            else f"{application} is not running."
        )
    }


# ==========================================================
# 10. DISCOVER INSTALLED APPLICATIONS
# ==========================================================

def discover_applications() -> dict:

    start_menu_paths = [

        Path(os.environ.get("APPDATA", ""))
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs",

        Path(os.environ.get("PROGRAMDATA", ""))
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs"

    ]

    discovered = set()

    for directory in start_menu_paths:

        if not directory.is_dir():
            continue

        for shortcut in directory.rglob("*.lnk"):
            discovered.add(shortcut.stem)

    applications = sorted(discovered)

    return {
        "success": True,
        "applications": applications,
        "count": len(applications)
    }