import logging
from typing import Callable

from .definitions import get_default_tools
from .registry import ToolRegistry
from .executor import ToolExecutor

from .system import monitoring
from .windows import applications as application_manager
from .windows import processes as process_manager
from .windows import clipboard as clipboard_manager
from .windows import keyboard as keyboard_manager
from .windows import mouse as mouse_manager
from .windows import screenshots as screenshot_manager
from .windows import windows as window_manager
from .files import manager as files_manager
from .browser import foundation as browser_tools

logger = logging.getLogger(__name__)


class ToolManager:

    def __init__(
        self,
        allowed_applications: dict | None = None,
        confirmation_callback=None,
        acting_lock=None,
    ):

        self.registry = ToolRegistry()
        self.executor = ToolExecutor(
            self.registry,
            confirmation_callback=confirmation_callback,
            acting_lock=acting_lock,
        )

        # Direct-launch entries; application launching also falls back to Start.
        self.allowed_applications = (
            allowed_applications
            if allowed_applications is not None
            else application_manager.APPLICATION_ALLOWLIST
        )

        # Tool modules
        self.handler_modules = {
            "system": monitoring,
            "applications": application_manager,
            "processes": process_manager,
            "clipboard": clipboard_manager,
            "keyboard": keyboard_manager,
            "mouse": mouse_manager,
            "screenshots": screenshot_manager,
            "window_management": window_manager,
            "files": files_manager,
            "browser": browser_tools,
        }

        self._register_default_tools()
        logger.info(
            "ToolManager initialized with %d tools",
            self.registry.count()
        )

    # ==========================================================
    # TOOL REGISTRATION
    # ==========================================================

    def _register_default_tools(self):

        definitions = get_default_tools()

        registered = 0
        skipped = []

        for definition in definitions:

            handler = self._find_handler(definition.name)

            if handler is None:
                skipped.append(definition.name)
                logger.warning(
                    "No handler found for tool: %s",
                    definition.name
                )
                continue

            # Register the handler with the registry.
            self.registry.register(
                definition,
                handler
            )

            registered += 1

            logger.debug(
                "Registered tool: %s",
                definition.name
            )

        logger.info(
            "Tool registration completed: %d registered, %d skipped",
            registered,
            len(skipped)
        )

        if skipped:
            logger.warning("Skipped tools: %s", skipped)

    # ==========================================================
    # HANDLER DISCOVERY
    # ==========================================================

    def _find_handler(self, tool_name: str) -> Callable | None:

        # Try configured direct-launch entries before Start menu resolution.
        if tool_name == "launch_application":

            return lambda app_name: application_manager.launch_application(
                app_name=app_name,
                allowed_applications=self.allowed_applications
            )

        if tool_name == "is_application_running":

            return lambda process_name: (
                application_manager.is_application_running(process_name)
            )

        if tool_name == "close_application_by_title":

            return application_manager.close_application_by_title

        if tool_name == "close_application":

            return application_manager.close_application

        # Process termination functions require confirmation.
        # ToolExecutor checks permission before invoking these handlers.
        if tool_name == "terminate_process":

            return lambda pid, force=False: (
                process_manager.terminate_process(
                    pid=pid,
                    confirm=True,
                    force=force
                )
            )

        if tool_name == "close_process":

            return lambda pid, force=False: (
                process_manager.close_process(
                    pid=pid,
                    confirm=True,
                    force=force
                )
            )

        if tool_name in {
            "create_file",
            "rename_item",
            "move_item",
            "copy_item",
            "delete_item",
            "organize_directory",
            "create_backup",
        }:
            handler = getattr(files_manager, tool_name)
            return lambda **arguments: handler(
                **arguments,
                confirmed=True,
            )

        if tool_name == "browser_status":
            return browser_tools.get_browser_status

        # Search for handlers in the registered modules.
        for module in self.handler_modules.values():

            handler = getattr(module, tool_name, None)

            if callable(handler):
                return handler

        return None

    # ==========================================================
    # TOOL RETRIEVAL
    # ==========================================================

    def get_available_tools(self) -> list:

        return self.registry.get_all_tools()

    def get_ollama_tools(self) -> list:

        return self.registry.get_ollama_tools()

    def get_tools_by_names(self, tool_names: list) -> list:

        return self.registry.get_tools_by_names(tool_names)

    # ==========================================================
    # TOOL VALIDATION
    # ==========================================================

    def tool_exists(self, tool_name: str) -> bool:

        return self.registry.exists(tool_name)

    def get_tool_definition(self, tool_name: str):

        return self.registry.get_definition(tool_name)

    # ==========================================================
    # TOOL EXECUTION
    # ==========================================================

    def execute_tool(
        self,
        tool_name: str,
        arguments: dict | None = None,
        user_confirmed: bool = False,
        restricted_approved: bool = False
    ) -> dict:

        arguments = arguments or {}

        if not self.registry.exists(tool_name):

            logger.warning(
                "Attempted to execute unknown tool: %s",
                tool_name
            )

            return {
                "success": False,
                "error": f"Unknown tool: {tool_name}"
            }

        logger.info(
            "Executing tool: %s",
            tool_name
        )

        try:

            result = self.executor.execute(
                tool_name=tool_name,
                arguments=arguments,
                user_confirmed=user_confirmed,
                restricted_approved=restricted_approved
            )

            if result.get("success"):

                logger.info(
                    "Tool executed successfully: %s",
                    tool_name
                )

            else:

                logger.warning(
                    "Tool execution failed: %s | %s",
                    tool_name,
                    result.get("error")
                )

            return result

        except Exception as error:

            logger.exception(
                "Unexpected error executing tool: %s",
                tool_name
            )

            return {
                "success": False,
                "tool": tool_name,
                "error": str(error)
            }

    # ==========================================================
    # TOOL INFORMATION
    # ==========================================================

    def count(self) -> int:

        return self.registry.count()

    def get_tool_names(self) -> list[str]:

        return [
            definition.name
            for definition in self.registry.get_all_tools()
        ]

    # ==========================================================
    # CLEANUP
    # ==========================================================

    def close(self):

        try:
            self.executor.close()
            self.registry.clear()

            logger.info("ToolManager closed successfully")

        except Exception:

            logger.exception("Error while closing ToolManager")