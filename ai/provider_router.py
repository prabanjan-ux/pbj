import json
import logging
import math
import os
from pathlib import Path
from typing import Any, Mapping

import httpx

from config import OLLAMA_MODEL, PROVIDER_SETTINGS
from config.loader import BASE_DIR

from .message_protocol import normalize_assistant_message, ollama_messages
from .model_provider import (
    ModelProvider,
    ProviderRequestError,
    ProviderResponse,
    ProvidersUnavailable,
    QuotaExceeded,
)
from .ollama_client import OllamaClient
from .openai_compatible_client import OpenAICompatibleProvider
from .quota_manager import QuotaManager

logger = logging.getLogger(__name__)


class OllamaProvider:
    provider_id = "ollama"

    def __init__(self, client: OllamaClient | None = None) -> None:
        self._client = client or OllamaClient()
        self.model = self._client.model

    def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | dict[str, Any] | None = None,
    ) -> ProviderResponse:
        try:
            response = self._client.chat_with_tools(
                ollama_messages(messages),
                tools,
                model=self.model,
                tool_choice=tool_choice,
            )
        except (httpx.HTTPError, ValueError) as error:
            raise ProviderRequestError(
                self.provider_id,
                "local model request failed",
                retryable=True,
            ) from error

        message = response.get("message")
        if not isinstance(message, dict):
            raise ProviderRequestError(
                self.provider_id,
                "invalid local model response",
                retryable=True,
            )
        return ProviderResponse(
            provider=self.provider_id,
            model=self.model,
            message=normalize_assistant_message(message),
            prompt_tokens=self._token_count(response.get("prompt_eval_count")),
            completion_tokens=self._token_count(response.get("eval_count")),
        )

    def check_connection(self) -> bool:
        return self._client.check_connection()

    def model_available(self) -> bool:
        return self._client.model_available()

    def close(self) -> None:
        self._client.close()

    @staticmethod
    def _token_count(value: Any) -> int | None:
        return value if type(value) is int and value >= 0 else None


