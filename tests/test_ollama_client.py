import json
import logging
import unittest
from contextlib import nullcontext
from io import StringIO
from unittest.mock import patch

import httpx

from ai.ollama_client import OllamaClient
from config import OLLAMA_NUM_CTX, OLLAMA_TEMPERATURE


def _stream_response(chunks, status_code=200, headers=None):
    body = b"".join(
        json.dumps(chunk).encode("utf-8") + b"\n"
        for chunk in chunks
    )
    return httpx.Response(
        status_code,
        content=body,
        headers=headers,
        request=httpx.Request("POST", "http://localhost/api/chat"),
    )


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
        response = _stream_response(
            [
                {"message": {"role": "assistant", "content": "H"}},
                {
                    "message": {"content": "i"},
                    "done": True,
                },
            ]
        )

        with patch.object(
            self.client._http,
            "stream",
            return_value=nullcontext(response),
        ) as stream:
            self.assertEqual(self.client.chat(messages), "Hi")

        payload = stream.call_args.kwargs["json"]
        self.assertTrue(payload["stream"])
        self.assertEqual(payload["messages"], messages)
        self.assertEqual(payload["options"]["temperature"], OLLAMA_TEMPERATURE)
        self.assertEqual(payload["options"]["num_ctx"], OLLAMA_NUM_CTX)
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
        tool_response = _stream_response(
            [
                {
                    "message": {
                        "tool_calls": [
                            {
                                "index": 0,
                                "id": "call_1",
                                "function": {
                                    "name": "open_application",
                                    "arguments": '{"application":"notepad"}',
                                },
                            }
                        ]
                    },
                    "done": True,
                }
            ]
        )

        with patch.object(
            self.client._http,
            "stream",
            return_value=nullcontext(tool_response),
        ) as stream:
            result = self.client.chat_with_tools(
                messages,
                tools,
                model="test-model",
                tool_choice={
                    "type": "function",
                    "function": {"name": "open_application"},
                },
            )

        payload = stream.call_args.kwargs["json"]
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
        self.assertEqual(
            result["message"]["tool_calls"],
            [
                {
                    "id": "call_1",
                    "type": "function",
                    "function": {
                        "name": "open_application",
                        "arguments": {"application": "notepad"},
                    },
                }
            ],
        )

    def test_streamed_tool_call_fragments_are_assembled(self):
        response = _stream_response(
            [
                {
                    "message": {
                        "tool_calls": [
                            {
                                "index": 0,
                                "function": {
                                    "name": "open_application",
                                    "arguments": '{"application":',
                                },
                            }
                        ]
                    }
                },
                {
                    "message": {
                        "tool_calls": [
                            {
                                "index": 0,
                                "function": {
                                    "arguments": '"notepad"}',
                                },
                            }
                        ]
                    },
                    "done": True,
                },
            ]
        )
        with patch.object(
            self.client._http, "stream", return_value=nullcontext(response)
        ):
            result = self.client.chat_with_tools([], [])

        self.assertEqual(
            result["message"]["tool_calls"][0]["function"]["arguments"],
            {"application": "notepad"},
        )

    def test_transient_http_error_is_retried_with_retry_after(self):
        failed = httpx.Response(
            503,
            headers={"Retry-After": "0"},
            request=httpx.Request("POST", "http://localhost/api/chat"),
        )
        succeeded = _stream_response(
            [{"message": {"content": "ready"}, "done": True}]
        )
        responses = iter([failed, succeeded])
        with (
            patch.object(
                self.client._http,
                "stream",
                side_effect=lambda *args, **kwargs: nullcontext(next(responses)),
            ) as stream,
            patch("ai.ollama_client.time.sleep") as sleep,
        ):
            result = self.client.chat([])

        self.assertEqual(result, "ready")
        self.assertEqual(stream.call_count, 2)
        sleep.assert_called_once_with(0.0)

    def test_non_retryable_http_error_is_not_retried_or_logged_with_prompt(self):
        secret_prompt = "private prompt content"
        response = httpx.Response(
            400,
            request=httpx.Request("POST", "http://localhost/api/chat"),
        )
        logger = logging.getLogger("ai.ollama_client")
        output = StringIO()
        handler = logging.StreamHandler(output)
        logger.addHandler(handler)
        self.addCleanup(logger.removeHandler, handler)
        try:
            with patch.object(
                self.client._http,
                "stream",
                return_value=nullcontext(response),
            ) as stream:
                with self.assertRaises(httpx.HTTPStatusError):
                    self.client.chat([{"role": "user", "content": secret_prompt}])
        finally:
            handler.flush()

        self.assertEqual(stream.call_count, 1)
        self.assertNotIn(secret_prompt, output.getvalue())

    def test_incomplete_stream_is_rejected(self):
        response = _stream_response([{"message": {"content": "partial"}}])
        with patch.object(
            self.client._http, "stream", return_value=nullcontext(response)
        ):
            with self.assertRaisesRegex(ValueError, "incomplete"):
                self.client.chat([])
