import copy
import json
import uuid
from typing import Any


def normalize_assistant_message(message: dict[str, Any]) -> dict[str, Any]:
    normalized = copy.deepcopy(message)
    tool_calls = normalized.get("tool_calls") or []
    if not isinstance(tool_calls, list):
        raise ValueError("Provider returned invalid tool calls.")

    call_ids = set()
    for call in tool_calls:
        if not isinstance(call, dict):
            raise ValueError("Provider returned an invalid tool call.")
        call_id = call.get("id")
        if not isinstance(call_id, str) or not call_id:
            call["id"] = f"pbj_{uuid.uuid4().hex}"
        if call["id"] in call_ids:
            raise ValueError("Provider returned duplicate tool-call ids.")
        call_ids.add(call["id"])
        function = call.get("function")
        if not isinstance(function, dict):
            raise ValueError("Provider returned an invalid tool function.")
        name = function.get("name")
        if not isinstance(name, str) or not name:
            raise ValueError("Provider returned a tool call without a name.")
        arguments = function.get("arguments")
        if arguments is None:
            function["arguments"] = "{}"
        elif isinstance(arguments, dict):
            function["arguments"] = json.dumps(
                arguments,
                ensure_ascii=False,
                separators=(",", ":"),
            )
        elif not isinstance(arguments, str):
            raise ValueError("Provider returned invalid tool arguments.")
    return normalized


def openai_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    converted = copy.deepcopy(messages)
    tool_names = {}
    for message in converted:
        if message.get("role") == "assistant":
            normalized = normalize_assistant_message(message)
            message.clear()
            message.update(normalized)
            for call in message.get("tool_calls") or []:
                tool_names[call["id"]] = call["function"]["name"]
        if message.get("role") == "tool":
            call_id = message.get("tool_call_id")
            if not isinstance(call_id, str) or not call_id:
                raise ValueError("Tool result is missing tool_call_id.")
            if call_id not in tool_names:
                raise ValueError("Tool result has no matching tool call.")
            if message.get("tool_name") not in {None, tool_names[call_id]}:
                raise ValueError("Tool result name does not match its tool call.")
            message.pop("tool_name", None)
    return converted


def ollama_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    converted = []
    tool_names = {}
    for original in messages:
        message = copy.deepcopy(original)
        if message.get("role") == "assistant":
            message = normalize_assistant_message(message)
            for call in message.get("tool_calls") or []:
                try:
                    arguments = json.loads(call["function"]["arguments"])
                except json.JSONDecodeError as error:
                    raise ValueError(
                        "Cannot convert invalid tool-call JSON for Ollama."
                    ) from error
                if not isinstance(arguments, dict):
                    raise ValueError(
                        "Ollama tool-call arguments must be a JSON object."
                    )
                call["function"]["arguments"] = arguments
                tool_names[call["id"]] = call["function"]["name"]
            message = {
                key: value
                for key, value in message.items()
                if key in {"role", "content", "tool_calls"}
            }
        elif message.get("role") == "tool":
            call_id = message.pop("tool_call_id", None)
            if not isinstance(call_id, str) or call_id not in tool_names:
                raise ValueError("Tool result has no matching tool call.")
            if message.get("tool_name") not in {None, tool_names[call_id]}:
                raise ValueError("Tool result name does not match its tool call.")
            message["tool_name"] = tool_names[call_id]
            message = {
                key: value
                for key, value in message.items()
                if key in {"role", "content", "tool_name"}
            }
        converted.append(message)
    return converted
