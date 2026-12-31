import unittest
from unittest.mock import patch

from tests.agent_fakes import ScriptedAgentClient, TestChatEngine as ChatEngine


class ScreenshotChatIntegrationTests(unittest.TestCase):
    def test_screenshot_tool_is_registered_for_main_chat(self):
        engine = ChatEngine(client=ScriptedAgentClient(reply="Hello."))
        try:
            self.assertTrue(engine.tool_manager.tool_exists("take_screenshot"))
        finally:
            engine.close()

    def test_explicit_screenshot_request_runs_tool_and_is_not_saved_to_history(self):
        client = ScriptedAgentClient(tool_calls=[{
            "tool_name": "take_screenshot",
            "arguments": {},
        }])
        engine = None
        screenshot_result = {
            "success": True,
            "message": "Screenshot captured successfully.",
            "file_path": "data/screenshots/test.png",
        }
        with patch(
            "tools.windows.screenshots.take_screenshot",
            return_value=screenshot_result,
        ) as take_screenshot, patch("builtins.input", return_value="yes"):
            try:
                engine = ChatEngine(client=client)
                response = engine.send_message(
                    "screenshots",
                    "Can you take a screenshot of my desktop?",
                )
                history = engine.get_history("screenshots")
            finally:
                if engine:
                    engine.close()

        self.assertIn("take_screenshot", response)
        take_screenshot.assert_called_once_with()
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["role"], "user")
        self.assertEqual(
            [tool["function"]["name"] for tool in client.calls[1]["tools"]],
            ["take_screenshot"],
        )

    def test_screenshot_question_does_not_capture_screen(self):
        client = ScriptedAgentClient(reply="Use the screenshot tool to capture it.")
        engine = ChatEngine(client=client)
        try:
            response = engine.send_message(
                "screenshots",
                "How do I take a screenshot?",
            )
        finally:
            engine.close()

        self.assertEqual(response, "Use the screenshot tool to capture it.")
        self.assertEqual(len(client.calls), 1)


if __name__ == "__main__":
    unittest.main()
