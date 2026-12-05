import unittest
from unittest.mock import patch

import httpx

from ai.ollama_client import OllamaClient
from config import OLLAMA_TEMPERATURE


class OllamaClientModelAvailabilityTests(unittest.TestCase):
    def setUp(self):
        self.client = OllamaClient()
        self.addCleanup(self.client.close)

    def test_exact_model_tag_is_available(self):
        with patch.object(
            self.client,
            "list_models",
            return_value=[{"name": self.client.model}],
        ):
            self.assertTrue(self.client.model_available())

    def test_different_model_variant_is_not_available(self):
        with patch.object(
            self.client,
            "list_models",
            return_value=[{"name": f"{self.client.model}-other"}],
        ):
            self.assertFalse(self.client.model_available())

    def test_chat_preserves_messages_and_uses_configured_options(self):
        messages = [{"role": "user", "content": "Hello"}]
        response = httpx.Response(
            200,
            json={"message": {"content": "Hi"}},
            request=httpx.Request("POST", "http://localhost/api/chat"),
        )

        with patch.object(
            self.client._http,
            "post",
            return_value=response,
        ) as post:
            self.assertEqual(self.client.chat(messages), "Hi")

        payload = post.call_args.kwargs["json"]
        self.assertEqual(payload["messages"], messages)
        self.assertEqual(payload["options"]["temperature"], OLLAMA_TEMPERATURE)
        self.assertEqual(payload["options"]["num_ctx"], 4096)
        self.assertEqual(payload["options"]["num_predict"], 512)
        self.assertEqual(messages, [{"role": "user", "content": "Hello"}])

    def test_chat_with_tools_sends_tool_schemas_and_returns_tool_calls(self):
        messages = [{"role": "user", "content": "Open Notepad"}]
        tools = [
            {
                "type": "function",
                "function": {
                    "name": "open_application",
                    "parameters": {"type": "object"},
                },
            }
        ]
        tool_response = {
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
        response = httpx.Response(
            200,
            json=tool_response,
            request=httpx.Request("POST", "http://localhost/api/chat"),
        )

        with patch.object(
            self.client._http,
            "post",
            return_value=response,
        ) as post:
            result = self.client.chat_with_tools(
                messages,
                tools,
                model="test-model",
                tool_choice={
                    "type": "function",
                    "function": {"name": "open_application"},
                },
            )

        payload = post.call_args.kwargs["json"]
        self.assertEqual(payload["model"], "test-model")
        self.assertEqual(payload["messages"], messages)
        self.assertEqual(payload["tools"], tools)
        self.assertEqual(
            payload["tool_choice"],
            {
                "type": "function",
                "function": {"name": "open_application"},
            },
        )
        self.assertEqual(result, tool_response)
