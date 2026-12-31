import json
import unittest

from ai.message_protocol import normalize_assistant_message, ollama_messages, openai_messages


class MessageProtocolTests(unittest.TestCase):
    def test_normalizes_ids_and_serializes_cloud_arguments(self):
        message = normalize_assistant_message({
            "role": "assistant",
            "tool_calls": [{
                "type": "function",
                "function": {
                    "name": "inspect",
                    "arguments": {"path": "notes.txt"},
                },
            }],
        })

        call = message["tool_calls"][0]
        self.assertTrue(call["id"])
        self.assertEqual(
            json.loads(call["function"]["arguments"]),
            {"path": "notes.txt"},
        )

    def test_converts_provider_tool_messages_and_preserves_metadata(self):
        messages = [
            {
                "role": "assistant",
                "tool_calls": [{
                    "id": "call_1",
                    "type": "function",
                    "function": {
                        "name": "inspect",
                        "arguments": {"path": "notes.txt"},
                    },
                    "extra_content": {
                        "google": {"thought_signature": "signature"},
                    },
                }],
            },
            {
                "role": "tool",
                "tool_call_id": "call_1",
                "tool_name": "inspect",
                "content": '{"success": true}',
            },
        ]

        cloud = openai_messages(messages)
        ollama = ollama_messages(messages)
        cloud_call = cloud[0]["tool_calls"][0]
        self.assertEqual(
            json.loads(cloud_call["function"]["arguments"]),
            {"path": "notes.txt"},
        )
        self.assertEqual(
            cloud_call["extra_content"]["google"]["thought_signature"],
            "signature",
        )
        self.assertEqual(cloud[1]["tool_call_id"], "call_1")
        self.assertEqual(
            ollama[0]["tool_calls"][0]["function"]["arguments"],
            {"path": "notes.txt"},
        )
        self.assertEqual(ollama[1]["tool_name"], "inspect")

    def test_rejects_tool_results_without_matching_identifiers(self):
        with self.assertRaises(ValueError):
            openai_messages([{
                "role": "tool",
                "content": "result",
            }])


if __name__ == "__main__":
    unittest.main()
