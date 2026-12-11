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

        # Check Ollama connection
        if not engine.client.check_connection():
            logger.error("Ollama is unavailable")
            print("Error: Ollama is not running.")
            return

        # Check configured model
        if not engine.client.model_available():
            logger.error("Configured Ollama model is unavailable")
            print("Error: Configured model is unavailable.")
            return

        logger.info("Ollama connection and model are ready")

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