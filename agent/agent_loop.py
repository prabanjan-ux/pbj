import logging
import re
import time

from .state import AgentState

logger = logging.getLogger(__name__)


class AgentLoop:

    def __init__(
        self,
        client,
        model: str,
        registry,
        executor,
        context_manager,
        max_iterations: int = 10
    ):

        self.client = client

        self.model = model

        self.registry = registry

        self.executor = executor

        self.context_manager = context_manager

        self.max_iterations = max_iterations

    # ======================================
    # MAIN AGENT LOOP
    # ======================================

    def run(self, state: AgentState):

        state.set_status("running")

        # Add user request to conversation

        self.context_manager.add_user_message(
            state.user_input
        )

        while state.can_continue():

            state.increment_iteration()
            logger.debug(
                "Agent iteration started: iteration=%d",
                state.iteration,
            )

            # ----------------------------------
            # STEP 1: SEND REQUEST TO OLLAMA
            # ----------------------------------

            tool_choice = None
            fallback_tool_name = None
            application = None
            if state.iteration == 1:
                application = self._extract_application_close_name(
                    state.user_input
                )
                if application:
                    fallback_tool_name = "close_application"
                elif self._is_application_launch_request(state.user_input):
                    application = self._extract_application_name(
                        state.user_input
                    )
                    if application:
                        fallback_tool_name = "open_application"

            if fallback_tool_name:
                tool_choice = {
                    "type": "function",
                    "function": {"name": fallback_tool_name},
                }

            request_started = time.perf_counter()
            response = self.client.chat_with_tools(
                messages=self.context_manager.get_messages(),
                tools=self.registry.get_ollama_tools(),
                model=self.model,
                tool_choice=tool_choice,
            )
            logger.debug(
                "Ollama agent request completed: iteration=%d duration_ms=%.1f",
                state.iteration,
                (time.perf_counter() - request_started) * 1000,
            )

            message = response["message"]

            # ----------------------------------
            # STEP 2: CHECK FOR TOOL CALLS
            # ----------------------------------

            tool_calls = message.get("tool_calls") or []
            if not tool_calls and fallback_tool_name and application:
                tool_calls = [
                    {
                        "id": f"pbj-{fallback_tool_name}",
                        "function": {
                            "name": fallback_tool_name,
                            "arguments": {"application": application},
                        },
                    }
                ]
                message = {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": tool_calls,
                }

            # Preserve the complete assistant message,
            # including tool calls, in conversation history.

            self.context_manager.add_assistant_message(
                message
            )

            # ----------------------------------
            # STEP 3: NO TOOL CALLS
            # ----------------------------------

            if not tool_calls:

                final_response = message.get("content") or ""

                state.set_final_response(
                    final_response
                )

                return {

                    "success": True,

                    "response": final_response,

                    "iterations": state.iteration,

                    "executed_tools": state.executed_tools,

                    "state": state
                }

            # ----------------------------------
            # STEP 4: EXECUTE TOOL CALLS
            # ----------------------------------

            for tool_call in tool_calls:

                function = tool_call.get("function", {})

                tool_name = function.get("name")
                if not isinstance(tool_name, str) or not tool_name:
                    tool_name = "unknown"

                arguments = function.get("arguments") or {}

                # Execute selected tool

                tool_started = time.perf_counter()
                result = self.executor.execute(
                    tool_name,
                    arguments
                )
                safe_tool_name = (
                    tool_name if self.registry.exists(tool_name) else "unknown"
                )
                logger.info(
                    "Tool execution completed: tool=%s success=%s duration_ms=%.1f",
                    safe_tool_name,
                    bool(result.get("success")),
                    (time.perf_counter() - tool_started) * 1000,
                )

                # Track execution

                state.add_executed_tool(
                    tool_name
                )

                # Record errors

                if not result.get("success"):

                    state.add_error(
                        result.get("error", "Tool execution failed.")
                    )

                # ----------------------------------
                # STEP 5: RETURN TOOL RESULT
                # ----------------------------------

                self.context_manager.add_tool_result(
                    tool_name,
                    result
                )

            # Loop repeats and sends tool results
            # back to Ollama.

        # --------------------------------------
        # STEP 6: MAX ITERATIONS REACHED
        # --------------------------------------

        state.set_status("iteration_limit")

        return {

            "success": False,

            "response": (
                "I reached my execution limit before "
                "completing your request."
            ),

            "iterations": state.iteration,

            "executed_tools": state.executed_tools,

            "state": state

        }

    @staticmethod
    def _is_application_launch_request(user_input):
        normalized_input = user_input.casefold()
        if re.search(
            r"\b(website|web\s*page|webpage|url|link)\b|"
            r"\bin (the |a )?browser\b",
            normalized_input,
        ):
            return False

        return (
            re.search(r"\b(open|launch|start|run)\b", normalized_input)
            is not None
        )

    @staticmethod
    def _extract_application_name(user_input):
        match = re.search(
            r"\b(open|launch|start|run)\s+(?:the\s+)?(.+)$",
            user_input.strip(),
            re.IGNORECASE,
        )
        if not match:
            return None

        application = re.sub(r"[.!?,;:]+$", "", match.group(2)).strip()
        application = re.sub(
            r"\s+(?:(?:desktop)\s+)?(?:app|application)$",
            "",
            application,
            flags=re.IGNORECASE,
        ).strip()
        application = re.sub(
            r"\s+please$",
            "",
            application,
            flags=re.IGNORECASE,
        ).strip()
        return application or None

    @staticmethod
    def _extract_application_close_name(user_input):
        normalized_input = user_input.casefold()
        if re.search(r"\b(tab|window|website|web\s*page|webpage|url|link)\b", normalized_input):
            return None

        match = re.search(
            r"\b(close|quit|exit|terminate|shut\s+down)\s+"
            r"(?:the\s+)?(.+)$",
            user_input.strip(),
            re.IGNORECASE,
        )
        if not match:
            return None

        application = re.sub(r"[.!?,;:]+$", "", match.group(2)).strip()
        application = re.sub(
            r"\s+(?:(?:desktop)\s+)?(?:app|application|browser)$",
            "",
            application,
            flags=re.IGNORECASE,
        ).strip()
        application = re.sub(
            r"\s+please$",
            "",
            application,
            flags=re.IGNORECASE,
        ).strip()
        return application or None