import logging

from agent import PBJAgent
from ai.conversation_manager import ConversationManager
from ai.provider_router import ProviderRouter
from tools import ToolManager

logger = logging.getLogger(__name__)


class ChatEngine:
    def __init__(self, client=None, acting_lock=None):
        self.conversation_manager = ConversationManager(max_turns=20)
        self.client = client if client is not None else ProviderRouter()

        self.tool_manager = ToolManager(
            confirmation_callback=self._confirm_tool_execution,
            acting_lock=acting_lock,
        )
        self.registry = self.tool_manager.registry
        self.executor = self.tool_manager.executor

        self._agents = {}

    def close(self):
        self.tool_manager.close()
        self.client.close()

    @staticmethod
    def _confirm_tool_execution(definition, arguments):
        print(
            f"\nPBJ requests confirmation for {definition.name} "
            f"with arguments {arguments!r}.\n{definition.description}"
        )
        try:
            answer = input("Allow this action? [y/N]: ")
        except EOFError:
            return False
        return answer.strip().casefold() in {"y", "yes"}

    def _create_agent(self):
        return PBJAgent(
            model=self.client.model,
            registry=self.registry,
            executor=self.executor,
            client=self.client,
        )

    def start_session(self, session_id):
        self.conversation_manager.create_session(session_id)
        self._agents[session_id] = self._create_agent()

    def send_message(self, session_id, user_message):
        if not user_message or not user_message.strip():
            return "Please enter a message."

        if session_id not in self._agents:
            self.start_session(session_id)

        user_message = user_message.strip()
        recent_history = self.conversation_manager.get_history(session_id)[-8:]
        logger.debug("Processing chat request")
        self.conversation_manager.add_message(
            session_id,
            "user",
            user_message,
        )
        result = self._agents[session_id].chat(
            user_message,
            recent_history=recent_history,
        )

        if result.get("cancelled"):
            return result.get("response", "Task stopped by user.")

        if result.get("success"):
            response = result["response"]
            if not result.get("sensitive"):
                self.conversation_manager.add_message(
                    session_id,
                    "assistant",
                    response,
                )
            return response

        if result.get("provider_unavailable"):
            return result["error"]

        logger.error("Chat request failed")
        return "I'm having trouble processing your request."

    def clear_conversation(self, session_id):
        self.conversation_manager.clear_session(session_id)

    def stop_session(self, session_id):
        agent = self._agents.get(session_id)
        return agent.stop() if agent else False

    def get_history(self, session_id):
        return self.conversation_manager.get_history(session_id)

    def get_usage(self) -> str:
        return self.client.usage_report()
