import unittest
from unittest.mock import patch

from agent.agent_loop import AgentLoop
from ai.chat_engine import ChatEngine
from config import OLLAMA_MODEL


class WindowOllamaClient:
    model = OLLAMA_MODEL

    def __init__(self):
        self.calls = []
        self.closed = False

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
                    "content": "I couldn't select a window tool.",
                }
            }
        return {
            "message": {
                "role": "assistant",
                "content": "Window request completed.",
            }
        }

    def close(self):
        self.closed = True


class WindowChatIntegrationTests(unittest.TestCase):
    def _run_prompt(self, prompt, handler_name, result):
        client = WindowOllamaClient()
        engine = None
        try:
            with patch(
                f"tools.windows.windows.{handler_name}",
                return_value=result,
            ) as handler, patch("builtins.input", return_value="yes"):
                engine = ChatEngine(client=client)
                response = engine.send_message("windows", prompt)
        finally:
            if engine is not None:
                engine.close()
        return client, handler, response

    def test_window_tools_are_registered_for_main_chat(self):
        engine = ChatEngine(client=WindowOllamaClient())
        try:
            for name in (
                "get_all_windows",
                "get_active_window",
                "switch_window",
                "minimize_window",
                "maximize_window",
                "restore_window",
                "minimize_active_window",
            ):
                self.assertTrue(engine.tool_manager.tool_exists(name))
        finally:
            engine.close()

    def test_list_windows_prompt_calls_tool_and_returns_result_to_model(self):
        client, list_windows, response = self._run_prompt(
            "Show open windows",
            "get_all_windows",
            {
                "success": True,
                "windows": [{"title": "Editor", "hwnd": 10}],
                "count": 1,
            },
        )

        self.assertEqual(response, "Window request completed.")
        list_windows.assert_called_once_with()
        self.assertEqual(
            client.calls[0]["tool_choice"],
            {
                "type": "function",
                "function": {"name": "get_all_windows"},
            },
        )
        self.assertTrue(
            any(
                message.get("role") == "tool"
                for message in client.calls[1]["messages"]
            )
        )

    def test_switch_window_prompt_passes_title(self):
        client, switch, response = self._run_prompt(
            "Switch to Editor window",
            "switch_window",
            {"success": True, "message": "Switched to Editor."},
        )

        self.assertEqual(response, "Window request completed.")
        switch.assert_called_once_with(title="Editor")
        self.assertEqual(
            client.calls[0]["tool_choice"],
            {
                "type": "function",
                "function": {"name": "switch_window"},
            },
        )

    def test_minimize_active_window_prompt_calls_active_handler(self):
        client, minimize, response = self._run_prompt(
            "Minimize the active window",
            "minimize_active_window",
            {"success": True, "message": "Minimized Editor."},
        )

        self.assertEqual(response, "Window request completed.")
        minimize.assert_called_once_with()
        self.assertEqual(
            client.calls[0]["tool_choice"],
            {
                "type": "function",
                "function": {"name": "minimize_active_window"},
            },
        )

    def test_window_intent_does_not_override_application_launch(self):
        self.assertIsNone(AgentLoop._extract_window_tool("Open Notepad"))
        self.assertEqual(
            AgentLoop._extract_window_tool("What is the active window?"),
            ("get_active_window", {}),
        )
        self.assertEqual(
            AgentLoop._extract_window_tool("Maximize Editor"),
            ("maximize_window", {"title": "Editor"}),
        )


if __name__ == "__main__":
    unittest.main()
