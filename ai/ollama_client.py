import logging
import time

import httpx

from config import (
    OLLAMA_HOST,
    OLLAMA_MODEL,
    OLLAMA_TIMEOUT,
    OLLAMA_TEMPERATURE,
)

logger = logging.getLogger(__name__)


class OllamaClient:
    def __init__(self):
        self.host = OLLAMA_HOST.rstrip("/")
        self.model = OLLAMA_MODEL
        self.timeout = OLLAMA_TIMEOUT
        self._http = httpx.Client(
            base_url=self.host,
            timeout=self.timeout,
        )

    def close(self):
        self._http.close()

    def check_connection(self):
        try:
            response = self._http.get("/api/tags", timeout=10)
            response.raise_for_status()
            return True
        except httpx.HTTPError as error:
            logger.warning(
                "Ollama connection check failed: error_type=%s",
                type(error).__name__,
            )
            return False

    def list_models(self):
        try:
            response = self._http.get("/api/tags", timeout=10)
            response.raise_for_status()
            return response.json().get("models", [])
        except httpx.HTTPError as error:
            logger.error(
                "Ollama model-list request failed: error_type=%s",
                type(error).__name__,
            )
            raise

    def model_available(self):
        models = self.list_models()
        return any(
            model.get("name") == self.model
            for model in models
        )

    def _chat_response(self, messages, tools=None, model=None, tool_choice=None):
        payload = {
            "model": model or self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": OLLAMA_TEMPERATURE,
                "num_ctx": 4096,
                "num_predict": 512,
            },
        }

        if tools is not None:
            payload["tools"] = tools

        if tool_choice is not None:
            payload["tool_choice"] = tool_choice

        request_started = time.perf_counter()
        try:
            response = self._http.post(
                "/api/chat",
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
        except httpx.HTTPError as error:
            logger.error(
                "Ollama chat request failed: model=%s error_type=%s duration_ms=%.1f",
                payload["model"],
                type(error).__name__,
                (time.perf_counter() - request_started) * 1000,
            )
            raise

        try:
            result = response.json()
        except ValueError as error:
            logger.error(
                "Ollama returned invalid JSON: error_type=%s",
                type(error).__name__,
            )
            raise

        if not isinstance(result, dict) or not isinstance(
            result.get("message"), dict
        ):
            logger.error("Ollama returned an invalid chat response shape")
            raise ValueError("Ollama returned an invalid chat response.")

        logger.debug(
            "Ollama chat completed: model=%s duration_ms=%.1f",
            payload["model"],
            (time.perf_counter() - request_started) * 1000,
        )
        return result

    def chat(self, messages):
        result = self._chat_response(messages)
        return result["message"].get("content", "")

    def chat_with_tools(self, messages, tools, model=None, tool_choice=None):
        return self._chat_response(
            messages,
            tools=tools,
            model=model,
            tool_choice=tool_choice,
        )