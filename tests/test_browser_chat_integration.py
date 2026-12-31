import unittest
from unittest.mock import patch

from tests.agent_fakes import ScriptedAgentClient, TestChatEngine as ChatEngine


class BrowserChatIntegrationTests(unittest.TestCase):
    def test_browser_tools_are_registered_for_main_chat(self):
        engine = ChatEngine(client=ScriptedAgentClient(reply="Hello."))
        try:
            for name in (
                "launch_browser",
                "close_browser",
                "browser_status",
                "open_website",
            ):
                self.assertTrue(engine.tool_manager.tool_exists(name), name)
        finally:
            engine.close()

    def test_website_search_uses_browser_worker_and_encoded_tool_arguments(self):
        client = ScriptedAgentClient(tool_calls=[{
            "tool_name": "open_website",
            "arguments": {
                "browser": "chrome",
                "site": "youtube",
                "query": "lofi",
            },
        }])
        engine = None
        with patch(
            "tools.browser.foundation.open_website",
            return_value={
                "success": True,
                "message": "Opened YouTube search.",
            },
        ) as open_website:
            try:
                engine = ChatEngine(client=client)
                response = engine.send_message(
                    "browser",
                    "Search YouTube for lofi in Chrome.",
                )
            finally:
                if engine:
                    engine.close()

        self.assertIn("open_website", response)
        open_website.assert_called_once_with(
            browser="chrome",
            site="youtube",
            query="lofi",
        )
        self.assertIsNone(client.calls[0]["tools"])
        self.assertEqual(
            [tool["function"]["name"] for tool in client.calls[1]["tools"]],
            ["open_website"],
        )

    def test_named_app_launch_is_owned_by_apps_worker_not_browser_worker(self):
        client = ScriptedAgentClient(tool_calls=[{
            "tool_name": "launch_application",
            "arguments": {"app_name": "Chrome"},
        }])
        engine = None
        with patch(
            "tools.windows.applications.launch_application",
            return_value={"success": True, "message": "Opened Chrome."},
        ) as launch:
            try:
                engine = ChatEngine(client=client)
                response = engine.send_message("browser", "Open Chrome.")
            finally:
                if engine:
                    engine.close()

        self.assertIn("launch_application", response)
        self.assertEqual(launch.call_args.kwargs["app_name"], "Chrome")
        self.assertEqual(
            [tool["function"]["name"] for tool in client.calls[1]["tools"]],
            ["launch_application"],
        )

    def test_plain_browser_question_returns_without_tools(self):
        client = ScriptedAgentClient(reply="A browser displays web pages.")
        engine = ChatEngine(client=client)
        try:
            response = engine.send_message("browser", "What is a browser?")
        finally:
            engine.close()

        self.assertEqual(response, "A browser displays web pages.")
        self.assertEqual(len(client.calls), 1)
        self.assertIsNone(client.calls[0]["tools"])


if __name__ == "__main__":
    unittest.main()
