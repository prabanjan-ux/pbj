import json
import os
import platform
import re
import shutil
import subprocess
import webbrowser

from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse

from .registry import ToolRegistry
from .permissions import PermissionManager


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
                return {
                    "success": False,
                    "error": validation_error
                }

            # 4. Check permission

            allowed = self.permissions.check_permission(
                definition
            )

            if not allowed:
                return {
                    "success": False,
                    "error": "Permission denied or confirmation rejected."
                }

            # 5. Get handler

            handler = self.handlers.get(tool_name)

            if handler is None:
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
        requested_name = self._normalize_application_name(application)
        if not requested_name:
            raise ValueError("Application name cannot be empty.")

        shortcut = self._find_start_menu_shortcut(requested_name)
        if shortcut is not None:
            os.startfile(str(shortcut))
            launched_name = shortcut.stem
        else:
            app_id, launched_name = self._find_packaged_application(
                requested_name
            )
            if app_id is None:
                raise ValueError(
                    f"No installed Start Menu application matched '{application}'."
                )

            self._launch_packaged_application(app_id)

        return {
            "message": f"{launched_name} launch requested."
        }

    @staticmethod
    def _launch_packaged_application(app_id):
        subprocess.Popen(
            ["explorer.exe", f"shell:AppsFolder\\{app_id}"],
            shell=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    @staticmethod
    def _normalize_application_name(name):
        words = re.sub(r"[^a-z0-9]+", " ", name.casefold()).split()
        while words and words[-1] in {"app", "application", "desktop"}:
            words.pop()
        return " ".join(words)

    @classmethod
    def _application_name_matches(cls, requested_name, installed_name):
        installed_name = cls._normalize_application_name(installed_name)
        return (
            requested_name == installed_name
            or requested_name.endswith(f" {installed_name}")
        )

    def _find_start_menu_shortcut(self, requested_name):
        appdata = os.environ.get("APPDATA")
        program_data = os.environ.get("PROGRAMDATA")
        start_menu_roots = [
            Path(folder) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
            for folder in (appdata, program_data)
            if folder
        ]

        matches = []
        for root in start_menu_roots:
            if root.is_dir():
                matches.extend(
                    shortcut
                    for shortcut in root.rglob("*.lnk")
                    if self._application_name_matches(
                        requested_name,
                        shortcut.stem,
                    )
                )

        if not matches:
            return None

        longest_match = max(
            len(self._normalize_application_name(path.stem))
            for path in matches
        )
        best_matches = [
            path
            for path in matches
            if len(self._normalize_application_name(path.stem))
            == longest_match
        ]
        if len(best_matches) > 1:
            raise ValueError(
                f"Multiple installed applications matched '{requested_name}'."
            )
        return best_matches[0]

    def _find_packaged_application(self, requested_name):
        command = (
            "Get-StartApps | Select-Object Name, AppID | "
            "ConvertTo-Json -Compress"
        )
        result = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                command,
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )
        apps = json.loads(result.stdout) if result.stdout.strip() else []
        if isinstance(apps, dict):
            apps = [apps]

        matches = [
            app
            for app in apps
            if isinstance(app, dict)
            and isinstance(app.get("Name"), str)
            and isinstance(app.get("AppID"), str)
            and self._application_name_matches(
                requested_name,
                app["Name"],
            )
        ]
        if not matches:
            return None, None

        longest_match = max(
            len(self._normalize_application_name(app["Name"]))
            for app in matches
        )
        best_matches = [
            app
            for app in matches
            if len(self._normalize_application_name(app["Name"]))
            == longest_match
        ]
        app_ids = {app["AppID"] for app in best_matches}
        if len(app_ids) > 1:
            raise ValueError(
                f"Multiple installed applications matched '{requested_name}'."
            )

        app = best_matches[0]
        return app["AppID"], app["Name"]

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