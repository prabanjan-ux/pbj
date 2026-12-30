from dataclasses import dataclass, field
from typing import Any, Mapping, Protocol


@dataclass(frozen=True)
class ProviderResponse:
    provider: str
    model: str
    message: dict[str, Any]
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    headers: Mapping[str, str] = field(default_factory=dict)


class ModelProvider(Protocol):
    provider_id: str
    model: str

    def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | dict[str, Any] | None = None,
    ) -> ProviderResponse:
        ...

    def close(self) -> None:
        ...


class ProviderRequestError(RuntimeError):
    def __init__(
        self,
        provider: str,
        reason: str,
        *,
        retryable: bool,
        status_code: int | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        self.provider = provider
        self.reason = reason
        self.retryable = retryable
        self.status_code = status_code
        self.headers = dict(headers or {})
        super().__init__(f"{provider}: {reason}")


class QuotaExceeded(RuntimeError):
    pass


class ProvidersUnavailable(RuntimeError):
    pass
