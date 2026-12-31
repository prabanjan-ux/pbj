import copy
import unittest
from unittest.mock import patch

import httpx

from ai.model_provider import (
    ProviderRequestError,
    ProviderResponse,
    ProvidersUnavailable,
)
from ai.openai_compatible_client import OpenAICompatibleProvider
from ai.provider_router import OllamaProvider, ProviderRouter
from ai.quota_manager import QuotaManager
from config import PROVIDER_SETTINGS


class FakeProvider:
    def __init__(self, provider_id, model, outcomes):
        self.provider_id = provider_id
        self.model = model
        self.outcomes = list(outcomes)
        self.calls = []
        self.closed = False

    def complete(self, messages, tools=None, tool_choice=None):
        self.calls.append((messages, tools, tool_choice))
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    def close(self):
        self.closed = True

    def check_connection(self):
        return False

    def model_available(self):
        return False


def response(provider, model, content="ok", prompt=10, completion=2):
    return ProviderResponse(
        provider=provider,
        model=model,
        message={"role": "assistant", "content": content},
        prompt_tokens=prompt,
        completion_tokens=completion,
    )


class ProviderRoutingTests(unittest.TestCase):
    def _router(self, groq=None, gemini=None, local=None, quota=None, env=None):
        quota = quota or QuotaManager(":memory:", {})
        self.addCleanup(quota.close)
        providers = {"ollama": local or FakeProvider(
            "ollama",
            "local-model",
            [response("ollama", "local-model", "local")],
        )}
        if groq is not None:
            providers["groq"] = groq
        if gemini is not None:
            providers["gemini"] = gemini
        router = ProviderRouter(
            copy.deepcopy(PROVIDER_SETTINGS),
            environment=(
                env if env is not None else {"GROQ_API_KEY": "groq-test-key"}
            ),
            provider_overrides=providers,
            quota_manager=quota,
        )
        self.addCleanup(router.close)
        return router, quota

    def test_ollama_adapter_keeps_tool_list_optional(self):
        class Client:
            model = "local-model"

            def chat_with_tools(self, messages, tools, model, tool_choice=None):
                self.arguments = (messages, tools, model, tool_choice)
                return {"message": {"role": "assistant", "content": "local"}}

            def close(self):
                pass

        client = Client()
        provider = OllamaProvider(client)
        result = provider.complete([{"role": "user", "content": "hello"}])

        self.assertIsNone(client.arguments[1])
        self.assertEqual(result.message["content"], "local")

    def test_falls_back_from_groq_429_to_gemini_and_preserves_usage(self):
        groq = FakeProvider(
            "groq",
            "groq-model",
            [
                ProviderRequestError(
                    "groq",
                    "HTTP 429",
                    retryable=True,
                    status_code=429,
                    headers={"retry-after": "30"},
                )
            ],
        )
        gemini = FakeProvider(
            "gemini",
            "gemini-model",
            [response("gemini", "gemini-model", prompt=18, completion=3)],
        )
        router, quota = self._router(groq=groq, gemini=gemini)

        result = router.chat_with_tools(
            [{"role": "user", "content": "question"}],
            [{"type": "function", "function": {"name": "tool"}}],
        )

        self.assertEqual(result["provider"], "gemini")
        self.assertEqual(result["usage"], {"prompt_tokens": 18, "completion_tokens": 3})
        self.assertEqual(len(groq.calls), 1)
        self.assertEqual(len(gemini.calls), 1)
        usage_by_provider = {
            row["provider"]: row for row in quota.usage()
        }
        self.assertGreater(
            usage_by_provider["groq"]["cooldown_seconds"],
            0,
        )

    def test_timeout_and_server_failure_fall_through_to_local(self):
        groq = FakeProvider(
            "groq",
            "groq-model",
            [
                ProviderRequestError(
                    "groq",
                    "request timed out",
                    retryable=True,
                )
            ],
        )
        gemini = FakeProvider(
            "gemini",
            "gemini-model",
            [
                ProviderRequestError(
                    "gemini",
                    "HTTP 503",
                    retryable=True,
                    status_code=503,
                )
            ],
        )
        local = FakeProvider(
            "ollama",
            "local-model",
            [response("ollama", "local-model", "local fallback")],
        )
        router, _ = self._router(groq=groq, gemini=gemini, local=local)

        result = router.chat_with_tools(
            [{"role": "user", "content": "private text"}],
            tools=None,
        )

        self.assertEqual(result["message"]["content"], "local fallback")
        self.assertEqual(len(local.calls), 1)

    def test_configured_cloud_provider_allows_startup_with_offline_ollama(self):
        gemini = FakeProvider(
            "gemini",
            "gemini-model",
            [response("gemini", "gemini-model")],
        )
        local = FakeProvider(
            "ollama",
            "local-model",
            [response("ollama", "local-model")],
        )
        router, _ = self._router(
            gemini=gemini,
            local=local,
            env={"GEMINI_API_KEY": "configured"},
        )

        self.assertTrue(router.check_connection())
        self.assertTrue(router.model_available())

    def test_missing_cloud_keys_uses_local_provider(self):
        local = FakeProvider(
            "ollama",
            "local-model",
            [response("ollama", "local-model", "local only")],
        )
        router, _ = self._router(local=local, env={})

        result = router.chat_with_tools(
            [{"role": "user", "content": "hello"}],
            tools=None,
        )

        self.assertEqual(result["provider"], "ollama")
        self.assertEqual(local.calls[0][1], None)

    def test_quota_exhaustion_skips_cloud_provider(self):
        groq = FakeProvider(
            "groq",
            "groq-model",
            [response("groq", "groq-model")],
        )
        gemini = FakeProvider(
            "gemini",
            "gemini-model",
            [response("gemini", "gemini-model")],
        )
        quota = QuotaManager(
            ":memory:",
            {("groq", "groq-model"): {"requests_per_day": 0}},
        )
        router, _ = self._router(
            groq=groq,
            gemini=gemini,
            quota=quota,
        )

        result = router.chat_with_tools(
            [{"role": "user", "content": "hello"}],
            tools=None,
        )

        self.assertEqual(result["provider"], "gemini")
        self.assertEqual(groq.calls, [])
        self.assertEqual(len(gemini.calls), 1)

    def test_groq_key_uses_configured_endpoint_and_model_without_prefix_routing(self):
        captured = {}

        def create_provider(**kwargs):
            captured.update(kwargs)
            return FakeProvider(
                "groq",
                kwargs["model"],
                [response("groq", kwargs["model"])],
            )

        with patch(
            "ai.provider_router.OpenAICompatibleProvider",
            side_effect=create_provider,
        ):
            quota = QuotaManager(":memory:", {})
            self.addCleanup(quota.close)
            router = ProviderRouter(
                copy.deepcopy(PROVIDER_SETTINGS),
                environment={"GROQ_API_KEY": "groq-test-key"},
                provider_overrides={
                    "ollama": FakeProvider(
                        "ollama",
                        "local-model",
                        [response("ollama", "local-model")],
                    )
                },
                quota_manager=quota,
            )
            self.addCleanup(router.close)

        self.assertEqual(captured["provider_id"], "groq")
        self.assertEqual(captured["base_url"], "https://api.groq.com/openai/v1")
        self.assertEqual(captured["model"], "openai/gpt-oss-20b")

    def test_xai_key_prefix_selects_xai_route(self):
        xai = FakeProvider(
            "xai",
            "xai-model",
            [response("xai", "xai-model", "xAI selected")],
        )
        quota = QuotaManager(":memory:", {})
        self.addCleanup(quota.close)
        router = ProviderRouter(
            copy.deepcopy(PROVIDER_SETTINGS),
            environment={"GROK_API_KEY": "xai-test-key"},
            provider_overrides={
                "xai": xai,
                "ollama": FakeProvider(
                    "ollama",
                    "local-model",
                    [response("ollama", "local-model")],
                ),
            },
            quota_manager=quota,
        )
        self.addCleanup(router.close)

        result = router.chat_with_tools(
            [{"role": "user", "content": "hello"}],
            tools=None,
        )

        self.assertEqual(result["provider"], "xai")
        self.assertEqual(len(xai.calls), 1)

    def test_all_provider_failures_are_reported_without_request_content(self):
        prompt = "private clipboard-like text"
        groq = FakeProvider(
            "groq",
            "groq-model",
            [
                ProviderRequestError(
                    "groq",
                    "request timed out",
                    retryable=True,
                )
            ],
        )
        gemini = FakeProvider(
            "gemini",
            "gemini-model",
            [
                ProviderRequestError(
                    "gemini",
                    "HTTP 503",
                    retryable=True,
                    status_code=503,
                )
            ],
        )
        local = FakeProvider(
            "ollama",
            "local-model",
            [
                ProviderRequestError(
                    "ollama",
                    "local model request failed",
                    retryable=True,
                )
            ],
        )
        router, _ = self._router(groq=groq, gemini=gemini, local=local)

        with self.assertRaises(ProvidersUnavailable) as raised:
            router.chat_with_tools(
                [{"role": "user", "content": prompt}],
                tools=None,
            )

        self.assertIn("All configured model providers failed", str(raised.exception))
        self.assertNotIn(prompt, str(raised.exception))

    def test_openai_compatible_response_preserves_tool_metadata(self):
        message = {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "call_1",
                    "type": "function",
                    "function": {"name": "inspect", "arguments": "{}"},
                    "extra_content": {
                        "google": {"thought_signature": "keep-this"},
                    },
                }
            ],
        }
        response_body = {
            "model": "gemini-3.5-flash-lite",
            "choices": [{"message": message}],
            "usage": {"prompt_tokens": 15, "completion_tokens": 4},
        }
        http_response = httpx.Response(
            200,
            json=response_body,
            request=httpx.Request(
                "POST",
                "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
            ),
        )
        provider = OpenAICompatibleProvider(
            provider_id="gemini",
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            api_key="test-key",
            model="gemini-3.5-flash-lite",
            timeout=10,
            max_output_tokens=256,
            temperature=0.2,
        )
        self.addCleanup(provider.close)

        with patch.object(
            provider._http,
            "post",
            return_value=http_response,
        ) as post:
            result = provider.complete(
                [{"role": "user", "content": "hello"}],
                tools=[{"type": "function", "function": {"name": "inspect"}}],
            )

        self.assertEqual(post.call_args.args[0], "chat/completions")
        self.assertEqual(result.message, message)
        self.assertEqual(
            result.message["tool_calls"][0]["extra_content"]["google"][
                "thought_signature"
            ],
            "keep-this",
        )
        self.assertEqual((result.prompt_tokens, result.completion_tokens), (15, 4))

    def test_openai_compatible_429_retains_retry_after_header(self):
        http_response = httpx.Response(
            429,
            headers={"Retry-After": "9"},
            request=httpx.Request(
                "POST",
                "https://api.groq.com/openai/v1/chat/completions",
            ),
        )
        provider = OpenAICompatibleProvider(
            provider_id="groq",
            base_url="https://api.groq.com/openai/v1",
            api_key="test-key",
            model="openai/gpt-oss-20b",
            timeout=10,
            max_output_tokens=256,
            temperature=0.2,
        )
        self.addCleanup(provider.close)

        with patch.object(provider._http, "post", return_value=http_response):
            with self.assertRaises(ProviderRequestError) as raised:
                provider.complete([{"role": "user", "content": "hello"}])

        self.assertTrue(raised.exception.retryable)
        self.assertEqual(raised.exception.status_code, 429)
        self.assertEqual(raised.exception.headers["retry-after"], "9")

    def test_openai_compatible_retries_required_http_statuses(self):
        for status_code in (400, 401, 413, 429, 500):
            provider = OpenAICompatibleProvider(
                provider_id="groq",
                base_url="https://api.groq.com/openai/v1",
                api_key="test-key",
                model="openai/gpt-oss-20b",
                timeout=10,
                max_output_tokens=256,
                temperature=0.2,
            )
            self.addCleanup(provider.close)
            http_response = httpx.Response(
                status_code,
                request=httpx.Request(
                    "POST",
                    "https://api.groq.com/openai/v1/chat/completions",
                ),
            )
            with self.subTest(status_code=status_code), patch.object(
                provider._http,
                "post",
                return_value=http_response,
            ):
                with self.assertRaises(ProviderRequestError) as raised:
                    provider.complete([{"role": "user", "content": "hello"}])
                self.assertTrue(raised.exception.retryable)

    def test_openai_compatible_bad_json_is_a_retryable_provider_failure(self):
        http_response = httpx.Response(
            200,
            content=b"not-json",
            request=httpx.Request(
                "POST",
                "https://api.groq.com/openai/v1/chat/completions",
            ),
        )
        provider = OpenAICompatibleProvider(
            provider_id="groq",
            base_url="https://api.groq.com/openai/v1",
            api_key="test-key",
            model="openai/gpt-oss-20b",
            timeout=10,
            max_output_tokens=256,
            temperature=0.2,
        )
        self.addCleanup(provider.close)

        with patch.object(provider._http, "post", return_value=http_response):
            with self.assertRaises(ProviderRequestError) as raised:
                provider.complete([{"role": "user", "content": "hello"}])

        self.assertTrue(raised.exception.retryable)
        self.assertEqual(raised.exception.reason, "invalid JSON response")


if __name__ == "__main__":
    unittest.main()
