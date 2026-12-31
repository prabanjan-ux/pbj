import logging

from ai.model_provider import ProvidersUnavailable
from ai.provider_router import ProviderRouter

from tools.cancellation import CancellationToken

from .agent_loop import AgentLoop
from .state import AgentState

logger = logging.getLogger(__name__)


class PBJAgent:

    def __init__(
        self,
        model: str,
        registry,
        executor,
        max_iterations: int = 10,
        client=None,
    ):

        self.model = model

        self.registry = registry

        self.executor = executor

        self.max_iterations = max_iterations

        self.client = client if client is not None else ProviderRouter()
        self._owns_client = client is None
        self._cancellation_token = None

        self.agent_loop = AgentLoop(
            client=self.client,
            model=self.model,
            registry=self.registry,
            executor=self.executor,
            max_iterations=self.max_iterations,
        )

    # ======================================
    # PROCESS USER REQUEST
    # ======================================

    def chat(
        self,
        user_input: str,
        recent_history: list[dict] | None = None,
    ):

        if not isinstance(user_input, str) or not user_input.strip():

            return {
                "success": False,
                "error": "User input cannot be empty."
            }

        state = AgentState(
            user_input=user_input,
            max_iterations=self.max_iterations
        )
        cancellation_token = CancellationToken()
        self._cancellation_token = cancellation_token

        try:

            with self.executor.action_session():
                return self.agent_loop.run(
                    state,
                    cancellation_token=cancellation_token,
                    recent_history=recent_history,
                )

        except KeyboardInterrupt:

            cancellation_token.cancel()
            state.set_status("cancelled")
            return {
                "success": False,
                "cancelled": True,
                "response": "Task stopped by user.",
                "iterations": state.iteration,
                "executed_tools": state.executed_tools,
                "state": state,
            }

        except ProvidersUnavailable as error:

            state.add_error(str(error))
            state.set_status("failed")
            return {
                "success": False,
                "provider_unavailable": True,
                "error": str(error),
                "state": state,
            }

        except Exception as error:

            state.add_error(str(error))
            state.set_status("failed")
            logger.error(
                "Agent run failed: error_type=%s",
                type(error).__name__,
            )

            return {
                "success": False,
                "error": str(error),
                "state": state
            }

        finally:

            self._cancellation_token = None

    def stop(self):
        if self._cancellation_token is None:
            return False
        self._cancellation_token.cancel()
        return True

    def close(self):

        if self._owns_client:
            self.client.close()
