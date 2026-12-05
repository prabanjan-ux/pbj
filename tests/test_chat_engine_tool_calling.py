import unittest
import subprocess
from unittest.mock import patch

from ai.chat_engine import ChatEngine
from agent.agent_loop import AgentLoop
from config import OLLAMA_MODEL


class FakeOllamaClient:
    model = OLLAMA_MODEL

    def __init__(self, no_initial_tool_call=False):
        self.calls = []
        self.closed = False
        self.no_initial_tool_call = no_initial_tool_call

    def check_connection(self):
        return True

    def model_available(self):
        return True

    def chat_with_tools(self, messages, tools, model, tool_choice=None):
        self.calls.append(
            {
                "messages": messages,
                "tools": tools,
                "model": model,
                "tool_choice": tool_choice,
            }
        )

        if len(self.calls) == 1 and self.no_initial_tool_call:
            return {
                "message": {
                    "role": "assistant",
                    "content": "I don't have a tool for that.",
                }
            }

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
                "content": (
                    "Application launched."
                    if self.no_initial_tool_call
                    else "Notepad is open."
                ),
            }
        }

    def close(self):
        self.closed = True


class ChatEngineToolCallingTests(unittest.TestCase):
    def test_application_intent_excludes_explicit_website_requests(self):
        self.assertTrue(
            AgentLoop._is_application_launch_request("Open ChatGPT")
        )
        self.assertFalse(
            AgentLoop._is_application_launch_request(
                "Open the ChatGPT website"
            )
        )
        self.assertFalse(
            AgentLoop._is_application_launch_request(
                "Open ChatGPT in a browser"
            )
        )

    def test_open_notepad_is_dispatched_and_result_returns_to_model(self):
        client = FakeOllamaClient()
        engine = ChatEngine(client=client)
        try:
            engine.start_session("test")

            with patch("tools.executor.subprocess.Popen") as popen:
                response = engine.send_message("test", "Open Notepad")
        finally:
            engine.close()

        self.assertEqual(response, "Notepad is open.")
        popen.assert_called_once()
        self.assertEqual(popen.call_args.args[0], ["notepad.exe"])
        self.assertEqual(len(client.calls), 2)

        second_request = client.calls[1]
        self.assertEqual(second_request["model"], OLLAMA_MODEL)
        self.assertIsNone(second_request["tool_choice"])
        self.assertEqual(
            client.calls[0]["tool_choice"],
            {
                "type": "function",
                "function": {"name": "open_application"},
            },
        )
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

    def test_application_request_is_dispatched_if_model_ignores_tool_choice(self):
        client = FakeOllamaClient(no_initial_tool_call=True)
        engine = ChatEngine(client=client)
        try:
            engine.start_session("fallback")

            with patch("tools.executor.subprocess.Popen") as popen:
                response = engine.send_message("fallback", "Open ChatGPT")
        finally:
            engine.close()

        self.assertEqual(response, "Application launched.")
        popen.assert_called_once_with(
            [
                "explorer.exe",
                r"shell:AppsFolder\OpenAI.ChatGPT-Desktop_2p2nqsd0c76g0!ChatGPT",
            ],
            shell=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


if __name__ == "__main__":
    unittest.main()
