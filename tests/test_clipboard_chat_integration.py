import unittest
from unittest.mock import patch

from tests.agent_fakes import ScriptedAgentClient, TestChatEngine as ChatEngine


class ClipboardChatIntegrationTests(unittest.TestCase):
    def test_clipboard_tools_are_registered_for_main_chat(self):
        engine = ChatEngine(client=ScriptedAgentClient(reply="Hello."))
        try:
            for name in (
                "copy_to_clipboard",
                "read_clipboard",
                "clear_clipboard",
            ):
                self.assertTrue(engine.tool_manager.tool_exists(name))
        finally:
            engine.close()

    def _run_action(self, prompt, tool_name, arguments, result):
        client = ScriptedAgentClient(tool_calls=[{
            "tool_name": tool_name,
            "arguments": arguments,
        }])
        engine = None
        with patch(
            f"tools.windows.clipboard.{tool_name}",
            return_value=result,
        ) as handler, patch("builtins.input", return_value="yes"):
            try:
                engine = ChatEngine(client=client)
                response = engine.send_message("clipboard", prompt)
                history = engine.get_history("clipboard")
            finally:
                if engine:
                    engine.close()
        return client, handler, response, history

    def test_copy_prompt_sends_explicit_text_to_clipboard_tool(self):
        client, copy, response, _ = self._run_action(
            'Copy "remember this" to my clipboard',
            "copy_to_clipboard",
            {"text": "remember this"},
            {"success": True, "message": "Clipboard updated."},
        )

        self.assertIn("copy_to_clipboard", response)
        copy.assert_called_once_with(text="remember this")
        self.assertEqual(
            [tool["function"]["name"] for tool in client.calls[1]["tools"]],
            ["copy_to_clipboard"],
        )

    def test_read_prompt_runs_locally_and_does_not_store_clipboard_text(self):
        client, read, response, history = self._run_action(
            "What is in my clipboard?",
            "read_clipboard",
            {},
            {"success": True, "content": "private clipboard value"},
        )

        self.assertIn("private clipboard value", response)
        read.assert_called_once_with()
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["role"], "user")

    def test_clear_prompt_calls_clipboard_tool_with_explicit_confirmation(self):
        client, clear, response, _ = self._run_action(
            "Clear my clipboard",
            "clear_clipboard",
            {},
            {"success": True, "message": "Clipboard cleared."},
        )

        self.assertIn("clear_clipboard", response)
        clear.assert_called_once_with()
        self.assertEqual(len(client.calls), 2)


if __name__ == "__main__":
    unittest.main()
