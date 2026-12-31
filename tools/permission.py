from enum import Enum
from dataclasses import dataclass

READ_ONLY_TOOLS = frozenset({
    "get_cpu_usage",
    "get_memory_info",
    "get_storage_info",
    "get_battery_info",
    "get_network_info",
    "get_gpu_info",
    "get_system_info",
    "get_full_system_report",
    "is_application_running",
    "discover_applications",
    "find_processes",
    "list_processes",
    "search_process",
    "get_process_details",
    "read_clipboard",
    "read_file",
    "get_mouse_position",
    "get_all_windows",
    "get_active_window",
    "list_directory",
    "get_current_directory",
    "get_file_info",
    "get_folder_size",
    "search_files",
    "locate_item",
    "find_empty_folders",
    "find_large_files",
    "find_old_files",
    "find_duplicates",
    "browser_status",
})

ALWAYS_CONFIRM_TOOLS = frozenset({
    "close_application",
    "close_application_by_title",
    "close_browser",
    "clear_clipboard",
    "delete_item",
    "rename_item",
    "move_item",
    "copy_item",
    "organize_directory",
})


# ==========================================================
# PERMISSION LEVELS
# ==========================================================

class PermissionLevel(str, Enum):

    AUTOMATIC = "automatic"
    CONFIRMATION = "confirmation"
    RESTRICTED = "restricted"


# ==========================================================
# PERMISSION RESULT
# ==========================================================

@dataclass
class PermissionResult:

    allowed: bool
    requires_confirmation: bool = False
    message: str = ""


# ==========================================================
# PERMISSION MANAGER
# ==========================================================

class PermissionManager:

    def __init__(self):

        self._restricted_tools = set()

    @staticmethod
    def is_read_only(tool_name: str) -> bool:
        return tool_name in READ_ONLY_TOOLS

    @staticmethod
    def always_requires_confirmation(tool_name: str, arguments: dict) -> bool:
        if tool_name in ALWAYS_CONFIRM_TOOLS:
            return not (
                tool_name == "organize_directory"
                and arguments.get("preview_only") is True
            )
        if tool_name == "create_file" and arguments.get("overwrite") is True:
            return True

        if tool_name == "press_key":
            key = str(arguments.get("key", "")).strip().casefold()
            return key in {
                "enter", "return", "escape", "esc", "delete", "del",
                "backspace", "back",
            }

        if tool_name == "hotkey":
            keys = {
                str(key).strip().casefold()
                for key in arguments.get("keys", [])
            }
            if keys & {
                "enter", "return", "escape", "esc", "delete", "del",
                "backspace", "back",
            }:
                return True
            return (
                {"alt", "f4"}.issubset(keys)
                or {"ctrl", "f4"}.issubset(keys)
                or {"ctrl", "shift", "w"}.issubset(keys)
                or (
                    bool({"ctrl", "control"} & keys)
                    and bool(keys & {"w", "q", "x"})
                )
            )

        return False

    # ======================================================
    # CHECK PERMISSION
    # ======================================================

    def check_permission(
        self,
        permission: str | PermissionLevel,
        user_confirmed: bool = False,
        restricted_approved: bool = False
    ) -> PermissionResult:

        # Validate permission level
        try:
            permission = PermissionLevel(permission)

        except ValueError:
            return PermissionResult(
                allowed=False,
                message="Invalid permission level."
            )

        # --------------------------------------------------
        # AUTOMATIC
        # --------------------------------------------------

        if permission == PermissionLevel.AUTOMATIC:

            return PermissionResult(
                allowed=True,
                message="Automatic permission granted."
            )

        # --------------------------------------------------
        # CONFIRMATION
        # --------------------------------------------------

        if permission == PermissionLevel.CONFIRMATION:

            if not user_confirmed:

                return PermissionResult(
                    allowed=False,
                    requires_confirmation=True,
                    message="User confirmation required."
                )

            return PermissionResult(
                allowed=True,
                message="User confirmation received."
            )

        # --------------------------------------------------
        # RESTRICTED
        # --------------------------------------------------

        if permission == PermissionLevel.RESTRICTED:

            if not restricted_approved:

                return PermissionResult(
                    allowed=False,
                    message="Restricted operation is not authorized."
                )

            if not user_confirmed:

                return PermissionResult(
                    allowed=False,
                    requires_confirmation=True,
                    message="Explicit user confirmation required."
                )

            return PermissionResult(
                allowed=True,
                message="Restricted operation authorized."
            )

        return PermissionResult(
            allowed=False,
            message="Permission denied."
        )