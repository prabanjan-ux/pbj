import httpx

from config import (
    OLLAMA_HOST,
    OLLAMA_MODEL,
    OLLAMA_TIMEOUT,
    OLLAMA_TEMPERATURE,
)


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
        except httpx.HTTPError:
            return False

    def list_models(self):
        response = self._http.get("/api/tags", timeout=10)
        response.raise_for_status()
        return response.json().get("models", [])

    def model_available(self):
        models = self.list_models()
        return any(
            model.get("name") == self.model
            for model in models
        )

    def _chat_response(self, messages, tools=None, model=None):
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

        response = self._http.post(
            "/api/chat",
            json=payload,
            timeout=self.timeout,
        )
        response.raise_for_status()
        result = response.json()

        if not isinstance(result, dict) or not isinstance(
            result.get("message"), dict
        ):
            raise ValueError("Ollama returned an invalid chat response.")

        return result

    def chat(self, messages):
        result = self._chat_response(messages)
        return result["message"].get("content", "")

    def chat_with_tools(self, messages, tools, model=None):
        return self._chat_response(messages, tools=tools, model=model)