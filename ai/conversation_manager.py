class ConversationManager:

    def __init__(self, max_turns=10):
        self.max_turns = max_turns
        self.conversations = {}

    def create_session(self, session_id):
        self.conversations[session_id] = []

    def get_history(self, session_id):
        if session_id not in self.conversations:
            self.create_session(session_id)
        return self.conversations[session_id]

    def add_message(self, session_id, role, content):
        history = self.get_history(session_id)
        history.append({
            "role": role,
            "content": content
        })
        self._trim_history(history)

    def _trim_history(self, history):
        max_messages = self.max_turns * 2
        if len(history) > max_messages:
            del history[:-max_messages]

    def clear_session(self, session_id):
        self.conversations[session_id] = []

    def delete_session(self, session_id):
        self.conversations.pop(session_id, None)

    def get_message_count(self, session_id):
        return len(self.get_history(session_id))