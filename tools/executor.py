import logging
import platform
import shutil
import subprocess
import webbrowser

from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse

from .registry import ToolRegistry
from .permissions import PermissionManager
from .files import manager as file_manager
from .system import monitoring
from .windows.applications import (
    close_application as close_windows_application,
    close_application_by_title,
    discover_applications,
    is_application_running,
    launch_application,
)
from .windows import clipboard, keyboard, mouse, screenshots, windows
from .windows.processes import (
    close_process,
    get_process_details,
    list_processes,
    search_process,
    terminate_process,
)

logger = logging.getLogger(__name__)


class ToolExecutor:

    def __init__(
        self,
        registry: ToolRegistry,
        permission_manager: PermissionManager
    ):

        self.registry = registry
        self.permissions = permission_manager

        self.handlers = {
            "get_system_info": self.get_system_info,
            "open_website": self.open_website,
            "open_application": self.open_application,
            "close_application": self.close_application,
            "open_folder": self.open_folder,
            "get_current_time": self.get_current_time,
            "get_detailed_system_info": monitoring.get_system_info,
            "get_cpu_usage": monitoring.get_cpu_usage,
            "get_memory_info": monitoring.get_memory_info,
            "get_storage_info": monitoring.get_storage_info,
            "get_battery_info": monitoring.get_battery_info,
            "get_network_info": monitoring.get_network_info,
            "get_gpu_info": monitoring.get_gpu_info,
            "get_full_system_report": monitoring.get_full_system_report,
            "launch_pbj_browser": self.launch_pbj_browser,
            "close_pbj_browser": self.close_pbj_browser,
            "get_pbj_browser_status": self.get_pbj_browser_status,
            "is_application_running": is_application_running,
            "discover_applications": discover_applications,
            "list_processes": list_processes,
            "search_process": search_process,
            "get_process_details": get_process_details,
            "terminate_process": lambda pid, force=False: terminate_process(
                pid, confirm=True, force=force
            ),
            "close_process": lambda pid, force=False: close_process(
                pid, confirm=True, force=force
            ),
            "get_all_windows": windows.get_all_windows,
            "get_active_window": self._get_active_window,
            "switch_window": lambda title: self._window_action(windows.switch_window, title),
            "minimize_window": lambda title: self._window_action(windows.minimize_window, title),
            "maximize_window": lambda title: self._window_action(windows.maximize_window, title),
            "restore_window": lambda title: self._window_action(windows.restore_window, title),
            "minimize_active_window": self._minimize_active_window,
            "type_text": self._type_text,
            "press_key": self._press_key,
            "hotkey": self._hotkey,
            "move_mouse": mouse.move_mouse,
            "click_mouse": mouse.click_mouse,
            "double_click": mouse.double_click,
            "right_click": mouse.right_click,
            "scroll_mouse": mouse.scroll_mouse,
            "drag_mouse": mouse.drag_mouse,
            "get_mouse_position": mouse.get_mouse_position,
            "copy_to_clipboard": self._copy_to_clipboard,
            "read_clipboard": self._read_clipboard,
            "clear_clipboard": self._clear_clipboard,
            "take_screenshot": screenshots.take_screenshot,
            "get_current_directory": file_manager.get_current_directory,
            "list_directory": file_manager.list_directory,
            "search_files": file_manager.search_files,
            "locate_item": file_manager.locate_item,
            "open_file": file_manager.open_file,
            "open_file_with": file_manager.open_file_with,
            "open_managed_folder": file_manager.open_folder,
            "reveal_item": file_manager.reveal_item,
            "create_file": self._create_file,
            "create_folder": file_manager.create_folder,
            "create_nested_folders": file_manager.create_nested_folders,
            "rename_item": self._rename_item,
            "move_item": self._move_item,
            "copy_item": self._copy_item,
            "delete_item": self._delete_item,
            "get_file_info": file_manager.get_file_info,
            "get_folder_size": file_manager.get_folder_size,
            "find_empty_folders": file_manager.find_empty_folders,
            "find_large_files": file_manager.find_large_files,
            "find_old_files": file_manager.find_old_files,
            "find_duplicates": file_manager.find_duplicates,
            "preview_organize_directory": self._preview_organize_directory,
            "organize_directory": self._organize_directory,
            "create_backup": self._create_backup,
        }

        self.application_allowlist = {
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

        self.application_aliases = {
            "microsoft word": "word",
            "ms word": "word",
            "word app": "word",
            "microsoft excel": "excel",
            "ms excel": "excel",
            "excel app": "excel",
            "microsoft powerpoint": "powerpoint",
            "ms powerpoint": "powerpoint",
            "power point": "powerpoint",
            "powerpoint app": "powerpoint",
            "telegram desktop": "telegram",
            "telegram app": "telegram",
            "telegram application": "telegram",
            "chat gpt": "chatgpt",
            "chatgpt desktop": "chatgpt",
            "openai chatgpt": "chatgpt",
        }

        self.application_process_names = {
            "chrome": "chrome.exe",
            "edge": "msedge.exe",
            "vscode": "Code.exe",
            "pycharm": "pycharm64.exe",
            "chatgpt": "ChatGPT.exe",
            "notepad": "notepad.exe",
            "calculator": "CalculatorApp.exe",
            "task manager": "Taskmgr.exe",
            "cmd": "cmd.exe",
            "powershell": "powershell.exe",
            "word": "WINWORD.EXE",
            "excel": "EXCEL.EXE",
            "powerpoint": "POWERPNT.EXE",
            "telegram": "Telegram.exe",
        }

        # FOLDER ALLOWLIST
        # ======================================

        self.folder_allowlist = {
            "downloads": Path.home() / "Downloads",
            "documents": Path.home() / "Documents",
            "desktop": Path.home() / "Desktop"
        }

    # ======================================
    # MAIN EXECUTION FUNCTION
    # ======================================

    def execute(self, tool_name, arguments):

        try:

            # 1. Check registration

            if not self.registry.exists(tool_name):
                logger.warning("Rejected request for an unregistered tool")
                return {
                    "success": False,
                    "error": f"Unknown tool: {tool_name}"
                }

            # 2. Get definition

            definition = self.registry.get_definition(
                tool_name
            )

            # 3. Validate arguments

            validation_error = self.validate_arguments(
                definition.parameters,
                arguments
            )

            if validation_error:
                logger.warning(
                    "Tool arguments rejected: tool=%s",
                    definition.name,
                )
                return {
                    "success": False,
                    "error": validation_error
                }

            # 4. Check permission

            allowed = self.permissions.check_permission(
                definition,
                arguments,
            )

            if not allowed:
                logger.warning(
                    "Tool permission denied: tool=%s",
                    definition.name,
                )
                return {
                    "success": False,
                    "error": "Permission denied or confirmation rejected."
                }

            # 5. Get handler

            handler = self.handlers.get(tool_name)

            if handler is None:
                logger.error(
                    "Registered tool has no handler: tool=%s",
                    definition.name,
                )
                return {
                    "success": False,
                    "error": "Tool handler not implemented."
                }

            # 6. Execute

            result = handler(**arguments)

            if isinstance(result, dict) and result.get("success") is False:
                error = result.get("error") or result.get("message") or "Tool failed."
                return {
                    "success": False,
                    "tool": tool_name,
                    "error": error,
                    "data": result,
                }

            return {
                "success": True,
                "tool": tool_name,
                "data": result
            }

        except Exception as error:
            safe_tool_name = (
                tool_name
                if isinstance(tool_name, str) and self.registry.exists(tool_name)
                else "unknown"
            )
            logger.error(
                "Tool execution raised an exception: tool=%s error_type=%s",
                safe_tool_name,
                type(error).__name__,
            )

            return {
                "success": False,
                "tool": tool_name,
                "error": str(error)
            }

    # ======================================
    # ARGUMENT VALIDATION
    # ======================================

    def validate_arguments(self, schema, arguments):

        if not isinstance(arguments, dict):
            return "Arguments must be a JSON object."

        properties = schema.get("properties", {})
        required = schema.get("required", [])

        additional_allowed = schema.get(
            "additionalProperties",
            False
        )

        # Check required fields

        for field in required:
            if field not in arguments:
                return f"Missing required argument: {field}"

        # Check unexpected fields

        if not additional_allowed:
            for field in arguments:
                if field not in properties:
                    return f"Unexpected argument: {field}"

        # Check argument types

        for field, value in arguments.items():

            if field not in properties:
                continue

            expected_type = properties[field].get("type")

            if expected_type == "string":
                if not isinstance(value, str):
                    return f"{field} must be a string."

            elif expected_type == "integer":
                if type(value) is not int:
                    return f"{field} must be an integer."

            elif expected_type == "number":
                if type(value) not in (int, float):
                    return f"{field} must be a number."

            elif expected_type == "boolean":
                if not isinstance(value, bool):
                    return f"{field} must be a boolean."

            elif expected_type == "object":
                if not isinstance(value, dict):
                    return f"{field} must be an object."

            elif expected_type == "array":
                if not isinstance(value, list):
                    return f"{field} must be an array."

        return None

    # ======================================
    # TOOL 1: SYSTEM INFORMATION
    # ======================================

    def get_system_info(self):

        disk = shutil.disk_usage("C:\\")

        return {
            "operating_system": platform.system(),
            "os_version": platform.version(),
            "processor": platform.processor(),
            "architecture": platform.machine(),

            "total_disk_gb": round(
                disk.total / (1024 ** 3), 2
            ),

            "free_disk_gb": round(
                disk.free / (1024 ** 3), 2
            )
        }

    # ======================================
    # TOOL 2: OPEN WEBSITE
    # ======================================

    def open_website(self, url):

        if not isinstance(url, str):
            raise ValueError("Invalid URL.")

        parsed = urlparse(url)

        if parsed.scheme not in ("http", "https"):
            raise ValueError(
                "Only HTTP and HTTPS websites are allowed."
            )

        if not parsed.hostname:
            raise ValueError("Invalid website address.")

        if parsed.username or parsed.password:
            raise ValueError(
                "URLs containing credentials are not allowed."
            )

        opened = webbrowser.open(url)

        if not opened:
            raise RuntimeError(
                "Could not open the website."
            )

        return {
            "message": "Website opened successfully.",
            "url": url
        }

    # ======================================
    # TOOL 3: OPEN APPLICATION
    # ======================================

    def open_application(self, application):
        application = application.lower().strip()
        application = self.application_aliases.get(
            application,
            application,
        )

        if application not in self.application_allowlist:
            raise ValueError(
                f"Application not allowed: {application}"
            )

        result = launch_application(
            application,
            self.application_allowlist,
        )
        if not result["success"]:
            raise RuntimeError(result["message"])

        return {
            "message": result["message"]
        }

    def close_application(self, application):
        application = application.lower().strip()
        application = self.application_aliases.get(
            application,
            application,
        )
        process_name = self.application_process_names.get(application)
        if process_name is not None:
            result = close_windows_application(process_name)
            if result["success"]:
                return {"message": result["message"]}

        result = close_application_by_title(application)
        if not result["success"]:
            raise RuntimeError(result["message"])

        return {
            "message": result["message"]
        }

    # ======================================
    # TOOL 4: OPEN FOLDER
    # ======================================

    def open_folder(self, folder):

        folder = folder.lower().strip()

        if folder not in self.folder_allowlist:
            raise ValueError(
                f"Folder not allowed: {folder}"
            )

        path = self.folder_allowlist[folder]

        if not path.is_dir():
            raise FileNotFoundError(
                f"Folder not found: {path}"
            )

        subprocess.Popen(
            ["explorer.exe", str(path)],
            shell=False
        )

        return {
            "message": f"{folder} opened successfully.",
            "path": str(path)
        }

    # ======================================
    # TOOL 5: CURRENT TIME
    # ======================================

    def get_current_time(self):

        now = datetime.now().astimezone()

        return {
            "date": now.strftime("%Y-%m-%d"),
            "time": now.strftime("%H:%M:%S"),
            "timezone": str(now.tzinfo)
        }

    def launch_pbj_browser(self):
        from .browser.foundation import launch_browser

        return launch_browser()

    def close_pbj_browser(self):
        from .browser.foundation import close_browser

        return close_browser()

    def get_pbj_browser_status(self):
        from .browser.foundation import get_browser_status

        return get_browser_status()

    @staticmethod
    def _window_action(action, title):
        return ToolExecutor._check_text_result(action(title))

    @staticmethod
    def _minimize_active_window():
        return ToolExecutor._check_text_result(windows.minimize_active_window())

    @staticmethod
    def _get_active_window():
        return ToolExecutor._check_text_result(windows.get_active_window())

    @staticmethod
    def _check_text_result(result):
        if result.startswith(("Could not ", "No active window found.")):
            raise RuntimeError(result)
        return result

    @staticmethod
    def _type_text(text):
        return ToolExecutor._check_text_result(keyboard.type_text(text))

    @staticmethod
    def _press_key(key):
        return ToolExecutor._check_text_result(keyboard.press_key(key))

    @staticmethod
    def _hotkey(keys):
        return ToolExecutor._check_text_result(keyboard.hotkey(*keys))

    @staticmethod
    def _copy_to_clipboard(text):
        result = clipboard.copy_to_clipboard(text)
        if result.startswith("Could not ") or result.startswith("Invalid "):
            raise RuntimeError(result)
        return result

    @staticmethod
    def _read_clipboard():
        result = clipboard.read_clipboard()
        if result.startswith("Could not read clipboard:"):
            raise RuntimeError(result)
        return result

    @staticmethod
    def _clear_clipboard():
        result = clipboard.clear_clipboard()
        if result.startswith("Could not "):
            raise RuntimeError(result)
        return result

    @staticmethod
    def _create_file(path, content=""):
        return file_manager.create_file(path, content=content)

    @staticmethod
    def _rename_item(path, new_name):
        return file_manager.rename_item(path, new_name, confirmed=True)

    @staticmethod
    def _move_item(source, destination):
        return file_manager.move_item(source, destination, confirmed=True)

    @staticmethod
    def _copy_item(source, destination):
        return file_manager.copy_item(source, destination, confirmed=True)

    @staticmethod
    def _delete_item(path):
        return file_manager.delete_item(path, confirmed=True)

    @staticmethod
    def _preview_organize_directory(path, mode="extension", max_files=500):
        return file_manager.organize_directory(
            path, mode=mode, preview_only=True, max_files=max_files
        )

    @staticmethod
    def _organize_directory(path, mode="extension", max_files=500):
        return file_manager.organize_directory(
            path,
            mode=mode,
            confirmed=True,
            preview_only=False,
            max_files=max_files,
        )

    @staticmethod
    def _create_backup(source, destination):
        return file_manager.create_backup(source, destination, confirmed=True)