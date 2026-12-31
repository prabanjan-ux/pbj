import json
import logging
import time

import httpx

from config import (
    OLLAMA_HOST,
    OLLAMA_MODEL,
    OLLAMA_NUM_CTX,
    OLLAMA_TIMEOUT,
    OLLAMA_TEMPERATURE,
)

logger = logging.getLogger(__name__)

MAX_RETRIES = 2
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
RETRY_BACKOFF_SECONDS = 0.5
MAX_RETRY_AFTER_SECONDS = 5.0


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

    @staticmethod
    def _retry_delay(error, retry_number):
        response = getattr(error, "response", None)
        retry_after = response.headers.get("retry-after") if response else None
        if retry_after is not None:
            try:
                delay = float(retry_after)
                if 0 <= delay < float("inf"):
                    return min(delay, MAX_RETRY_AFTER_SECONDS)
            except ValueError:
                pass
        return min(
            RETRY_BACKOFF_SECONDS * (2 ** (retry_number - 1)),
            MAX_RETRY_AFTER_SECONDS,
        )

    @staticmethod
    def _is_retryable(error):
        if isinstance(error, httpx.TransportError):
            return True
        return (
            isinstance(error, httpx.HTTPStatusError)
            and error.response.status_code in RETRYABLE_STATUS_CODES
        )

    @staticmethod
    def _append_tool_calls(tool_calls, accumulated):
        for position, tool_call in enumerate(tool_calls):
            if not isinstance(tool_call, dict):
                raise ValueError("Ollama returned an invalid tool call.")
            index = tool_call.get("index", position)
            if type(index) is not int or index < 0:
                raise ValueError("Ollama returned an invalid tool call index.")
            call = accumulated.setdefault(
                index,
                {
                    "id": None,
                    "type": "function",
                    "function": {"name": None, "arguments": {}},
                    "_arguments_text": "",
                },
            )
            call_id = tool_call.get("id")
            if call_id:
                call["id"] = call_id
            if tool_call.get("type"):
                call["type"] = tool_call["type"]

            function = tool_call.get("function")
            if not isinstance(function, dict):
                raise ValueError("Ollama returned an invalid tool function.")
            if function.get("name"):
                call["function"]["name"] = function["name"]
            arguments = function.get("arguments")
            if isinstance(arguments, dict):
                call["function"]["arguments"].update(arguments)
            elif isinstance(arguments, str):
                call["_arguments_text"] += arguments
            elif arguments is not None:
                raise ValueError("Ollama returned invalid tool arguments.")

    @classmethod
    def _read_chat_stream(cls, response):
        accumulated_message = {"role": "assistant", "content": ""}
        accumulated_tool_calls = {}
        result = {}
        received_chunk = False
        completed = False

        for line in response.iter_lines():
            if not line:
                continue
            try:
                chunk = json.loads(line)
            except (TypeError, ValueError) as error:
                raise ValueError("Ollama returned invalid streaming JSON.") from error
            if not isinstance(chunk, dict):
                raise ValueError("Ollama returned an invalid streaming response.")

            received_chunk = True
            result.update({key: value for key, value in chunk.items() if key != "message"})
            message = chunk.get("message", {})
            if not isinstance(message, dict):
                raise ValueError("Ollama returned an invalid chat response shape.")
            if isinstance(message.get("role"), str):
                accumulated_message["role"] = message["role"]
            content = message.get("content", "")
            if not isinstance(content, str):
                raise ValueError("Ollama returned invalid message content.")
            accumulated_message["content"] += content

            tool_calls = message.get("tool_calls") or []
            if not isinstance(tool_calls, list):
                raise ValueError("Ollama returned invalid tool calls.")
            cls._append_tool_calls(tool_calls, accumulated_tool_calls)

            if chunk.get("done") is True:
                completed = True

        if not received_chunk or not completed:
            raise ValueError("Ollama returned an incomplete chat stream.")

        if accumulated_tool_calls:
            calls = []
            for index in sorted(accumulated_tool_calls):
                call = accumulated_tool_calls[index]
                arguments_text = call.pop("_arguments_text")
                if arguments_text:
                    try:
                        arguments = json.loads(arguments_text)
                    except ValueError as error:
                        raise ValueError(
                            "Ollama returned invalid tool arguments."
                        ) from error
                    if not isinstance(arguments, dict):
                        raise ValueError(
                            "Ollama returned invalid tool arguments."
                        )
                    call["function"]["arguments"].update(arguments)
                if (
                    not isinstance(call["function"]["name"], str)
                    or not call["function"]["name"]
                ):
                    raise ValueError("Ollama returned a tool call without a name.")
                calls.append(call)
            accumulated_message["tool_calls"] = calls

        result["message"] = accumulated_message
        return result

    def _chat_response(self, messages, tools=None, model=None, tool_choice=None):
        payload = {
            "model": model or self.model,
            "messages": messages,
            "stream": True,
            "options": {
                "temperature": OLLAMA_TEMPERATURE,
                "num_ctx": OLLAMA_NUM_CTX,
                "num_predict": 512,
            },
        }

        if tools is not None:
            payload["tools"] = tools

        if tool_choice is not None:
            payload["tool_choice"] = tool_choice

        request_started = time.perf_counter()
        for attempt in range(MAX_RETRIES + 1):
            try:
                with self._http.stream(
                    "POST",
                    "/api/chat",
                    json=payload,
                    timeout=self.timeout,
                ) as response:
                    response.raise_for_status()
                    result = self._read_chat_stream(response)
                break
            except httpx.HTTPError as error:
                if attempt < MAX_RETRIES and self._is_retryable(error):
                    delay = self._retry_delay(error, attempt + 1)
                    logger.warning(
                        "Retrying Ollama chat: model=%s attempt=%d error_type=%s delay_seconds=%.1f",
                        payload["model"],
                        attempt + 1,
                        type(error).__name__,
                        delay,
                    )
                    time.sleep(delay)
                    continue
                logger.error(
                    "Ollama chat request failed: model=%s error_type=%s duration_ms=%.1f",
                    payload["model"],
                    type(error).__name__,
                    (time.perf_counter() - request_started) * 1000,
                )
                raise
            except ValueError as error:
                logger.error(
                    "Ollama returned an invalid chat stream: error_type=%s",
                    type(error).__name__,
                )
                raise

        logger.debug(
            "Ollama chat completed: model=%s duration_ms=%.1f",
            payload["model"],
            (time.perf_counter() - request_started) * 1000,
        )
        return result

    def chat(self, messages):
        result = self._chat_response(messages)
        return result["message"].get("content", "")

    def chat_with_tools(self, messages, tools=None, model=None, tool_choice=None):
        return self._chat_response(
            messages,
            tools=tools,
            model=model,
            tool_choice=tool_choice,
        )