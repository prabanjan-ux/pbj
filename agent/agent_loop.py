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
            fallback_tool_arguments = None
            user_confirmed = False
            keyboard_tool = None
            mouse_tool = None
            screenshot_tool = None
            window_tool = None
            files_tool = None
            browser_tool = None
            if state.iteration == 1:
                screenshot_tool = self._extract_screenshot_tool(
                    state.user_input
                )
                if screenshot_tool:
                    fallback_tool_name, fallback_tool_arguments = screenshot_tool
                    user_confirmed = True
                else:
                    mouse_tool = self._extract_mouse_tool(state.user_input)
                    if mouse_tool:
                        fallback_tool_name, fallback_tool_arguments = mouse_tool
                        user_confirmed = fallback_tool_name in {
                            "click_mouse",
                            "right_click",
                            "drag_mouse",
                        }
                    else:
                        keyboard_tool = self._extract_keyboard_tool(
                            state.user_input
                        )
                        if keyboard_tool:
                            fallback_tool_name, fallback_tool_arguments = keyboard_tool
                            user_confirmed = fallback_tool_name == "type_text"
                        else:
                            clipboard_tool = self._extract_clipboard_tool(
                                state.user_input
                            )
                            if clipboard_tool:
                                fallback_tool_name, fallback_tool_arguments = clipboard_tool
                                user_confirmed = fallback_tool_name == "clear_clipboard"
                            else:
                                application_name = self._extract_application_close_name(
                                    state.user_input
                                )
                                if application_name:
                                    fallback_tool_name = "close_application_by_title"
                                    fallback_tool_arguments = {
                                        "application_name": application_name,
                                    }
                                    user_confirmed = True
                                else:
                                    monitoring_tool = self._extract_monitoring_tool_name(
                                        state.user_input
                                    )
                                    if monitoring_tool:
                                        fallback_tool_name = monitoring_tool
                                        fallback_tool_arguments = {}
                                    elif self._is_application_launch_request(state.user_input):
                                        application_name = self._extract_application_name(
                                            state.user_input
                                        )
                                        if application_name:
                                            fallback_tool_name = "launch_application"
                                            fallback_tool_arguments = {
                                                "app_name": application_name,
                                            }
                                    else:
                                        application_process_tool = (
                                            self._extract_application_process_tool(
                                                state.user_input
                                            )
                                        )
                                        if application_process_tool:
                                            (
                                                fallback_tool_name,
                                                fallback_tool_arguments,
                                            ) = application_process_tool

            if state.iteration == 1:
                window_tool = self._extract_window_tool(state.user_input)
                if window_tool:
                    fallback_tool_name, fallback_tool_arguments = window_tool
                    user_confirmed = False

            if state.iteration == 1:
                files_tool = self._extract_file_tool(state.user_input)
                if files_tool:
                    fallback_tool_name, fallback_tool_arguments = files_tool
                    definition = self.registry.get_definition(fallback_tool_name)
                    user_confirmed = bool(
                        definition and definition.permission == "confirmation"
                    )

            if state.iteration == 1:
                browser_tool = self._extract_browser_tool(state.user_input)
                if browser_tool:
                    fallback_tool_name, fallback_tool_arguments = browser_tool
                    definition = self.registry.get_definition(fallback_tool_name)
                    user_confirmed = bool(
                        definition and definition.permission == "confirmation"
                    )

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
            if browser_tool:
                tool_name, arguments = browser_tool
                tool_calls = [
                    {
                        "id": f"pbj-{tool_name}",
                        "function": {
                            "name": tool_name,
                            "arguments": arguments,
                        },
                    }
                ]
                message = {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": tool_calls,
                }
            elif files_tool:
                tool_name, arguments = files_tool
                tool_calls = [
                    {
                        "id": f"pbj-{tool_name}",
                        "function": {
                            "name": tool_name,
                            "arguments": arguments,
                        },
                    }
                ]
                message = {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": tool_calls,
                }
            elif window_tool:
                tool_name, arguments = window_tool
                tool_calls = [
                    {
                        "id": f"pbj-{tool_name}",
                        "function": {
                            "name": tool_name,
                            "arguments": arguments,
                        },
                    }
                ]
                message = {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": tool_calls,
                }
            elif screenshot_tool:
                tool_name, arguments = screenshot_tool
                tool_calls = [
                    {
                        "id": f"pbj-{tool_name}",
                        "function": {
                            "name": tool_name,
                            "arguments": arguments,
                        },
                    }
                ]
                message = {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": tool_calls,
                }
            elif mouse_tool:
                tool_name, arguments = mouse_tool
                tool_calls = [
                    {
                        "id": f"pbj-{tool_name}",
                        "function": {
                            "name": tool_name,
                            "arguments": arguments,
                        },
                    }
                ]
                message = {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": tool_calls,
                }
            elif keyboard_tool:
                tool_name, arguments = keyboard_tool
                tool_calls = [
                    {
                        "id": f"pbj-{tool_name}",
                        "function": {
                            "name": tool_name,
                            "arguments": arguments,
                        },
                    }
                ]
                message = {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": tool_calls,
                }
            elif fallback_tool_name and (
                not tool_calls
                or not any(
                    call.get("function", {}).get("name") == fallback_tool_name
                    for call in tool_calls
                )
            ):
                tool_calls = [
                    {
                        "id": f"pbj-{fallback_tool_name}",
                        "function": {
                            "name": fallback_tool_name,
                            "arguments": fallback_tool_arguments,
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
                    arguments,
                    user_confirmed=user_confirmed,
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
            r"\b(website|web\s*page|webpage|url|link|process|processes|pid)\b|"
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
        if re.search(
            r"\b(tab|window|website|web\s*page|webpage|url|link|process|processes|pid)\b",
            normalized_input,
        ):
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

    @staticmethod
    def _extract_monitoring_tool_name(user_input):
        normalized_input = user_input.casefold()

        tool_intents = (
            (r"\b(cpu|processor|processors)\b", "get_cpu_usage"),
            (r"\b(memory|ram|swap)\b", "get_memory_info"),
            (r"\b(storage|disk|drive|partition)\b", "get_storage_info"),
            (r"\b(battery|charge)\b", "get_battery_info"),
            (r"\b(network|internet|wi-?fi)\b", "get_network_info"),
            (r"\b(gpu|graphics card|vram)\b", "get_gpu_info"),
            (r"\b(uptime|boot time|operating system|os version)\b", "get_system_info"),
        )
        for pattern, tool_name in tool_intents:
            if re.search(pattern, normalized_input):
                return tool_name

        if re.search(
            r"\b(system monitoring|monitor(?:ing)? (?:my )?(?:computer|system)|"
            r"system health|computer health|system status|performance)\b",
            normalized_input,
        ):
            return "get_full_system_report"

        return None

    @staticmethod
    def _extract_application_process_tool(user_input):
        normalized_input = user_input.casefold().strip()

        pid_match = re.search(
            r"\b(?:pid|process(?:\s+id)?)\s*[:#]?\s*(\d+)\b",
            normalized_input,
        )
        if pid_match and re.search(
            r"\b(details?|information|info|inspect|about)\b",
            normalized_input,
        ):
            return "get_process_details", {"pid": int(pid_match.group(1))}

        if re.search(
            r"\b(discover|find|show|list)\b.*\b(applications?|apps)\b|"
            r"\b(applications?|apps)\b.*\b(installed|available)\b",
            normalized_input,
        ):
            return "discover_applications", {}

        if re.search(
            r"\b(list|show|display|view)\b.*\b(processes|running tasks)\b|"
            r"\b(processes|running tasks)\b.*\b(list|show|display|view)\b|"
            r"\bwhat\b.*\bprocesses\b.*\brunning\b",
            normalized_input,
        ):
            return "list_processes", {"limit": 30}

        running_match = re.search(
            r"\b(?:is|check(?:\s+if|\s+whether)?)\s+(?:the\s+)?"
            r"(?:(process)\s+)?(.+?)\s+(?:currently\s+)?running\b",
            normalized_input,
        )
        if running_match:
            explicit_process = running_match.group(1) is not None
            application_name = re.sub(
                r"\s+(?:app|application|process|is)$",
                "",
                running_match.group(2),
            ).strip()
            if application_name and (
                explicit_process or application_name.endswith(".exe")
            ):
                return "find_processes", {
                    "process_name": application_name,
                    "exact_match": True,
                }
            if application_name and not re.search(
                r"\b(process|processes|apps|applications)\b",
                application_name,
            ):
                return "is_application_running", {
                    "process_name": application_name,
                }

        search_match = re.search(
            r"\b(?:find|search(?:\s+for)?|look\s+for)\s+(?:the\s+)?"
            r"(?:running\s+)?process(?:es)?(?:\s+(?:named|called))?\s+(.+)$",
            normalized_input,
        )
        if search_match:
            process_name = re.sub(
                r"[.!?,;:]+$",
                "",
                search_match.group(1),
            ).strip()
            if process_name:
                return "search_process", {"process_name": process_name}

        process_match = re.search(
            r"\b(?:check|inspect|show|find)\s+(?:the\s+)?process\s+(.+)$",
            normalized_input,
        )
        if process_match:
            process_name = re.sub(
                r"[.!?,;:]+$",
                "",
                process_match.group(1),
            ).strip()
            if process_name:
                return "find_processes", {
                    "process_name": process_name,
                    "exact_match": False,
                }

        if re.search(
            r"\b(list|show|display|view)\b",
            normalized_input,
        ) and re.search(r"\b(process|processes|running tasks)\b", normalized_input):
            return "list_processes", {"limit": 30}

        return None

    @staticmethod
    def _extract_clipboard_tool(user_input):
        normalized_input = user_input.strip()

        if re.search(
            r"\b(clear|empty|wipe)\b.*\bclipboard\b|"
            r"\bclipboard\b.*\b(clear|empty|wipe)\b",
            normalized_input,
            re.IGNORECASE,
        ):
            return "clear_clipboard", {}

        copy_patterns = (
            r"^\s*(?:copy|put|save)\s+(.+?)\s+"
            r"(?:to|onto|on)\s+(?:my\s+)?clipboard\s*[.!?]*\s*$",
            r"^\s*(?:copy|put|save)\s+(?:this\s+)?(?:text\s+)?"
            r"(?:to|onto|on)\s+(?:my\s+)?clipboard\s*[:=]\s*(.+?)\s*$",
        )
        for pattern in copy_patterns:
            match = re.search(pattern, normalized_input, re.IGNORECASE | re.DOTALL)
            if match:
                text = match.group(1).strip()
                if len(text) >= 2 and text[0] == text[-1] and text[0] in {"'", '"'}:
                    text = text[1:-1]
                return "copy_to_clipboard", {"text": text}

        if re.search(
            r"\b(read|show|display|check|what(?:'s| is)?|tell me)\b.*"
            r"\bclipboard\b|"
            r"\bclipboard\b.*\b(read|show|display|check|content|contents)\b",
            normalized_input,
            re.IGNORECASE,
        ):
            return "read_clipboard", {}

        return None

    @staticmethod
    def _extract_keyboard_tool(user_input):
        normalized_input = user_input.strip()
        flags = re.IGNORECASE | re.DOTALL

        shortcut_match = re.search(
            r"\b(?:press|hit|use|execute|trigger|send)\s+"
            r"(ctrl|control|alt|shift|win|windows|cmd|command)"
            r"(?:\s*(?:\+|,|\band\b)\s*"
            r"(ctrl|control|alt|shift|win|windows|cmd|command|"
            r"enter|return|escape|esc|tab|backspace|delete|space|"
            r"up|down|left|right|home|end|pageup|pagedown|"
            r"[a-z0-9]+))*",
            normalized_input,
            flags,
        )
        if shortcut_match:
            shortcut = shortcut_match.group(0)
            keys = re.findall(
                r"ctrl|control|alt|shift|win|windows|cmd|command|"
                r"enter|return|escape|esc|tab|backspace|delete|space|"
                r"up|down|left|right|home|end|pageup|pagedown|[a-z0-9]+",
                shortcut,
                re.IGNORECASE,
            )
            keys = keys[1:]
            aliases = {
                "control": "ctrl",
                "windows": "win",
                "cmd": "command",
                "esc": "escape",
                "return": "enter",
            }
            normalized_keys = [
                aliases.get(key.casefold(), key.casefold())
                for key in keys
            ]
            if len(normalized_keys) >= 2:
                return "hotkey", {"keys": normalized_keys}

        key_match = re.search(
            r"\b(?:press|hit|tap)\s+(?:the\s+)?"
            r"(enter|return|escape|esc|tab|backspace|delete|space|"
            r"up|down|left|right|home|end|pageup|pagedown|"
            r"f\d{1,2})\b",
            normalized_input,
            re.IGNORECASE,
        )
        if key_match:
            key = key_match.group(1).casefold()
            return "press_key", {
                "key": {"esc": "escape", "return": "enter"}.get(key, key),
            }

        type_patterns = (
            r"^\s*(?:type|write|enter)\s+"
            r"(?:the following(?: text)?|this text|text)?\s*[:=]\s*(.+?)\s*$",
            r"^\s*(?:type|write|enter)\s+(.+?)\s*$",
        )
        for pattern in type_patterns:
            match = re.search(pattern, normalized_input, flags)
            if not match:
                continue

            text = match.group(1).strip()
            text = re.sub(
                r"\s+(?:into|in)\s+(?:the\s+)?"
                r"(?:current|focused)\s+(?:text\s+)?"
                r"(?:field|box|window|application|app)$",
                "",
                text,
                flags=re.IGNORECASE,
            ).strip()
            if not text:
                continue

            if len(text) >= 2 and text[0] == text[-1] and text[0] in {"'", '"'}:
                text = text[1:-1]
            return "type_text", {"text": text}

        return None

    @staticmethod
    def _extract_mouse_tool(user_input):
        normalized_input = user_input.strip()
        flags = re.IGNORECASE

        if re.search(
            r"\b(where|what(?:'s| is))\b.*\b(mouse|cursor|pointer)\b|"
            r"\b(get|show|check)\b.*\b(mouse|cursor|pointer)\s+position\b",
            normalized_input,
            flags,
        ):
            return "get_mouse_position", {}

        drag_match = re.search(
            r"^\s*drag\s+(?:the\s+)?(?:mouse\s+)?from\s+"
            r"\(?\s*(-?\d+)\s*,\s*(-?\d+)\s*\)?\s+to\s+"
            r"\(?\s*(-?\d+)\s*,\s*(-?\d+)\s*\)?\s*$",
            normalized_input,
            flags,
        )
        if drag_match:
            start_x, start_y, end_x, end_y = (
                int(value) for value in drag_match.groups()
            )
            return "drag_mouse", {
                "start_x": start_x,
                "start_y": start_y,
                "end_x": end_x,
                "end_y": end_y,
            }

        scroll_match = re.search(
            r"^\s*(?:scroll|wheel)\s+(up|down)"
            r"(?:\s+(?:by\s+)?(\d+)(?:\s+(?:units?|notches?|ticks?))?)?"
            r"\s*$",
            normalized_input,
            flags,
        )
        if scroll_match:
            arguments = {"direction": scroll_match.group(1).casefold()}
            if scroll_match.group(2):
                arguments["amount"] = int(scroll_match.group(2))
            return "scroll_mouse", arguments

        move_match = re.search(
            r"^\s*move\s+(?:the\s+)?(?:mouse|cursor|pointer)\s+to\s+"
            r"\(?\s*(-?\d+)\s*,\s*(-?\d+)\s*\)?"
            r"(?:\s+over\s+(\d+(?:\.\d+)?)\s+seconds?)?\s*$",
            normalized_input,
            flags,
        )
        if move_match:
            x, y = int(move_match.group(1)), int(move_match.group(2))
            arguments = {"x": x, "y": y}
            if move_match.group(3):
                arguments["duration"] = float(move_match.group(3))
            return "move_mouse", arguments

        click_coordinates = (
            r"(?:\s+at\s+\(?\s*(-?\d+)\s*,\s*(-?\d+)\s*\)?)?"
        )
        double_match = re.search(
            r"^\s*double[- ]click(?:\s+(?:the\s+)?mouse)?"
            + click_coordinates
            + r"\s*$",
            normalized_input,
            flags,
        )
        if double_match:
            arguments = {}
            if double_match.group(1) is not None:
                arguments = {
                    "x": int(double_match.group(1)),
                    "y": int(double_match.group(2)),
                }
            return "double_click", arguments

        right_match = re.search(
            r"^\s*(?:right[- ]click|"
            r"(?:right|secondary)\s+click)(?:\s+(?:the\s+)?mouse)?"
            + click_coordinates
            + r"\s*$",
            normalized_input,
            flags,
        )
        if right_match:
            arguments = {}
            if right_match.group(1) is not None:
                arguments = {
                    "x": int(right_match.group(1)),
                    "y": int(right_match.group(2)),
                }
            return "right_click", arguments

        click_match = re.search(
            r"^\s*(?:click|left[- ]click)(?:\s+(?:the\s+)?mouse)?"
            + click_coordinates
            + r"\s*$",
            normalized_input,
            flags,
        )
        if click_match:
            arguments = {}
            if click_match.group(1) is not None:
                arguments = {
                    "x": int(click_match.group(1)),
                    "y": int(click_match.group(2)),
                }
            return "click_mouse", arguments

        return None

    @staticmethod
    def _extract_screenshot_tool(user_input):
        normalized_input = user_input.strip()
        if re.search(
            r"^\s*(?:(?:please|can you|could you|would you)\s+)?"
            r"(?:take|capture|grab)\s+(?:a\s+)?"
            r"(?:screenshot|screen\s*shot|screen capture|"
            r"(?:my\s+)?(?:screen|desktop))"
            r"(?:\s+of\s+(?:my\s+)?(?:screen|desktop))?[.!?]*\s*$|"
            r"^\s*(?:screenshot|screen\s*shot)"
            r"(?:\s+(?:of\s+)?(?:my\s+)?(?:screen|desktop))?[.!?]*\s*$",
            normalized_input,
            re.IGNORECASE,
        ):
            return "take_screenshot", {}

        return None

    @staticmethod
    def _extract_window_tool(user_input):
        normalized_input = user_input.strip()
        flags = re.IGNORECASE

        if re.search(
            r"^\s*(?:(?:please|can you|could you)\s+)?"
            r"(?:get|show|tell me)\s+(?:the\s+)?"
            r"(?:currently\s+)?(?:active|focused)\s+window[?.!]*\s*$|"
            r"^\s*(?:what(?:'s| is)\s+(?:the\s+)?"
            r"(?:currently\s+)?(?:active|focused)\s+window|"
            r"which window is (?:currently )?active)[?.!]*\s*$",
            normalized_input,
            flags,
        ):
            return "get_active_window", {}

        if re.search(
            r"^\s*(?:(?:please|can you|could you)\s+)?"
            r"(?:list|show|get)\s+(?:(?:all|open|current)\s+)?"
            r"(?:desktop\s+)?windows?[?.!]*\s*$|"
            r"^\s*(?:what|which)\s+windows?\s+are\s+open[?.!]*\s*$",
            normalized_input,
            flags,
        ):
            return "get_all_windows", {}

        if re.search(
            r"^\s*(?:please\s+)?minimize\s+(?:the\s+)?"
            r"(?:active|current|this)\s+window[?.!]*\s*$",
            normalized_input,
            flags,
        ):
            return "minimize_active_window", {}

        action_match = re.search(
            r"^\s*(?:(?:please|can you|could you)\s+)?"
            r"(?P<action>switch(?:\s+to)?|focus(?:\s+on)?|activate|"
            r"minimize|maximize|restore)\s+(?:the\s+)?"
            r"(?P<title>.+?)(?:\s+window)?[?.!]*\s*$",
            normalized_input,
            flags,
        )
        if not action_match:
            return None

        title = action_match.group("title").strip()
        title = re.sub(r"^(?:window\s+named|window)\s+", "", title, flags=flags)
        if title.casefold() in {
            "active window",
            "current window",
            "this window",
            "window",
        }:
            if action_match.group("action").casefold() == "minimize":
                return "minimize_active_window", {}
            return None
        if not title:
            return None

        action = action_match.group("action").casefold()
        if action.startswith(("switch", "focus", "activate")):
            tool_name = "switch_window"
        elif action == "minimize":
            tool_name = "minimize_window"
        elif action == "maximize":
            tool_name = "maximize_window"
        else:
            tool_name = "restore_window"

        return tool_name, {"title": title}

    @staticmethod
    def _extract_file_tool(user_input):
        normalized_input = user_input.strip()
        flags = re.IGNORECASE

        if re.search(r"\bclipboard\b", normalized_input, flags) or re.search(
            r"^\s*(?:move|copy)\s+(?:(?:the|a)\s+)?"
            r"(?:mouse|cursor|pointer|window|application|process)\b",
            normalized_input,
            flags,
        ):
            return None

        def clean_value(value):
            value = value.strip().rstrip("?.!,;")
            if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"', "`"}:
                value = value[1:-1].strip()
            return value

        def clean_path(value):
            path = clean_value(value)
            path = re.sub(r"^(?:my|the)\s+", "", path, flags=flags)
            if not re.search(r"[\\/]", path):
                path = re.sub(r"\s+(?:folder|directory)$", "", path, flags=flags)
            return path

        if re.search(
            r"^\s*(?:what(?:'s| is)\s+my\s+home\s+(?:folder|directory)|"
            r"get\s+(?:my\s+)?current\s+directory)[?.!]*\s*$",
            normalized_input,
            flags,
        ):
            return "get_current_directory", {}

        info_match = re.search(
            r"^\s*(?:get|show|check)\s+(?:the\s+)?(?:file|folder|item)\s+"
            r"(?:info|information|details?)(?:\s+(?:for|about))?\s+(.+?)[?.!]*\s*$",
            normalized_input,
            flags,
        )
        if info_match:
            return "get_file_info", {"path": clean_path(info_match.group(1))}

        folder_size_match = re.search(
            r"^\s*(?:get|calculate|check)\s+(?:the\s+)?(?:size of|folder size for)\s+"
            r"(.+?)[?.!]*\s*$|^\s*how\s+big\s+is\s+(?:the\s+)?folder\s+"
            r"(.+?)[?.!]*\s*$",
            normalized_input,
            flags,
        )
        if folder_size_match:
            path = folder_size_match.group(1) or folder_size_match.group(2)
            return "get_folder_size", {"path": clean_path(path)}

        list_match = re.search(
            r"^\s*(?:please\s+)?(?:list|show|view)\s+(?:(?:me|all|the)\s+)*"
            r"(?:files|folders|items|contents)"
            r"(?:\s+(?:in|inside|under|of)\s+(.+?))?[?.!]*\s*$|"
            r"^\s*(?:please\s+)?(?:list|show|view)\s+(?:the\s+)?"
            r"(?:directory|folder)(?:\s+(?:at|in|of)\s+(.+?))?[?.!]*\s*$|"
            r"^\s*what(?:'s| is)\s+in\s+(.+?)[?.!]*\s*$",
            normalized_input,
            flags,
        )
        if list_match:
            path = next((value for value in list_match.groups() if value), "~")
            return "list_directory", {"path": clean_path(path)}

        search_match = re.search(
            r"^\s*(?:search|look)\s+for\s+(?:files?\s+)?(.+?)\s+"
            r"(?:in|under|inside)\s+(.+?)[?.!]*\s*$",
            normalized_input,
            flags,
        )
        if search_match:
            return "search_files", {
                "query": clean_value(search_match.group(1)),
                "directory": clean_path(search_match.group(2)),
            }

        for pattern, tool_name in (
            (r"^\s*(?:find|search for)\s+empty\s+folders?\s+in\s+(.+?)[?.!]*\s*$", "find_empty_folders"),
            (r"^\s*(?:find|search for)\s+large\s+files?\s+in\s+(.+?)[?.!]*\s*$", "find_large_files"),
            (r"^\s*(?:find|search for)\s+old\s+files?\s+in\s+(.+?)[?.!]*\s*$", "find_old_files"),
            (r"^\s*(?:find|search for)\s+duplicate\s+files?\s+in\s+(.+?)[?.!]*\s*$", "find_duplicates"),
        ):
            match = re.search(pattern, normalized_input, flags)
            if match:
                return tool_name, {"path": clean_path(match.group(1))}

        find_in_match = re.search(
            r"^\s*find\s+(?:(?:the\s+)?(?:file|folder|item)\s+)?"
            r"(.+?)\s+(?:in|under|inside)\s+(.+?)[?.!]*\s*$",
            normalized_input,
            flags,
        )
        if find_in_match and not re.search(
            r"\b(?:large|old|duplicate|empty)\s+files?\b",
            normalized_input,
            flags,
        ):
            return "search_files", {
                "query": clean_value(find_in_match.group(1)),
                "directory": clean_path(find_in_match.group(2)),
            }

        find_match = re.search(
            r"^\s*(?:find|locate|where\s+is)\s+(?:the\s+)?"
            r"(?:(?:file|folder|item)\s+(?:named\s+|called\s+)?)?(.+?)[?.!]*\s*$",
            normalized_input,
            flags,
        )
        if find_match:
            name = clean_value(find_match.group(1))
            explicit_target = bool(
                re.search(r"\b(?:file|folder|item)\b", normalized_input, flags)
                or re.search(r"\.[A-Za-z0-9]{1,10}$", name)
                or (len(name) >= 2 and name[0] == name[-1] and name[0] in {"'", '"', "`"})
            )
            if explicit_target:
                return "locate_item", {"name": name}

        reveal_match = re.search(
            r"^\s*(?:reveal|show)\s+(?:the\s+)?(?:file|folder|item)\s+"
            r"(.+?)\s+in\s+(?:file\s+)?explorer[?.!]*\s*$",
            normalized_input,
            flags,
        )
        if reveal_match:
            return "reveal_item", {"path": clean_path(reveal_match.group(1))}

        open_with_match = re.search(
            r"^\s*(?:please\s+)?open\s+(?:the\s+)?file\s+"
            r"(?:(?:at|named|called)\s+)?(.+?)\s+with\s+(.+?)[?.!]*\s*$",
            normalized_input,
            flags,
        )
        if open_with_match:
            return "open_file_with", {
                "path": clean_path(open_with_match.group(1)),
                "application": clean_value(open_with_match.group(2)),
            }

        open_match = re.search(
            r"^\s*(?:please\s+)?open\s+(?:(?:the|a)\s+)?(file|folder)\s+"
            r"(?:(?:at|named|called)\s+)?(.+?)[?.!]*\s*$",
            normalized_input,
            flags,
        )
        if open_match:
            tool_name = "open_file" if open_match.group(1).casefold() == "file" else "open_folder"
            return tool_name, {"path": clean_path(open_match.group(2))}

        file_content_match = re.search(
            r"^\s*(?:please\s+)?(?:create|make|write)\s+(?:a\s+)?file\s+"
            r"(?:named\s+|called\s+)?(.+?)\s+(?:with\s+content|containing|with\s+text)"
            r"\s*[:=]?\s*(.*)\s*$",
            normalized_input,
            flags | re.DOTALL,
        )
        if file_content_match:
            content = file_content_match.group(2).strip()
            if len(content) >= 2 and content[0] == content[-1] and content[0] in {"'", '"', "`"}:
                content = content[1:-1]
            return "create_file", {
                "path": clean_path(file_content_match.group(1)),
                "content": content,
            }

        create_folder_match = re.search(
            r"^\s*(?:please\s+)?(?:create|make)\s+(?:a\s+)?"
            r"(?:new\s+)?folder\s+(?:(?:named|called)\s+)?(.+?)[?.!]*\s*$",
            normalized_input,
            flags,
        )
        if create_folder_match:
            return "create_folder", {"path": clean_path(create_folder_match.group(1))}

        create_file_match = re.search(
            r"^\s*(?:please\s+)?(?:create|make)\s+(?:a\s+)?file\s+"
            r"(?:(?:named|called)\s+)?(.+?)[?.!]*\s*$",
            normalized_input,
            flags,
        )
        if create_file_match:
            return "create_file", {"path": clean_path(create_file_match.group(1))}

        rename_match = re.search(
            r"^\s*(?:please\s+)?rename\s+(?:(?:(?:the|a)\s+)?(?:file|folder|item)\s+)?"
            r"(.+?)\s+to\s+(.+?)[?.!]*\s*$",
            normalized_input,
            flags,
        )
        if rename_match:
            return "rename_item", {
                "path": clean_path(rename_match.group(1)),
                "new_name": clean_value(rename_match.group(2)),
            }

        for action, tool_name in (("move", "move_item"), ("copy", "copy_item")):
            match = re.search(
                rf"^\s*(?:please\s+)?{action}\s+(?:(?:(?:the|a)\s+)?(?:file|folder|item)\s+)?"
                r"(.+?)\s+to\s+(.+?)[?.!]*\s*$",
                normalized_input,
                flags,
            )
            if match:
                return tool_name, {
                    "source": clean_path(match.group(1)),
                    "destination": clean_path(match.group(2)),
                }

        delete_match = re.search(
            r"^\s*(?:please\s+)?(?:delete|remove)\s+(?:(?:(?:the|a)\s+)?"
            r"(file|folder|item)\s+)?(.+?)[?.!]*\s*$",
            normalized_input,
            flags,
        )
        if delete_match:
            path = clean_path(delete_match.group(2))
            explicit_target = bool(
                delete_match.group(1)
                or re.search(r"[\\/]", path)
                or re.search(r"\.[A-Za-z0-9]{1,10}$", path)
                or (len(path) >= 2 and path[0] == path[-1] and path[0] in {"'", '"', "`"})
            )
            if explicit_target:
                return "delete_item", {"path": path}

        organize_match = re.search(
            r"^\s*(?:please\s+)?organize\s+(?:the\s+)?"
            r"(?:files|contents)\s+(?:in|inside|under)\s+(.+?)[?.!]*\s*$",
            normalized_input,
            flags,
        )
        if organize_match:
            return "organize_directory", {
                "path": clean_path(organize_match.group(1)),
                "preview_only": True,
            }

        apply_organization_match = re.search(
            r"^\s*(?:please\s+)?(?:apply|execute|perform)\s+"
            r"(?:the\s+)?organization(?:\s+plan)?\s+(?:for|in|on)\s+"
            r"(.+?)[?.!]*\s*$",
            normalized_input,
            flags,
        )
        if apply_organization_match:
            return "organize_directory", {
                "path": clean_path(apply_organization_match.group(1)),
                "preview_only": False,
            }

        backup_match = re.search(
            r"^\s*(?:please\s+)?(?:back\s+up|backup)\s+(.+?)\s+"
            r"(?:to|into)\s+(.+?)[?.!]*\s*$",
            normalized_input,
            flags,
        )
        if backup_match:
            return "create_backup", {
                "source": clean_path(backup_match.group(1)),
                "destination": clean_path(backup_match.group(2)),
            }

        return None

    @staticmethod
    def _extract_browser_tool(user_input):
        normalized_input = user_input.strip()
        flags = re.IGNORECASE
        browser_phrase = r"(?:(?:the|my)\s+)?(?:(?:PBJ(?:'s)?|managed)\s+)?browser"

        if re.search(
            rf"^\s*(?:please\s+)?(?:close|quit|exit|shut\s+down)\s+"
            rf"{browser_phrase}(?:\s+window)?[?.!]*\s*$",
            normalized_input,
            flags,
        ):
            return "close_browser", {}

        if re.search(
            rf"^\s*(?:(?:please|can you|could you)\s+)?"
            rf"(?:check|get|show)\s+(?:the\s+)?{browser_phrase}\s+"
            r"(?:status|state)[?.!]*\s*$|"
            r"^\s*(?:what is the\s+)?browser\s+(?:status|state)[?.!]*\s*$|"
            rf"^\s*(?:is|tell me if)\s+{browser_phrase}\s+"
            r"(?:currently\s+)?(?:running|open)[?.!]*\s*$|"
            rf"^\s*check\s+if\s+{browser_phrase}\s+is\s+"
            r"(?:currently\s+)?(?:running|open)[?.!]*\s*$",
            normalized_input,
            flags,
        ):
            return "browser_status", {}

        if re.search(
            rf"^\s*(?:please\s+)?(?:open|launch|start|run)\s+"
            rf"{browser_phrase}[?.!]*\s*$",
            normalized_input,
            flags,
        ):
            return "launch_browser", {}

        return None
