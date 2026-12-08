import logging
from pathlib import Path

from agent import ContextManager as AgentContextManager
from agent import PBJAgent
from ai.conversation_manager import ConversationManager
from ai.ollama_client import OllamaClient
from tools import (
    PermissionManager,
    ToolExecutor,
    ToolRegistry,
    get_default_tools,
)

logger = logging.getLogger(__name__)


class ChatEngine:
    def __init__(self, client=None, confirmation_callback=None):
        self.conversation_manager = ConversationManager(max_turns=20)
        self.system_prompt = self._load_system_prompt()
        self.client = client if client is not None else OllamaClient()

        self.registry = ToolRegistry()
        self.permissions = PermissionManager(
            confirmation_callback=confirmation_callback,
        )
        self.executor = ToolExecutor(
            registry=self.registry,
            permission_manager=self.permissions,
        )

        for definition in get_default_tools():
            self.registry.register(
                definition,
                self.executor.handlers[definition.name],
            )

        self._agents = {}

    def close(self):
        self.client.close()

    def _load_system_prompt(self):
        prompt_path = Path(__file__).parent / "prompts" / "system_prompt.txt"
        with prompt_path.open("r", encoding="utf-8") as file:
            return file.read().strip()

    def _create_agent(self):
        context_manager = AgentContextManager(
            system_prompt=self.system_prompt,
            max_messages=20,
        )
        return PBJAgent(
            model=self.client.model,
            registry=self.registry,
            executor=self.executor,
            context_manager=context_manager,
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
        logger.debug("Processing chat request")
        result = self._agents[session_id].chat(user_message)

        if result.get("success"):
            response = result["response"]
            self.conversation_manager.add_message(
                session_id,
                "user",
                user_message,
            )
            self.conversation_manager.add_message(
                session_id,
                "assistant",
                response,
            )
            return response

        logger.error("Chat request failed")
        return "I'm having trouble processing your request."

    def clear_conversation(self, session_id):
        self.conversation_manager.clear_session(session_id)
        if session_id in self._agents:
            self._agents[session_id].clear_conversation()

    def get_history(self, session_id):
        return self.conversation_manager.get_history(session_id)
