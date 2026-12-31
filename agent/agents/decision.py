import json
from dataclasses import dataclass
from typing import Any

from .planner import PlannerAgent, PlanStep
from .runtime import (
    PLANNER_PROVIDER_ORDER,
    AgentRuntime,
    InvalidAgentResponse,
    load_prompt,
    parse_json_object,
)


@dataclass(frozen=True)
class Decision:
    decision: str
    text: str
    steps: tuple[PlanStep, ...]


class DecisionAgent:
    def __init__(self, runtime: AgentRuntime):
        self.runtime = runtime
        self.prompt = load_prompt("decision.txt")

    def decide(self, observation: Any) -> Decision:
        message = self.runtime.call(
            [
                {"role": "system", "content": self.prompt},
                {
                    "role": "user",
                    "content": json.dumps(observation, ensure_ascii=False),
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
            raise InvalidAgentResponse("Decision agent must not return tool calls.")
        payload = parse_json_object(message.get("content"), "Decision agent")
        decision = payload.get("decision")
        text = payload.get("text")
        raw_steps = payload.get("steps")
        if (
            decision not in {"continue", "done", "replan", "ask"}
            or not isinstance(text, str)
            or not isinstance(raw_steps, list)
        ):
            raise InvalidAgentResponse("Decision agent returned invalid fields.")
        if decision == "replan":
            steps = tuple(PlannerAgent.parse_steps(raw_steps))
        else:
            if raw_steps:
                raise InvalidAgentResponse(
                    "Only a replan decision may contain steps."
                )
            steps = ()
        if decision == "ask" and not text.strip():
            raise InvalidAgentResponse("Decision agent must provide a question.")
        return Decision(decision, text.strip(), steps)
