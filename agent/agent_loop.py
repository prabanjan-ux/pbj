from .state import AgentState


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

            # ----------------------------------
            # STEP 1: SEND REQUEST TO OLLAMA
            # ----------------------------------

            response = self.client.chat_with_tools(
                messages=self.context_manager.get_messages(),
                tools=self.registry.get_ollama_tools(),
                model=self.model,
            )

            message = response["message"]

            # ----------------------------------
            # STEP 2: CHECK FOR TOOL CALLS
            # ----------------------------------

            tool_calls = message.get("tool_calls") or []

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

                result = self.executor.execute(
                    tool_name,
                    arguments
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