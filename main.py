import logging
from ai.chat_engine import ChatEngine
from core.logging_config import configure_logging
logger = logging.getLogger(__name__)


# ==========================================================
# TEXT MODE
# ==========================================================

def run_text_mode(engine):

    session_id = "default"
    engine.start_session(session_id)

    print("\nPBJ Text Mode")
    print("Type 'exit' to quit.")
    print("Type 'clear' to reset conversation.")

    while True:

        user_input = input("\nYou: ").strip()

        if not user_input:
            continue

        if user_input.lower() == "exit":
            print("\nPBJ: Goodbye!")
            break

        if user_input.lower() == "clear":
            engine.clear_conversation(session_id)
            print("\nPBJ: Conversation cleared.")
            continue

        if user_input.casefold() == "stop":
            if engine.stop_session(session_id):
                print("\nPBJ: Stop requested.")
            else:
                print("\nPBJ: No task is currently running.")
            continue

        if user_input.casefold() == "/usage":
            print("\nPBJ model usage")
            print(engine.get_usage())
            continue

        response = engine.send_message(session_id, user_input)

        print("\nPBJ:", response)


# ==========================================================
# MAIN APPLICATION
# ==========================================================

def main():

    configure_logging()

    logger.info("PBJ starting")

    print("=" * 45)
    print("          PBJ AI ASSISTANT")
    print("=" * 45)

    engine = ChatEngine()

    try:

        if not engine.client.check_connection():
            logger.error("No model provider is available")
            print(
                "Error: no configured model provider is available. "
                "Configure a cloud key or start Ollama."
            )
            return

        if not engine.client.model_available():
            logger.error("No configured model is available")
            print("Error: no configured model provider is available.")
            return

        logger.info("A model provider is configured and available")

        print("\nPBJ is ready!")

        run_text_mode(engine)

    except Exception:

        logger.exception("Unexpected error occurred")

    finally:

        engine.close()

        logger.info("PBJ stopped")

        print("\nPBJ shutdown complete.")


if __name__ == "__main__":
    main()