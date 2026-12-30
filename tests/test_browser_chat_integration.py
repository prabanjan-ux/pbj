import unittest
from unittest.mock import patch

from agent.agent_loop import AgentLoop
from ai.chat_engine import ChatEngine
from config import OLLAMA_MODEL


class BrowserOllamaClient:
    model = OLLAMA_MODEL

    def __init__(self):
        self.calls = []

    def chat_with_tools(self, messages, tools, model, tool_choice=None):
        self.calls.append(
            {
                "messages": messages,
                "tools": tools,
                "model": model,
                "tool_choice": tool_choice,
            }
        )
        if len(self.calls) == 1:
            return {
                "message": {
                    "role": "assistant",
                    "content": "I couldn't select a browser tool.",
                }
            }
        return {
            "message": {
                "role": "assistant",
                "content": "Browser request completed.",
            }
        }

    def close(self):
        pass


class BrowserChatIntegrationTests(unittest.TestCase):
    def _run_prompt(self, prompt, handler_name, result):
        client = BrowserOllamaClient()
        engine = None
        try:
            with patch(
                f"tools.browser.foundation.{handler_name}",
                return_value=result,
            ) as handler, patch("builtins.input", return_value="yes"):
                engine = ChatEngine(client=client)
                response = engine.send_message("browser", prompt)
        finally:
            if engine is not None:
                engine.close()
        return client, handler, response

    def test_browser_tools_are_registered_for_main_chat(self):
        engine = ChatEngine(client=BrowserOllamaClient())
        try:
            for name in ("launch_browser", "close_browser", "browser_status"):
                self.assertTrue(engine.tool_manager.tool_exists(name), name)
        finally:
            engine.close()

    def test_launch_prompt_calls_browser_manager(self):
        client, launch, response = self._run_prompt(
            "Open the browser",
            "launch_browser",
            {"success": True, "message": "PBJ browser launched."},
        )

        self.assertEqual(response, "Browser request completed.")
        launch.assert_called_once_with()
        self.assertEqual(
            client.calls[0]["tool_choice"],
            {
                "type": "function",
                "function": {"name": "launch_browser"},
            },
        )

    def test_close_prompt_passes_permission_and_calls_manager(self):
        _, close, response = self._run_prompt(
            "Close PBJ's browser",
            "close_browser",
            {"success": True, "message": "PBJ browser closed."},
        )

        self.assertEqual(response, "Browser request completed.")
        close.assert_called_once_with()

    def test_status_prompt_calls_browser_status_tool(self):
        client, status, response = self._run_prompt(
            "Is the browser running?",
            "get_browser_status",
            {"running": True, "profile": "browser-profile"},
        )

        self.assertEqual(response, "Browser request completed.")
        status.assert_called_once_with()
        self.assertEqual(
            client.calls[0]["tool_choice"],
            {
                "type": "function",
                "function": {"name": "browser_status"},
            },
        )

    def test_browser_routing_does_not_override_named_app_launch(self):
        self.assertIsNone(AgentLoop._extract_browser_tool("Open Chrome"))
        self.assertIsNone(AgentLoop._extract_browser_tool("Open Chrome browser"))
        self.assertEqual(
            AgentLoop._extract_browser_tool("Launch PBJ browser"),
            ("launch_browser", {}),
        )


if __name__ == "__main__":
    unittest.main()
