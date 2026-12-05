from ai.chat_engine import ChatEngine


def main():
    print("=" * 45)
    print("          PBJ AI ASSISTANT")
    print("=" * 45)

    engine = ChatEngine()
    try:
        if not engine.client.check_connection():
            print("Error: Ollama is not running.")
            return

        if not engine.client.model_available():
            print("Error: Configured model is unavailable.")
            return

        print("\nPBJ is ready!")

        session_id = "default"
        engine.start_session(session_id)

        print("\nType 'exit' to quit.")
        print("Type 'clear' to reset conversation.")

        while True:
            user_input = input("\nYou: ").strip()

            if user_input.lower() == "exit":
                print("\nPBJ: Goodbye!")
                break

            if user_input.lower() == "clear":
                engine.clear_conversation(session_id)
                print("\nPBJ: Conversation cleared.")
                continue

            response = engine.send_message(session_id, user_input)
            print("\nPBJ:", response)
    finally:
        engine.close()


if __name__ == "__main__":
    main()
