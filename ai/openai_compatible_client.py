import logging
from typing import Any

import httpx

from .message_protocol import openai_messages
from .model_provider import ProviderRequestError, ProviderResponse

logger = logging.getLogger(__name__)


class OpenAICompatibleProvider:
    def __init__(
        self,
        provider_id: str,
        base_url: str,
        api_key: str,
        model: str,
        timeout: float,
        max_output_tokens: int,
        temperature: float,
    ) -> None:
        self.provider_id = provider_id
        self.model = model
        self.max_output_tokens = max_output_tokens
        self.temperature = temperature
        self._http = httpx.Client(
            base_url=f"{base_url.rstrip('/')}/",
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=timeout,
        )

    def close(self) -> None:
        self._http.close()

    def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | dict[str, Any] | None = None,
    ) -> ProviderResponse:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": openai_messages(messages),
            "temperature": self.temperature,
            "max_tokens": self.max_output_tokens,
        }
        if tools is not None:
            payload["tools"] = tools
        if tool_choice is not None:
            payload["tool_choice"] = tool_choice

        try:
            response = self._http.post("chat/completions", json=payload)
            response.raise_for_status()
            body = response.json()
        except httpx.HTTPStatusError as error:
            status_code = error.response.status_code
            retryable = (
                status_code in {400, 401, 408, 413, 429}
                or status_code >= 500
            )
            logger.warning(
                "Provider request failed: provider=%s model=%s status=%d",
                self.provider_id,
                self.model,
                status_code,
            )
            raise ProviderRequestError(
                self.provider_id,
                f"HTTP {status_code}",
                retryable=retryable,
                status_code=status_code,
                headers=error.response.headers,
            ) from error
        except httpx.TimeoutException as error:
            logger.warning(
                "Provider request timed out: provider=%s model=%s",
                self.provider_id,
                self.model,
            )
            raise ProviderRequestError(
                self.provider_id,
                "request timed out",
                retryable=True,
            ) from error
        except httpx.TransportError as error:
            logger.warning(
                "Provider transport failed: provider=%s model=%s error_type=%s",
                self.provider_id,
                self.model,
                type(error).__name__,
            )
            raise ProviderRequestError(
                self.provider_id,
                "transport failure",
                retryable=True,
            ) from error
        except ValueError as error:
            raise ProviderRequestError(
                self.provider_id,
                "invalid JSON response",
                retryable=True,
            ) from error

        try:
            choices = body["choices"]
            message = choices[0]["message"]
            if not isinstance(message, dict):
                raise TypeError
            usage = body.get("usage") or {}
            prompt_tokens = self._token_count(usage.get("prompt_tokens"))
            completion_tokens = self._token_count(
                usage.get("completion_tokens")
            )
        except (IndexError, KeyError, TypeError, AttributeError) as error:
            raise ProviderRequestError(
                self.provider_id,
                "invalid completion response shape",
                retryable=True,
            ) from error

        return ProviderResponse(
            provider=self.provider_id,
            model=str(body.get("model") or self.model),
            message=message,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            headers=dict(response.headers),
        )

    @staticmethod
    def _token_count(value: Any) -> int | None:
        if type(value) is int and value >= 0:
            return value
        return None
