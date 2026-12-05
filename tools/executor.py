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
            "open_folder": self.open_folder,
            "get_current_time": self.get_current_time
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
                definition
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

        command = self.application_allowlist[application]

        if application == "settings":
            subprocess.Popen(
                ["explorer.exe", "ms-settings:"],
                shell=False
            )
        else:
            subprocess.Popen(
                command,
                shell=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )

        return {
            "message": f"{application} launch requested."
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