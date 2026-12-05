from typing import Callable

from .definitions import ToolDefinition


class ToolRegistry:

    def __init__(self):

        self._tools = {}
        self._handlers = {}

    # ======================================
    # REGISTER TOOL
    # ======================================

    def register(
        self,
        definition: ToolDefinition,
        handler: Callable
    ):

        if definition.name in self._tools:

            raise ValueError(
                f"Tool already registered: {definition.name}"
            )

        self._tools[definition.name] = definition

        self._handlers[definition.name] = handler

    # ======================================
    # CHECK TOOL
    # ======================================

    def exists(self, tool_name: str) -> bool:

        return tool_name in self._tools

    # ======================================
    # GET TOOL DEFINITION
    # ======================================

    def get_definition(self, tool_name: str):

        return self._tools.get(tool_name)

    # ======================================
    # GET TOOL HANDLER
    # ======================================

    def get_handler(self, tool_name: str):

        return self._handlers.get(tool_name)

    # ======================================
    # GET ALL TOOLS
    # ======================================

    def get_all_tools(self):

        return list(self._tools.values())

    # ======================================
    # GET OLLAMA TOOL SCHEMAS
    # ======================================

    def get_ollama_tools(self):

        return [
            tool.to_ollama_format()
            for tool in self._tools.values()
        ]

    # ======================================
    # REMOVE TOOL
    # ======================================

    def unregister(self, tool_name: str):

        if tool_name not in self._tools:

            return False

        del self._tools[tool_name]
        del self._handlers[tool_name]

        return True

    # ======================================
    # TOOL COUNT
    # ======================================

    def count(self):

        return len(self._tools)