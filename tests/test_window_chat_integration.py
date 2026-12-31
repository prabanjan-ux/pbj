import unittest
from unittest.mock import patch

from tests.agent_fakes import ScriptedAgentClient, TestChatEngine as ChatEngine


class WindowChatIntegrationTests(unittest.TestCase):
    def test_window_tools_are_registered_for_main_chat(self):
        engine = ChatEngine(client=ScriptedAgentClient(reply="Hello."))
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
                self.assertTrue(engine.tool_manager.tool_exists(name), name)
        finally:
            engine.close()

    def _run_action(self, prompt, tool_name, arguments, result):
        client = ScriptedAgentClient(tool_calls=[{
            "tool_name": tool_name,
            "arguments": arguments,
        }])
        engine = None
        with patch(
            f"tools.windows.windows.{tool_name}",
            return_value=result,
        ) as handler:
            try:
                engine = ChatEngine(client=client)
                response = engine.send_message("windows", prompt)
                history = engine.get_history("windows")
            finally:
                if engine:
                    engine.close()
        return handler, response, history

    def test_list_windows_calls_tool_and_does_not_store_titles(self):
        list_windows, response, history = self._run_action(
            "Show open windows",
            "get_all_windows",
            {},
            {
                "success": True,
                "windows": [{"title": "Private Editor", "hwnd": 10}],
                "count": 1,
            },
        )

        self.assertIn("Private Editor", response)
        list_windows.assert_called_once_with()
        self.assertEqual(len(history), 1)

    def test_switch_window_prompt_passes_title(self):
        switch, response, _ = self._run_action(
            "Switch to Editor window",
            "switch_window",
            {"title": "Editor"},
            {"success": True, "message": "Switched to Editor."},
        )

        self.assertIn("switch_window", response)
        switch.assert_called_once_with(title="Editor")

    def test_minimize_active_window_uses_window_worker(self):
        client = ScriptedAgentClient(tool_calls=[{
            "tool_name": "minimize_active_window",
            "arguments": {},
        }])
        engine = None
        with patch(
            "tools.windows.windows.minimize_active_window",
            return_value={"success": True, "message": "Minimized Editor."},
        ) as minimize:
            try:
                engine = ChatEngine(client=client)
                response = engine.send_message(
                    "windows",
                    "Minimize the active window.",
                )
            finally:
                if engine:
                    engine.close()

        self.assertIn("minimize_active_window", response)
        minimize.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
