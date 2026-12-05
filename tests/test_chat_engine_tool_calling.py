import unittest
from pathlib import Path
from unittest.mock import patch

from ai.chat_engine import ChatEngine
from config import OLLAMA_MODEL


class FakeOllamaClient:
    model = OLLAMA_MODEL

    def __init__(self):
        self.calls = []
        self.closed = False

    def check_connection(self):
        return True

    def model_available(self):
        return True

    def chat_with_tools(self, messages, tools, model):
        self.calls.append(
            {
                "messages": messages,
                "tools": tools,
                "model": model,
            }
        )

        if len(self.calls) == 1:
            return {
                "message": {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {
                            "function": {
                                "name": "open_application",
                                "arguments": {"application": "notepad"},
                            }
                        }
                    ],
                }
            }

        return {
            "message": {
                "role": "assistant",
                "content": "Notepad is open.",
            }
        }

    def close(self):
        self.closed = True


class ChatEngineToolCallingTests(unittest.TestCase):
    def test_open_notepad_is_dispatched_and_result_returns_to_model(self):
        client = FakeOllamaClient()
        engine = ChatEngine(client=client)
        try:
            engine.start_session("test")

            with patch(
                "tools.executor.ToolExecutor._find_start_menu_shortcut",
                return_value=Path("Notepad.lnk"),
            ), patch("tools.executor.os.startfile") as startfile:
                response = engine.send_message("test", "Open Notepad")
        finally:
            engine.close()

        self.assertEqual(response, "Notepad is open.")
        startfile.assert_called_once_with("Notepad.lnk")
        self.assertEqual(len(client.calls), 2)

        second_request = client.calls[1]
        self.assertEqual(second_request["model"], OLLAMA_MODEL)
        self.assertTrue(
            any(
                tool["function"]["name"] == "open_application"
                for tool in second_request["tools"]
            )
        )
        self.assertTrue(
            any(message.get("role") == "tool" for message in second_request["messages"])
        )
        self.assertTrue(client.closed)


if __name__ == "__main__":
    unittest.main()
