import unittest
import subprocess
from unittest.mock import patch

from ai.chat_engine import ChatEngine
from agent.agent_loop import AgentLoop
from config import OLLAMA_MODEL


class FakeOllamaClient:
    model = OLLAMA_MODEL

    def __init__(
        self,
        no_initial_tool_call=False,
        tool_name="open_application",
        application="notepad",
    ):
        self.calls = []
        self.closed = False
        self.no_initial_tool_call = no_initial_tool_call
        self.tool_name = tool_name
        self.application = application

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
                                "name": self.tool_name,
                                "arguments": {"application": self.application},
                            }
                        }
                    ],
                }
            }

        return {
            "message": {
                "role": "assistant",
                "content": (
                    "Application closed."
                    if self.no_initial_tool_call
                    and self.tool_name == "close_application"
                    else "Application launched."
                    if self.no_initial_tool_call
                    else "Notepad is closed."
                    if self.tool_name == "close_application"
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

    def test_application_close_intent_excludes_windows_and_websites(self):
        self.assertEqual(
            AgentLoop._extract_application_close_name("Close Notepad"),
            "Notepad",
        )
        self.assertEqual(
            AgentLoop._extract_application_close_name(
                "Please quit the Telegram desktop app."
            ),
            "Telegram",
        )
        self.assertIsNone(
            AgentLoop._extract_application_close_name(
                "Close the ChatGPT website"
            )
        )
        self.assertIsNone(
            AgentLoop._extract_application_close_name(
                "Close the Notepad window"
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

    def test_close_notepad_is_dispatched_and_returns_result_to_model(self):
        client = FakeOllamaClient(
            tool_name="close_application",
            application="Notepad",
        )
        engine = ChatEngine(client=client)
        try:
            engine.start_session("close")

            with patch(
                "tools.executor.close_windows_application",
                return_value={
                    "success": True,
                    "message": "notepad.exe closed successfully.",
                },
            ) as close:
                response = engine.send_message("close", "Close Notepad")
        finally:
            engine.close()

        self.assertEqual(response, "Notepad is closed.")
        close.assert_called_once_with("notepad.exe")
        self.assertEqual(
            client.calls[0]["tool_choice"],
            {
                "type": "function",
                "function": {"name": "close_application"},
            },
        )
        self.assertTrue(
            any(
                tool["function"]["name"] == "close_application"
                for tool in client.calls[0]["tools"]
            )
        )

    def test_close_request_is_dispatched_if_model_ignores_tool_choice(self):
        client = FakeOllamaClient(
            no_initial_tool_call=True,
            tool_name="close_application",
            application="ChatGPT",
        )
        engine = ChatEngine(client=client)
        try:
            engine.start_session("close-fallback")

            with patch(
                "tools.executor.close_windows_application",
                return_value={
                    "success": True,
                    "message": "ChatGPT.exe closed successfully.",
                },
            ) as close:
                response = engine.send_message(
                    "close-fallback",
                    "Quit ChatGPT",
                )
        finally:
            engine.close()

        self.assertEqual(response, "Application closed.")
        close.assert_called_once_with("ChatGPT.exe")


if __name__ == "__main__":
    unittest.main()
