from typing import Any

from .agents import DecisionAgent, PlannerAgent, WorkerAgent
from .agents.results import cancel_result, final_observations, finish_result
from .agents.runtime import AgentRuntime, ModelCallLimitExceeded
from .state import AgentState


class AgentLoop:
    def __init__(
        self,
        client: Any,
        model: str,
        registry: Any,
        executor: Any,
        max_iterations: int = 10,
    ):
        self.client = client
        self.model = model
        self.registry = registry
        self.executor = executor

    def run(
        self,
        state: AgentState,
        cancellation_token: Any = None,
        recent_history: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        state.set_status("running")
        runtime = AgentRuntime(self.client, state, cancellation_token)
        planner = PlannerAgent(runtime, self.registry)
        decision_agent = DecisionAgent(runtime)
        observations = []
        unresolved_failure = False
        try:
            plan = planner.plan(state.user_input, recent_history or [])
            if plan.type in {"reply", "clarify"}:
                return finish_result(state, plan.text, observations)

            task_messages = [{"role": "user", "content": state.user_input}]
            worker = WorkerAgent(
                runtime,
                self.registry,
                self.executor,
                task_messages,
            )
            steps = list(plan.steps)
            step_index = 0
            replanned = False

            while step_index < len(steps):
                if cancellation_token and cancellation_token.cancelled:
                    return cancel_result(state, observations)
                step = steps[step_index]
                result = worker.run(step.agent, step.goal, step.uses)
                observations.extend(result.observations)
                if result.success and not result.unclear:
                    step_index += 1
                    continue
                unresolved_failure = True

                assessment = {
                    "goal": step.goal,
                    "worker": step.agent,
                    "unclear": result.unclear,
                    "text": result.text,
                    "observations": result.observations,
                }
                decision = decision_agent.decide(assessment)
                if decision.decision == "ask":
                    return finish_result(state, decision.text, observations)
                if decision.decision == "done":
                    completed = bool(observations) and all(
                        item["result"].get("success") is True
                        for item in observations
                    )
                    response = (
                        decision.text
                        if completed
                        else final_observations(observations)
                        or "I could not verify completion from the tool results."
                    )
                    return finish_result(
                        state,
                        response,
                        observations,
                        success=completed,
                    )
                if decision.decision == "replan":
                    if replanned:
                        return finish_result(
                            state,
                            "I could not complete the task safely after replanning.",
                            observations,
                            success=False,
                        )
                    steps = list(decision.steps)
                    step_index = 0
                    replanned = True
                    unresolved_failure = False
                    continue
                step_index += 1

            response = final_observations(observations)
            if not response:
                response = "No tool result was produced for the requested task."
            failed = unresolved_failure
            if failed:
                response = f"Some steps could not be completed.\n{response}"
            return finish_result(
                state,
                response,
                observations,
                success=bool(observations) and not failed,
            )

        except InterruptedError:
            return cancel_result(state, observations)
        except ModelCallLimitExceeded as error:
            return finish_result(
                state,
                str(error),
                observations,
                success=False,
                status="model_call_limit",
            )
