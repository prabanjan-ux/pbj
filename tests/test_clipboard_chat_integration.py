import unittest
from unittest.mock import patch

from agent.agent_loop import AgentLoop
from ai.chat_engine import ChatEngine
from config import OLLAMA_MODEL


class ClipboardOllamaClient:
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
                    "content": "I couldn't select a clipboard tool.",
                }
            }
        return {
            "message": {
                "role": "assistant",
                "content": "Clipboard request completed.",
            }
        }

    def close(self):
        self.closed = True


class ClipboardChatIntegrationTests(unittest.TestCase):
    def _run_prompt(self, prompt, handler_name, result):
        client = ClipboardOllamaClient()
        engine = None
        try:
            with patch(
                f"tools.windows.clipboard.{handler_name}",
                return_value=result,
            ) as handler, patch("builtins.input", return_value="yes"):
                engine = ChatEngine(client=client)
                response = engine.send_message("clipboard", prompt)
        finally:
            if engine is not None:
                engine.close()
        return client, handler, response

    def test_clipboard_tools_are_registered_for_main_chat(self):
        engine = ChatEngine(client=ClipboardOllamaClient())
        try:
            for name in (
                "copy_to_clipboard",
                "read_clipboard",
                "clear_clipboard",
            ):
                self.assertTrue(engine.tool_manager.tool_exists(name))
        finally:
            engine.close()

    def test_copy_prompt_sends_explicit_text_to_clipboard_tool(self):
        client, copy, response = self._run_prompt(
            'Copy "remember this" to my clipboard',
            "copy_to_clipboard",
            {
                "success": True,
                "message": "Clipboard content updated successfully.",
            },
        )

        self.assertEqual(response, "Clipboard request completed.")
        copy.assert_called_once_with(text="remember this")
        self.assertEqual(
            client.calls[0]["tool_choice"],
            {
                "type": "function",
                "function": {"name": "copy_to_clipboard"},
            },
        )
        self.assertTrue(
            any(
                message.get("role") == "tool"
                for message in client.calls[1]["messages"]
            )
        )

    def test_read_prompt_calls_clipboard_read_tool(self):
        client, read, response = self._run_prompt(
            "What is in my clipboard?",
            "read_clipboard",
            {"success": True, "content": "clipboard value"},
        )

        self.assertEqual(response, "Clipboard request completed.")
        read.assert_called_once_with()
        self.assertEqual(
            client.calls[0]["tool_choice"],
            {
                "type": "function",
                "function": {"name": "read_clipboard"},
            },
        )

    def test_clear_prompt_calls_clipboard_clear_tool_with_confirmation(self):
        client, clear, response = self._run_prompt(
            "Clear my clipboard",
            "clear_clipboard",
            {
                "success": True,
                "message": "Clipboard cleared successfully.",
            },
        )

        self.assertEqual(response, "Clipboard request completed.")
        clear.assert_called_once_with()
        self.assertEqual(
            client.calls[0]["tool_choice"],
            {
                "type": "function",
                "function": {"name": "clear_clipboard"},
            },
        )

    def test_unrelated_clipboard_word_does_not_trigger_a_tool(self):
        self.assertIsNone(
            AgentLoop._extract_clipboard_tool(
                "I use clipboard managers sometimes."
            )
        )
        self.assertEqual(
            AgentLoop._extract_clipboard_tool("Clear my clipboard"),
            ("clear_clipboard", {}),
        )


if __name__ == "__main__":
    unittest.main()
