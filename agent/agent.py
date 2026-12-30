import logging

from ai.ollama_client import OllamaClient
from ai.model_provider import ProvidersUnavailable

from tools.cancellation import CancellationToken

from .agent_loop import AgentLoop
from .context_manager import ContextManager
from .state import AgentState

logger = logging.getLogger(__name__)


class PBJAgent:

    def __init__(
        self,
        model: str,
        registry,
        executor,
        max_iterations: int = 10,
        context_manager=None,
        client=None,
    ):

        self.model = model

        self.registry = registry

        self.executor = executor

        self.max_iterations = max_iterations

        self.client = client if client is not None else OllamaClient()
        self._owns_client = client is None

        self.context_manager = (
            context_manager or ContextManager()
        )
        self._cancellation_token = None

        self.agent_loop = AgentLoop(
            client=self.client,
            model=self.model,
            registry=self.registry,
            executor=self.executor,
            context_manager=self.context_manager,
            max_iterations=self.max_iterations
        )

    # ======================================
    # PROCESS USER REQUEST
    # ======================================

    def chat(self, user_input: str):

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

    # ======================================
    # CLEAR CONVERSATION
    # ======================================

    def clear_conversation(self):

        self.context_manager.clear_context()

    def close(self):

        if self._owns_client:
            self.client.close()

    # ======================================
    # GET CONVERSATION HISTORY
    # ======================================

    def get_conversation_history(self):

        return self.context_manager.get_messages()