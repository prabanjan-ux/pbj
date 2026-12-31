import json
import re
from dataclasses import dataclass
from typing import Any

from .runtime import (
    PLANNER_PROVIDER_ORDER,
    AgentRuntime,
    InvalidAgentResponse,
    load_prompt,
    parse_json_object,
)
from .specs import WORKER_BY_NAME, WORKERS


@dataclass(frozen=True)
class PlanStep:
    agent: str
    goal: str
    uses: tuple[str, ...]


@dataclass(frozen=True)
class Plan:
    type: str
    text: str
    steps: tuple[PlanStep, ...]


class PlannerAgent:
    def __init__(self, runtime: AgentRuntime, registry: Any):
        self.runtime = runtime
        self.registry = registry
        self.prompt = load_prompt("planner.txt").replace(
            "{worker_descriptions}",
            self._worker_descriptions(),
        )

    def plan(
        self,
        request: str,
        recent_history: list[dict[str, Any]],
        *,
        private_context: Any = None,
    ) -> Plan:
        desktop_file = self._desktop_text_file_plan(request)
        if desktop_file is not None:
            return desktop_file
        content = {
            "request": request,
            "recent_conversation": recent_history[-8:],
        }
        if private_context is not None:
            content["previous_step_observation"] = private_context
        message = self.runtime.call(
            [
                {"role": "system", "content": self.prompt},
                {
                    "role": "user",
                    "content": json.dumps(content, ensure_ascii=False),
                },
            ],
            tools=None,
            provider_order=(
                ["ollama"]
                if self.runtime.state.sensitive
                else PLANNER_PROVIDER_ORDER
            ),
        )
        if message.get("tool_calls"):
            raise InvalidAgentResponse("Planner must not return tool calls.")
        return self.parse_plan(message.get("content"))

    @staticmethod
    def parse_plan(content: Any) -> Plan:
        payload = parse_json_object(content, "Planner")
        plan_type = payload.get("type")
        text = payload.get("text")
        raw_steps = payload.get("steps")
        if plan_type not in {"reply", "clarify", "plan"}:
            raise InvalidAgentResponse("Planner returned an unknown plan type.")
        if not isinstance(text, str) or not isinstance(raw_steps, list):
            raise InvalidAgentResponse("Planner response has invalid fields.")
        if plan_type in {"reply", "clarify"}:
            if raw_steps or not text.strip():
                raise InvalidAgentResponse(
                    "Planner reply or clarification must have text and no steps."
                )
            return Plan(plan_type, text.strip(), ())
        if text.strip() or not raw_steps:
            raise InvalidAgentResponse(
                "Planner plans must contain steps and no reply text."
            )
        return Plan("plan", "", tuple(PlannerAgent.parse_steps(raw_steps)))

    @staticmethod
    def parse_steps(raw_steps: list[Any]) -> list[PlanStep]:
        if not 1 <= len(raw_steps) <= 10:
            raise InvalidAgentResponse("Planner step count must be between 1 and 10.")
        steps = []
        for raw_step in raw_steps:
            if not isinstance(raw_step, dict):
                raise InvalidAgentResponse("Planner returned an invalid step.")
            agent = raw_step.get("agent")
            goal = raw_step.get("goal")
            uses = raw_step.get("uses", [])
            if (
                not isinstance(agent, str)
                or agent not in WORKER_BY_NAME
                or not isinstance(goal, str)
                or not goal.strip()
                or not isinstance(uses, list)
                or len(uses) > 12
                or any(not isinstance(tool, str) for tool in uses)
            ):
                raise InvalidAgentResponse("Planner returned an invalid step.")
            worker = WORKER_BY_NAME[agent]
            if len(set(uses)) != len(uses) or any(
                tool not in worker.tools for tool in uses
            ):
                raise InvalidAgentResponse(
                    "Planner selected a tool outside the assigned worker."
                )
            steps.append(PlanStep(agent, goal.strip(), tuple(uses)))
        return steps

    @staticmethod
    def _desktop_text_file_plan(request: str) -> Plan | None:
        if not isinstance(request, str):
                return None
        match = re.search(
                r"\b(?:create|make)\b.*?\b(?:text\s+)?file\b"
                r".*?\b(?:named|called)\s+([A-Za-z0-Z][A-Za-z0-Z0-9._-]*\.txt)\b"
                r".*?\b(?:on|in)\b.*?\bdesktop\b",
                request,
                re.IGNORECASE,
        )
        if match is None:
                match = re.search(
                    r"\b(?:create|make)\b.*?\b(?:text\s+)?file\b"
                    r"\s+([A-Za-z0-9][A-Za-z0-9._-]*\.txt)\b"
                    r".*?\b(?:on|in)\b.*?\bdesktop\b",
                    request,
                    re.IGNORECASE,
                )
        if match is None:
                return None
        filename = match.group(1)
        if filename in {".", ".."} or "/" in filename or "\\" in filename:
                return None
        return Plan(
                "plan",
                "",
                (
                    PlanStep(
                        "file_changes",
                        f"Create an empty text file named {filename} on the user's Desktop.",
                        ("create_file",),
                    ),
                ),
        )

    def _worker_descriptions(self) -> str:
        for worker in WORKERS:
            missing = [
                name
                for name in worker.tools
                if self.registry.get_definition(name) is None
            ]
            if missing:
                raise ValueError(
                    f"Worker tools are not registered: {', '.join(missing)}"
                )
        return "\n".join(
            f"- {worker.name}: {worker.description}" for worker in WORKERS
        )
