import unittest

from tools.definitions import ToolDefinition
from tools.executor import ToolExecutor
from tools.permission import PermissionManager
from tools.registry import ToolRegistry


class ToolExecutorTests(unittest.TestCase):
    def setUp(self):
        self.registry = ToolRegistry()
        self.executor = ToolExecutor(self.registry)
        self.registry.register(
            ToolDefinition(
                name="echo",
                description="Return text.",
                parameters={
                    "type": "object",
                    "properties": {
                        "text": {"type": "string"},
                    },
                    "required": ["text"],
                    "additionalProperties": False,
                },
                permission="automatic",
                timeout=5,
            ),
            lambda text: {"success": True, "text": text},
        )

    def tearDown(self):
        self.executor.close()

    def test_executes_registered_handler(self):
        result = self.executor.execute("echo", {"text": "hello"})
        self.assertTrue(result["success"])
        self.assertEqual(result["result"]["text"], "hello")

    def test_rejects_unknown_tool(self):
        result = self.executor.execute("unknown", {})
        self.assertFalse(result["success"])
        self.assertIn("Unknown tool", result["message"])

    def test_rejects_missing_arguments(self):
        result = self.executor.execute("echo", {})
        self.assertFalse(result["success"])
        self.assertIn("Missing required arguments", result["message"])

    def test_rejects_unexpected_arguments(self):
        result = self.executor.execute("echo", {"text": "hello", "extra": True})
        self.assertFalse(result["success"])
        self.assertIn("Unexpected arguments", result["message"])

    def test_caller_confirmation_flag_does_not_skip_confirmation_tool_prompt(self):
        self.registry.register(
            ToolDefinition(
                name="destructive",
                description="Requires confirmation.",
                parameters={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
                permission="confirmation",
            ),
            lambda: {"success": True},
        )

        denied = self.executor.execute("destructive", {})
        self.assertFalse(denied["success"])
        self.assertTrue(denied["requires_confirmation"])

        self.executor.confirmation_callback = lambda _definition, _arguments: True
        allowed = self.executor.execute("destructive", {}, user_confirmed=True)
        self.assertTrue(allowed["success"])

    def test_permission_manager_is_exported(self):
        self.assertIsInstance(PermissionManager(), PermissionManager)


if __name__ == "__main__":
    unittest.main()
