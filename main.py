import json
import logging

from ai.chat_engine import ChatEngine
from core.logging_config import configure_logging

logger = logging.getLogger(__name__)


def confirm_tool(tool_definition, arguments):
    print(
        "\nPBJ requests permission to run "
        f"{tool_definition.name}: {tool_definition.description}"
    )
    print(f"Arguments: {json.dumps(arguments, ensure_ascii=False)}")
    response = input("Allow this action? Type 'yes' to confirm: ")
    return response.strip().casefold() == "yes"


def main():
    configure_logging()
    logger.info("PBJ starting")
    print("=" * 45)
    print("          PBJ AI ASSISTANT")
    print("=" * 45)

    engine = ChatEngine(confirmation_callback=confirm_tool)
    try:
        if not engine.client.check_connection():
            logger.error("Ollama is unavailable")
            print("Error: Ollama is not running.")
            return

        if not engine.client.model_available():
            logger.error("Configured Ollama model is unavailable")
            print("Error: Configured model is unavailable.")
            return

        logger.info("Ollama connection and configured model are ready")
        print("\nPBJ is ready!")

        session_id = "default"
        engine.start_session(session_id)

        print("\nType 'exit' to quit.")
        print("Type 'clear' to reset conversation.")

        while True:
            user_input = input("\nYou: ").strip()

            if user_input.lower() == "exit":
                logger.info("User requested assistant shutdown")
                print("\nPBJ: Goodbye!")
                break

            if user_input.lower() == "clear":
                engine.clear_conversation(session_id)
                logger.info("Conversation cleared")
                print("\nPBJ: Conversation cleared.")
                continue

            response = engine.send_message(session_id, user_input)
            print("\nPBJ:", response)
    finally:
        engine.close()
        logger.info("PBJ stopped")


if __name__ == "__main__":
    main()
