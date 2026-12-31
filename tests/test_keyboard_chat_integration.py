import unittest
from unittest.mock import patch

from tests.agent_fakes import ScriptedAgentClient, TestChatEngine as ChatEngine


class KeyboardChatIntegrationTests(unittest.TestCase):
    def test_keyboard_tools_are_registered_for_main_chat(self):
        engine = ChatEngine(client=ScriptedAgentClient(reply="Hello."))
        try:
            for name in ("type_text", "press_key", "hotkey"):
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
            f"tools.windows.keyboard.{tool_name}",
            return_value=result,
        ) as handler, patch("builtins.input", return_value="yes"):
            try:
                engine = ChatEngine(client=client)
                response = engine.send_message("keyboard", prompt)
            finally:
                if engine:
                    engine.close()
        return client, handler, response

    def test_type_prompt_dispatches_explicit_text(self):
        client, type_text, response = self._run_action(
            'Type "hello world"',
            "type_text",
            {"text": "hello world"},
            {"success": True, "message": "Text typed successfully."},
        )

        self.assertIn("type_text", response)
        type_text.assert_called_once_with(text="hello world")
        self.assertEqual(len(client.calls), 2)

    def test_submit_key_requires_confirmation(self):
        _, press_key, response = self._run_action(
            "Press Enter",
            "press_key",
            {"key": "enter"},
            {"success": True, "message": "Pressed enter."},
        )

        self.assertIn("press_key", response)
        press_key.assert_called_once_with(key="enter")

    def test_shortcut_prompt_dispatches_hotkey(self):
        _, hotkey, response = self._run_action(
            "Press Ctrl+Shift+Esc",
            "hotkey",
            {"keys": ["ctrl", "shift", "escape"]},
            {"success": True, "message": "Executed shortcut."},
        )

        self.assertIn("hotkey", response)
        hotkey.assert_called_once_with(keys=["ctrl", "shift", "escape"])

    def test_question_about_keyboard_does_not_execute_a_tool(self):
        client = ScriptedAgentClient(reply="A keyboard is an input device.")
        engine = ChatEngine(client=client)
        try:
            response = engine.send_message(
                "keyboard",
                "What is a keyboard?",
            )
        finally:
            engine.close()

        self.assertEqual(response, "A keyboard is an input device.")
        self.assertEqual(len(client.calls), 1)


if __name__ == "__main__":
    unittest.main()
