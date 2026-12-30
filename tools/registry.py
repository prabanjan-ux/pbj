from typing import Callable

from .definitions import ToolDefinition


class ToolRegistry:

    def __init__(self):

        self._tools: dict[str, ToolDefinition] = {}
        self._handlers: dict[str, Callable] = {}
        self._ollama_tools_cache: list[dict] | None = None

    # ======================================================
    # 1. REGISTER TOOL
    # ======================================================

    def register(self,definition: ToolDefinition,handler: Callable) -> None:

        if not isinstance(definition, ToolDefinition):
            raise TypeError("Expected a ToolDefinition.")

        if not callable(handler):
            raise TypeError("Handler must be callable.")

        if not definition.name.strip():
            raise ValueError("Tool name cannot be empty.")

        if definition.name in self._tools:
            raise ValueError(
                f"Tool already registered: {definition.name}"
            )

        self._tools[definition.name] = definition
        self._handlers[definition.name] = handler
        self._ollama_tools_cache = None

    # ======================================================
    # 2. CHECK TOOL
    # ======================================================

    def exists(self, tool_name: str) -> bool:

        return tool_name in self._tools

    # ======================================================
    # 3. GET TOOL DEFINITION
    # ======================================================

    def get_definition(self,tool_name: str) -> ToolDefinition | None:

        return self._tools.get(tool_name)

    # ======================================================
    # 4. GET TOOL HANDLER
    # ======================================================

    def get_handler(self,tool_name: str) -> Callable | None:

        return self._handlers.get(tool_name)

    # ======================================================
    # 5. GET ALL TOOLS
    # ======================================================

    def get_all_tools(self) -> list[ToolDefinition]:

        return list(self._tools.values())

    # ======================================================
    # 6. GET TOOLS BY NAME
    # ======================================================

    def get_tools_by_names(self,names: list[str]) -> list[ToolDefinition]:

        return [
            self._tools[name]
            for name in names
            if name in self._tools
        ]

    # ======================================================
    # 7. GET OLLAMA TOOL SCHEMAS
    # ======================================================

    def get_ollama_tools(self) -> list[dict]:
        if self._ollama_tools_cache is None:
            self._ollama_tools_cache = [
                tool.to_ollama_format()
                for tool in self._tools.values()
            ]
        return list(self._ollama_tools_cache)

    # ======================================================
    # 8. REMOVE TOOL
    # ======================================================

    def unregister(self, tool_name: str) -> bool:

        if tool_name not in self._tools:
            return False

        del self._tools[tool_name]
        del self._handlers[tool_name]
        self._ollama_tools_cache = None

        return True

    # ======================================================
    # 9. TOOL COUNT
    # ======================================================

    def count(self) -> int:

        return len(self._tools)

    # ======================================================
    # 10. CLEAR REGISTRY
    # ======================================================

    def clear(self) -> None:

        self._tools.clear()
        self._handlers.clear()
        self._ollama_tools_cache = None