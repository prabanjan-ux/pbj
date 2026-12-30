import unittest
from unittest.mock import patch

from agent.agent_loop import AgentLoop
from ai.chat_engine import ChatEngine
from config import OLLAMA_MODEL


class ScreenshotOllamaClient:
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
                    "content": "I couldn't select a screenshot tool.",
                }
            }
        return {
            "message": {
                "role": "assistant",
                "content": "Screenshot saved.",
            }
        }

    def close(self):
        self.closed = True


class ScreenshotChatIntegrationTests(unittest.TestCase):
    def test_screenshot_tool_is_registered_for_main_chat(self):
        engine = ChatEngine(client=ScreenshotOllamaClient())
        try:
            self.assertTrue(engine.tool_manager.tool_exists("take_screenshot"))
        finally:
            engine.close()

    def test_explicit_screenshot_request_runs_tool_and_returns_result_to_model(self):
        client = ScreenshotOllamaClient()
        engine = None
        screenshot_result = {
            "success": True,
            "message": "Screenshot captured successfully.",
            "file_path": "data/screenshots/test.png",
        }
        try:
            with patch(
                "tools.windows.screenshots.take_screenshot",
                return_value=screenshot_result,
            ) as take_screenshot, patch("builtins.input", return_value="yes"):
                engine = ChatEngine(client=client)
                response = engine.send_message(
                    "screenshots",
                    "Can you take a screenshot of my desktop?",
                )
        finally:
            if engine is not None:
                engine.close()

        self.assertEqual(response, "Screenshot saved.")
        take_screenshot.assert_called_once_with()
        self.assertEqual(
            client.calls[0]["tool_choice"],
            {
                "type": "function",
                "function": {"name": "take_screenshot"},
            },
        )
        self.assertTrue(
            any(
                message.get("role") == "tool"
                for message in client.calls[1]["messages"]
            )
        )

    def test_screenshot_question_does_not_capture_screen(self):
        self.assertIsNone(
            AgentLoop._extract_screenshot_tool(
                "How do I take a screenshot?"
            )
        )
        self.assertEqual(
            AgentLoop._extract_screenshot_tool("Capture a screenshot"),
            ("take_screenshot", {}),
        )
        self.assertEqual(
            AgentLoop._extract_screenshot_tool("Capture my screen"),
            ("take_screenshot", {}),
        )


if __name__ == "__main__":
    unittest.main()
