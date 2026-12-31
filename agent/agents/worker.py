import json
from dataclasses import dataclass
from typing import Any

from .runtime import (
    MAX_ACTIONS,
    SENSITIVE_TOOLS,
    WORKER_PROVIDER_ORDER,
    AgentRuntime,
    load_prompt,
)
from .specs import WORKER_BY_NAME


@dataclass
class WorkerResult:
    agent: str
    success: bool
    unclear: bool
    text: str
    observations: list[dict[str, Any]]
    sensitive: bool


class WorkerAgent:
    def __init__(
        self,
        runtime: AgentRuntime,
        registry: Any,
        executor: Any,
        task_messages: list[dict[str, Any]],
    ):
        self.runtime = runtime
        self.registry = registry
        self.executor = executor
        self.task_messages = task_messages

    def run(
        self,
        agent_name: str,
        goal: str,
        uses: tuple[str, ...],
    ) -> WorkerResult:
        worker = WORKER_BY_NAME[agent_name]
        selected_names = list(uses or worker.tools)
        if len(selected_names) > 12 or any(
            name not in worker.tools for name in selected_names
        ):
            raise ValueError("Worker tools exceed their assigned scope.")
        definitions = self.registry.get_tools_by_names(selected_names)
        tools = [definition.to_ollama_format() for definition in definitions]
        prompt = load_prompt(worker.prompt_file)
        messages = [
            {"role": "system", "content": prompt},
            *self.task_messages,
            {"role": "user", "content": f"Step goal: {goal}"},
        ]
        message = self.runtime.call(
            messages,
            tools=tools,
            provider_order=(
                ["ollama"]
                if self.runtime.state.sensitive
                else WORKER_PROVIDER_ORDER
            ),
        )
        calls = message.get("tool_calls") or []
        if not calls:
            self.task_messages.append(
                {"role": "assistant", "content": message.get("content") or ""}
            )
            return WorkerResult(
                agent=agent_name,
                success=False,
                unclear=True,
                text=message.get("content") or "",
                observations=[],
                sensitive=False,
            )

        self.task_messages.append(message)
        observations = []
        success = True
        sensitive = False
        for call in calls:
            if self.runtime.cancellation_token and (
                self.runtime.cancellation_token.cancelled
            ):
                return WorkerResult(
                    agent_name,
                    False,
                    False,
                    "Task stopped by user.",
                    observations,
                    sensitive,
                )
            function = call.get("function", {})
            tool_name = function.get("name")
            call_id = call["id"]
            if tool_name not in selected_names:
                result = {
                    "success": False,
                    "message": "Tool is outside this worker's selected schema.",
                }
            else:
                arguments = function.get("arguments", "{}")
                if self.runtime.state.actions >= MAX_ACTIONS:
                    result = {
                        "success": False,
                        "message": f"PBJ stopped after {MAX_ACTIONS} actions.",
                    }
                else:
                    signature = self._call_signature(tool_name, arguments)
                    if signature in self.runtime.state.seen_actions:
                        result = {
                            "success": False,
                            "message": (
                                "Repeated identical tool call was not executed."
                            ),
                        }
                    else:
                        self.runtime.state.seen_actions.add(signature)
                        self.runtime.state.actions += 1
                        result = self.executor.execute(
                            tool_name,
                            arguments,
                            cancellation_token=self.runtime.cancellation_token,
                        )
                        self.runtime.state.add_executed_tool(tool_name)
                    if tool_name in SENSITIVE_TOOLS:
                        sensitive = True
                        self.runtime.state.sensitive = True
            if result.get("success") is not True:
                success = False
                self.runtime.state.add_error(
                    result.get("message", "Tool execution failed.")
                )
            observations.append({
                "tool_call_id": call_id,
                "tool_name": tool_name,
                "result": result,
            })
            self.task_messages.append({
                "role": "tool",
                "tool_call_id": call_id,
                "tool_name": tool_name,
                "content": json.dumps(result, ensure_ascii=False),
            })

        return WorkerResult(
            agent=agent_name,
            success=success,
            unclear=False,
            text="",
            observations=observations,
            sensitive=sensitive,
        )

    @staticmethod
    def _call_signature(tool_name: str, arguments: Any) -> str:
        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments)
            except json.JSONDecodeError:
                pass
        return json.dumps(
            {"tool": tool_name, "arguments": arguments},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
