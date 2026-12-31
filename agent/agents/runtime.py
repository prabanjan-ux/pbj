import json
import logging
from pathlib import Path
from typing import Any

from ai.message_protocol import normalize_assistant_message
from config import PROVIDER_SETTINGS


logger = logging.getLogger(__name__)


PROMPT_ROOT = Path(__file__).resolve().parents[2] / "ai" / "prompts" / "agents"
MAX_MODEL_CALLS = 6
MAX_ACTIONS = 10
PLANNER_PROVIDER_ORDER = list(PROVIDER_SETTINGS["planner_order"])
WORKER_PROVIDER_ORDER = list(PROVIDER_SETTINGS["worker_order"])
SENSITIVE_TOOLS = frozenset({
    "read_clipboard",
    "copy_to_clipboard",
    "read_file",
    "take_screenshot",
    "get_all_windows",
    "get_active_window",
    "switch_window",
    "minimize_window",
    "maximize_window",
    "restore_window",
    "minimize_active_window",
    "close_application_by_title",
    "is_application_running",
    "list_processes",
    "find_processes",
    "search_process",
    "get_process_details",
    "list_directory",
    "get_file_info",
    "search_files",
    "locate_item",
    "get_folder_size",
    "find_empty_folders",
    "find_large_files",
    "find_old_files",
    "find_duplicates",
    "open_file",
    "open_file_with",
    "open_folder",
    "reveal_item",
})


class ModelCallLimitExceeded(RuntimeError):
    pass


class InvalidAgentResponse(ValueError):
    pass


class AgentRuntime:
    def __init__(self, client: Any, state: Any, cancellation_token: Any):
        self.client = client
        self.state = state
        self.cancellation_token = cancellation_token

    def call(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        provider_order: list[str],
    ) -> dict[str, Any]:
        if self.cancellation_token and self.cancellation_token.cancelled:
            raise InterruptedError("Task stopped by user.")
        if self.state.model_calls >= MAX_MODEL_CALLS:
            raise ModelCallLimitExceeded(
                f"PBJ stopped after {MAX_MODEL_CALLS} model calls."
            )
        self.state.model_calls += 1
        self.state.iteration = self.state.model_calls
        response = self.client.chat_with_tools(
            messages,
            tools,
            provider_order=provider_order,
        )
        message = response.get("message") if isinstance(response, dict) else None
        if not isinstance(message, dict):
            raise InvalidAgentResponse("Provider returned an invalid message.")
        return normalize_assistant_message(message)


def load_prompt(name: str) -> str:
    path = PROMPT_ROOT / name
    with path.open("r", encoding="utf-8") as file:
        return file.read().strip()


def parse_json_object(text: Any, agent_name: str) -> dict[str, Any]:
    if not isinstance(text, str) or not text.strip():
        raise InvalidAgentResponse(f"{agent_name} returned empty JSON.")
    content = text.strip()
    if content.startswith("```"):
        content = content.strip("`").strip()
        if content.startswith("json"):
            content = content[4:].strip()
    try:
        result = json.loads(content)
    except json.JSONDecodeError as error:
        start = content.find("{")
        if start >= 0:
            try:
                result, _ = json.JSONDecoder().raw_decode(content[start:])
            except json.JSONDecodeError:
                result = None
        else:
            result = None
        if not isinstance(result, dict):
            logger.warning(
                "%s returned invalid JSON: %r",
                agent_name,
                content[:1000],
            )
            raise InvalidAgentResponse(
                f"{agent_name} returned invalid JSON."
            ) from error
    if not isinstance(result, dict):
        raise InvalidAgentResponse(
            f"{agent_name} response must be a JSON object."
        )
    return result
