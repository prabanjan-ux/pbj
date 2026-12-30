import unittest
from unittest.mock import patch

from agent.agent_loop import AgentLoop
from ai.chat_engine import ChatEngine
from config import OLLAMA_MODEL


class KeyboardOllamaClient:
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
                    "content": "I couldn't select a keyboard tool.",
                }
            }
        return {
            "message": {
                "role": "assistant",
                "content": "Keyboard request completed.",
            }
        }

    def close(self):
        self.closed = True


class KeyboardChatIntegrationTests(unittest.TestCase):
    def _run_prompt(self, prompt, handler_name, result):
        client = KeyboardOllamaClient()
        engine = None
        try:
            with patch(
                f"tools.windows.keyboard.{handler_name}",
                return_value=result,
            ) as handler, patch("builtins.input", return_value="yes"):
                engine = ChatEngine(client=client)
                response = engine.send_message("keyboard", prompt)
        finally:
            if engine is not None:
                engine.close()
        return client, handler, response

    def test_keyboard_tools_are_registered_for_main_chat(self):
        engine = ChatEngine(client=KeyboardOllamaClient())
        try:
            for name in ("type_text", "press_key", "hotkey"):
                self.assertTrue(engine.tool_manager.tool_exists(name))
        finally:
            engine.close()

    def test_type_prompt_dispatches_explicit_text_with_confirmation(self):
        client, type_text, response = self._run_prompt(
            'Type "hello world"',
            "type_text",
            {"success": True, "message": "Text typed successfully."},
        )

        self.assertEqual(response, "Keyboard request completed.")
        type_text.assert_called_once_with(text="hello world")
        self.assertEqual(
            client.calls[0]["tool_choice"],
            {
                "type": "function",
                "function": {"name": "type_text"},
            },
        )
        self.assertTrue(
            any(
                message.get("role") == "tool"
                for message in client.calls[1]["messages"]
            )
        )

    def test_single_key_prompt_dispatches_press_key(self):
        client, press_key, response = self._run_prompt(
            "Press Enter",
            "press_key",
            {"success": True, "message": "Pressed enter."},
        )

        self.assertEqual(response, "Keyboard request completed.")
        press_key.assert_called_once_with(key="enter")
        self.assertEqual(
            client.calls[0]["tool_choice"],
            {
                "type": "function",
                "function": {"name": "press_key"},
            },
        )

    def test_shortcut_prompt_dispatches_hotkey(self):
        client, hotkey, response = self._run_prompt(
            "Press Ctrl+Shift+Esc",
            "hotkey",
            {"success": True, "message": "Executed Ctrl+Shift+Esc."},
        )

        self.assertEqual(response, "Keyboard request completed.")
        hotkey.assert_called_once_with(keys=["ctrl", "shift", "escape"])
        self.assertEqual(
            client.calls[0]["tool_choice"],
            {
                "type": "function",
                "function": {"name": "hotkey"},
            },
        )

    def test_non_action_mention_does_not_dispatch_keyboard_tool(self):
        self.assertIsNone(
            AgentLoop._extract_keyboard_tool(
                "I typed my notes yesterday."
            )
        )
        self.assertEqual(
            AgentLoop._extract_keyboard_tool("Hit Escape"),
            ("press_key", {"key": "escape"}),
        )


if __name__ == "__main__":
    unittest.main()
