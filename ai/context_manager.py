class ContextManager:

    def __init__(
        self,
        max_context_tokens=4096,
        reserved_output_tokens=512,
        max_history_messages=20
    ):

        self.max_context_tokens = max_context_tokens
        self.reserved_output_tokens = reserved_output_tokens
        self.max_history_messages = max_history_messages

        self.available_tokens = (
            max_context_tokens - reserved_output_tokens
        )

    # Estimate tokens
    def estimate_tokens(self, text):

        if not text:
            return 0

        return max(1, len(text) // 3)

    # Estimate tokens in messages
    def count_message_tokens(self, messages):

        total = 0

        for message in messages:

            total += self.estimate_tokens(
                message.get("content", "")
            )

            # Approximate message formatting overhead
            total += 4

        return total

    # Calculate remaining context
    def remaining_tokens(self, messages):

        used = self.count_message_tokens(messages)

        return max(0, self.available_tokens - used)

    # Check context capacity
    def context_available(self, messages):

        return (
            self.count_message_tokens(messages)
            <= self.available_tokens
        )

    # Trim old conversation messages
    def trim_messages(self, messages):

        if not messages:
            return []

        system_messages = [
            message for message in messages
            if message["role"] == "system"
        ]

        conversation_messages = [
            message for message in messages
            if message["role"] != "system"
        ]

        # Keep the latest messages
        conversation_messages = conversation_messages[
            -self.max_history_messages:
        ]

        result = system_messages + conversation_messages

        # Remove oldest complete exchanges until within budget
        while (
            conversation_messages
            and not self.context_available(result)
        ):

            conversation_messages = conversation_messages[2:]

            result = system_messages + conversation_messages

        return result