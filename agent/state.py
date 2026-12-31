from dataclasses import dataclass, field
from typing import Optional


@dataclass
class AgentState:

    user_input: str = ""
    messages: list = field(default_factory=list)
    iteration: int = 0
    max_iterations: int = 10
    model_calls: int = 0
    actions: int = 0
    sensitive: bool = False
    executed_tools: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    seen_actions: set = field(default_factory=set)
    status: str = "idle"
    final_response: Optional[str] = None

    # ======================================
    # UPDATE STATE
    # ======================================

    def set_status(self, status: str):
        self.status = status

    # ======================================
    # INCREMENT ITERATION
    # ======================================

    def increment_iteration(self):
        self.iteration += 1

    # ======================================
    # CHECK ITERATION LIMIT
    # ======================================

    def can_continue(self):
        return self.iteration < self.max_iterations

    # ======================================
    # RECORD TOOL EXECUTION
    # ======================================

    def add_executed_tool(self, tool_name: str):
        self.executed_tools.append(tool_name)

    # ======================================
    # RECORD ERROR
    # ======================================

    def add_error(self, error: str):
        self.errors.append(str(error))

    # ======================================
    # SET FINAL RESPONSE
    # ======================================

    def set_final_response(self, response: str):
        self.final_response = response
        self.status = "completed"

    # ======================================
    # RESET STATE
    # ======================================

    def reset(self):
        self.user_input = ""
        self.messages.clear()
        self.iteration = 0
        self.model_calls = 0
        self.actions = 0
        self.sensitive = False
        self.executed_tools.clear()
        self.errors.clear()
        self.seen_actions.clear()
        self.status = "idle"
        self.final_response = None