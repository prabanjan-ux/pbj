class ContextManager:

    def __init__(
        self,
        system_prompt: str = None,
        max_messages: int = 30
    ):

        self.max_messages = max_messages

        self.messages = []

        self.system_prompt = system_prompt or (
            "You are PBJ, a personal AI assistant. "
            "You can communicate naturally and use available "
            "tools to complete user requests. "
            "Only claim an action succeeded when its tool "
            "execution result confirms success."
        )

        self.initialize_context()

    # ======================================
    # INITIALIZE CONTEXT
    # ======================================

    def initialize_context(self):

        self.messages = [

            {
                "role": "system",
                "content": self.system_prompt
            }

        ]

    # ======================================
    # ADD USER MESSAGE
    # ======================================

    def add_user_message(self, content: str):

        self.messages.append({

            "role": "user",
            "content": content

        })

        self.trim_context()

    # ======================================
    # ADD ASSISTANT MESSAGE
    # ======================================

    def add_assistant_message(self, message: dict):

        self.messages.append(message)

        self.trim_context()

    # ======================================
    # ADD TOOL RESULT
    # ======================================

    def add_tool_result(
        self,
        tool_name: str,
        result: dict
    ):

        import json

        self.messages.append({

            "role": "tool",

            "tool_name": tool_name,

            "content": json.dumps(
                result,
                ensure_ascii=False
            )

        })

        self.trim_context()

    # ======================================
    # GET CONVERSATION
    # ======================================

    def get_messages(self):

        return self.messages.copy()

    # ======================================
    # TRIM OLD MESSAGES
    # ======================================

    def trim_context(self):

        if len(self.messages) <= self.max_messages + 1:

            return

        system_message = self.messages[0]

        recent_messages = self.messages[
            -(self.max_messages):
        ]

        self.messages = [
            system_message
        ] + recent_messages

    # ======================================
    # CLEAR CONTEXT
    # ======================================

    def clear_context(self):

        self.initialize_context()

    # ======================================
    # UPDATE SYSTEM PROMPT
    # ======================================

    def update_system_prompt(self, prompt: str):

        self.system_prompt = prompt

        self.initialize_context()