class ProviderRouter:
    def __init__(
        self,
        provider_settings: Mapping[str, Any] | None = None,
        *,
        environment: Mapping[str, str] | None = None,
        provider_overrides: Mapping[str, ModelProvider] | None = None,
        quota_manager: QuotaManager | None = None,
        local_client: OllamaClient | None = None,
    ) -> None:
        self._settings = dict(provider_settings or PROVIDER_SETTINGS)
        self._environment = os.environ if environment is None else environment
        overrides = dict(provider_overrides or {})
        self._providers: dict[str, ModelProvider] = {}
        self._aliases: dict[str, str] = {}
        self._limits: dict[tuple[str, str], Mapping[str, Any]] = {}
        self._owns_quota_manager = quota_manager is None

        grok_settings = self._settings["grok"]
        grok_key = self._environment.get(
            grok_settings["api_key_env"],
            "",
        ).strip()
        selected_route = None
        if grok_key:
            if grok_key.startswith("gsk_"):
                selected_route = "groq"
            elif grok_key.startswith("xai-"):
                selected_route = "xai"
            else:
                raise ValueError(
                    "GROK_API_KEY must start with gsk_ or xai-."
                )
        elif self._environment.get("GROQ_API_KEY", "").strip():
            grok_key = self._environment["GROQ_API_KEY"].strip()
            selected_route = "groq"

        for route_name in ("groq", "xai"):
            if route_name != selected_route and route_name not in overrides:
                continue
            route = grok_settings[route_name]
            provider = overrides.get(route_name)
            if provider is None:
                provider = OpenAICompatibleProvider(
                    provider_id=route_name,
                    base_url=route["base_url"],
                    api_key=grok_key,
                    model=route["model"],
                    timeout=float(self._settings["timeout"]),
                    max_output_tokens=self._settings["max_output_tokens"],
                    temperature=self._settings["temperature"],
                )
            self._add_provider(route_name, provider, route_name)

        gemini_key_name = self._settings["gemini"]["api_key_env"]
        gemini_key = self._environment.get(gemini_key_name, "").strip()
        if gemini_key or "gemini" in overrides:
            gemini_config = self._settings["gemini"]
            provider = overrides.get("gemini")
            if provider is None:
                provider = OpenAICompatibleProvider(
                    provider_id="gemini",
                    base_url=gemini_config["base_url"],
                    api_key=gemini_key,
                    model=gemini_config["model"],
                    timeout=float(self._settings["timeout"]),
                    max_output_tokens=self._settings["max_output_tokens"],
                    temperature=self._settings["temperature"],
                )
            self._add_provider("gemini", provider, "gemini")

        if "ollama" in overrides:
            local_provider = overrides["ollama"]
        else:
            local_provider = OllamaProvider(local_client)
        self._add_provider("ollama", local_provider, "ollama")

        if self._owns_quota_manager:
            database = self._settings["quota"]["database"]
            database_path = Path(database)
            if not database_path.is_absolute():
                database_path = BASE_DIR / database_path
            self._quota = QuotaManager(database_path, self._limits)
        else:
            self._quota = quota_manager

        self._order = [
            alias
            for alias in self._settings["order"]
            if alias in self._aliases
        ]

    @property
    def model(self) -> str:
        for alias in self._order:
            return self._providers[self._aliases[alias]].model
        return OLLAMA_MODEL

    def chat_with_tools(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        model: str | None = None,
        tool_choice: str | dict[str, Any] | None = None,
        provider_order: list[str] | None = None,
    ) -> dict[str, Any]:
        del model
        input_estimate = self.estimate_tokens(messages, tools)
        output_estimate = int(self._settings["max_output_tokens"])
        failures: list[str] = []

        order = self._provider_aliases(provider_order)
        for alias in order:
            provider_id = self._aliases[alias]
            provider = self._providers[provider_id]
            reservation_id: int | None = None
            try:
                reservation_id = self._quota.reserve(
                    provider_id,
                    provider.model,
                    input_estimate,
                    output_estimate,
                )
                response = provider.complete(messages, tools, tool_choice)
            except QuotaExceeded:
                failures.append(f"{provider_id}: quota exhausted")
                continue
            except ProviderRequestError as error:
                if reservation_id is not None:
                    self._quota.finish(
                        reservation_id,
                        provider_id,
                        provider.model,
                        headers=error.headers,
                        retry_after=error.headers.get("retry-after"),
                    )
                if not error.retryable:
                    raise ProvidersUnavailable(
                        f"Provider {provider_id} rejected the request: "
                        f"{error.reason}."
                    ) from error
                failures.append(f"{provider_id}: {error.reason}")
                logger.warning(
                    "Provider fallback: failed_provider=%s reason=%s",
                    provider_id,
                    error.reason,
                )
                continue

            self._quota.finish(
                reservation_id,
                provider_id,
                provider.model,
                prompt_tokens=response.prompt_tokens,
                completion_tokens=response.completion_tokens,
                headers=response.headers,
            )
            usage: dict[str, int] = {}
            if response.prompt_tokens is not None:
                usage["prompt_tokens"] = response.prompt_tokens
            if response.completion_tokens is not None:
                usage["completion_tokens"] = response.completion_tokens
            return {
                "message": normalize_assistant_message(response.message),
                "provider": response.provider,
                "model": response.model,
                "usage": usage,
            }

        detail = "; ".join(failures) if failures else "no provider configured"
        raise ProvidersUnavailable(
            f"All configured model providers failed or were quota-limited: "
            f"{detail}."
        )

    def chat(self, messages: list[dict[str, Any]]) -> str:
        response = self.chat_with_tools(messages, tools=None)
        content = response["message"].get("content")
        return content if isinstance(content, str) else ""

    def _provider_aliases(self, provider_order: list[str] | None) -> list[str]:
        if provider_order is None:
            return self._order
        aliases = []
        for provider in provider_order:
            alias = provider if provider in self._aliases else next(
                (
                    candidate
                    for candidate, provider_id in self._aliases.items()
                    if provider_id == provider
                ),
                None,
            )
            if alias is not None and alias not in aliases:
                aliases.append(alias)
        return aliases

    def check_connection(self) -> bool:
        if any(alias != "ollama" for alias in self._order):
            return True
        local = self._providers[self._aliases["ollama"]]
        check = getattr(local, "check_connection", None)
        return bool(check and check())

    def model_available(self) -> bool:
        if any(alias != "ollama" for alias in self._order):
            return True
        local = self._providers[self._aliases["ollama"]]
        check = getattr(local, "model_available", None)
        return bool(check and check())

    def usage_report(self) -> str:
        rows = self._quota.usage()
        if not rows:
            return "No model requests recorded yet."
        lines = []
        for row in rows:
            lines.append(
                "{provider}/{model}: 1m {requests_per_minute_used} req, "
                "{tokens_per_minute_used} tokens; day "
                "{requests_per_day_used} req, {tokens_per_day_used} tokens; "
                "remaining configured limits: {remaining}".format(
                    provider=row["provider"],
                    model=row["model"],
                    requests_per_minute_used=row["requests_per_minute_used"],
                    tokens_per_minute_used=row["tokens_per_minute_used"],
                    requests_per_day_used=row["requests_per_day_used"],
                    tokens_per_day_used=row["tokens_per_day_used"],
                    remaining=self._remaining_summary(row),
                )
            )
            if row["cooldown_seconds"]:
                lines.append(
                    f"  cooling down for {row['cooldown_seconds']} seconds"
                )
        return "\n".join(lines)

    def close(self) -> None:
        for provider in self._providers.values():
            provider.close()
        if self._owns_quota_manager:
            self._quota.close()

    def _add_provider(
        self,
        alias: str,
        provider: ModelProvider,
        provider_id: str,
    ) -> None:
        self._providers[provider_id] = provider
        self._aliases[alias] = provider_id
        route_settings = self._route_settings(alias, provider_id)
        self._limits[(provider_id, provider.model)] = route_settings["limits"]

    def _route_settings(
        self,
        alias: str,
        provider_id: str,
    ) -> Mapping[str, Any]:
        if alias in {"groq", "xai"}:
            return self._settings["grok"][provider_id]
        return self._settings[alias]

    @staticmethod
    def estimate_tokens(
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
    ) -> int:
        request = {"messages": messages}
        if tools is not None:
            request["tools"] = tools
        encoded = json.dumps(
            request,
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        return max(1, math.ceil(len(encoded) / 3))

    @staticmethod
    def _remaining_summary(row: Mapping[str, Any]) -> str:
        remaining = []
        for dimension in (
            "requests_per_minute",
            "requests_per_day",
            "tokens_per_minute",
            "tokens_per_day",
        ):
            limit = row[f"{dimension}_limit"]
            if limit is None:
                continue
            if dimension == "requests_per_minute":
                used = row["requests_per_minute_used"]
            elif dimension == "requests_per_day":
                used = row["requests_per_day_used"]
            elif dimension == "tokens_per_minute":
                used = row["tokens_per_minute_used"]
            else:
                used = row["tokens_per_day_used"]
            remaining.append(f"{dimension}={max(0, limit - used)}")
        for name in (
            "requests_per_day_remaining",
            "tokens_per_minute_remaining",
        ):
            if row[name] is not None:
                remaining.append(f"{name}={row[name]}")
        return ", ".join(remaining) if remaining else "limits not configured"
