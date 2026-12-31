import json
import tempfile
from pathlib import Path

from agent.agents.specs import WORKER_BY_TOOL
from ai.chat_engine import ChatEngine
from config import OLLAMA_MODEL
from tools.acting_lock import ActingLock


class ScriptedAgentClient:
    model = OLLAMA_MODEL

    def __init__(
        self,
        tool_calls=None,
        reply=None,
        plan=None,
        model_responses=None,
    ):
        self.tool_calls = list(tool_calls or [])
        self.reply = reply
        self.plan = plan
        self.model_responses = list(model_responses or [])
        self.plan_used = False
        self.calls = []
        self.closed = False

    def chat_with_tools(
        self,
        messages,
        tools,
        model=None,
        tool_choice=None,
        provider_order=None,
    ):
        self.calls.append({
            "messages": messages,
            "tools": tools,
            "model": model,
            "tool_choice": tool_choice,
            "provider_order": provider_order,
        })
        if tools is None:
            if self.plan is not None and not self.plan_used:
                content = self.plan
                self.plan_used = True
            elif self.model_responses:
                content = self.model_responses.pop(0)
            elif self.tool_calls:
                first = self.tool_calls[0]
                content = {
                    "type": "plan",
                    "text": "",
                    "steps": [{
                        "agent": first.get("agent")
                        or WORKER_BY_TOOL[first["tool_name"]],
                        "goal": first.get("goal", "Perform the requested action."),
                        "uses": [call["tool_name"] for call in self.tool_calls],
                    }],
                }
            else:
                content = {
                    "type": "reply",
                    "text": self.reply or "I can help with that.",
                    "steps": [],
                }
            if isinstance(content, dict):
                content = json.dumps(content)
            return {"message": {"role": "assistant", "content": content}}

        available = {
            entry["function"]["name"]
            for entry in tools
        }
        selected = [
            call for call in self.tool_calls
            if call["tool_name"] in available
        ]
        return {
            "message": {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": call.get("id", f"call_{index}"),
                        "type": "function",
                        "function": {
                            "name": call["tool_name"],
                            "arguments": json.dumps(call.get("arguments", {})),
                        },
                    }
                    for index, call in enumerate(selected, start=1)
                ],
            }
        }

    def close(self):
        self.closed = True


class TestChatEngine(ChatEngine):
    def __init__(self, client):
        self._lock_directory = tempfile.TemporaryDirectory()
        lock_path = Path(self._lock_directory.name) / "acting.lock"
        super().__init__(client=client, acting_lock=ActingLock(lock_path))

    def close(self):
        try:
            super().close()
        finally:
            self._lock_directory.cleanup()
