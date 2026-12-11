from datetime import datetime
from typing import Any


class ResultHandler:

    @staticmethod
    def process(tool_name: str, result: dict) -> dict:
        """
        Standardizes the result returned by a tool.
        """

        if not isinstance(result, dict):
            return ResultHandler._error(
                tool_name,
                "Tool returned an invalid result."
            )

        success = result.get("success", True)

        if not success:
            return ResultHandler._error(
                tool_name,
                result.get("error", result.get("message", "Tool execution failed."))
            )

        return {
            "success": True,
            "tool": tool_name,
            "data": result,
            "timestamp": datetime.now().isoformat()
        }

    @staticmethod
    def _error(tool_name: str, message: str) -> dict:
        return {
            "success": False,
            "tool": tool_name,
            "error": message,
            "timestamp": datetime.now().isoformat()
        }

    @staticmethod
    def to_model_format(result: dict) -> str:
        """
        Converts the result into a string for Ollama.
        """

        import json

        return json.dumps(result, default=str, ensure_ascii=False)

    @staticmethod
    def to_user_format(result: dict) -> str:
        """
        Creates a readable response for the user.
        """

        if not result.get("success"):
            return f"Couldn't complete the operation: {result.get('error')}"

        return str(result.get("data", "Operation completed successfully."))