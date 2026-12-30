import unittest
from unittest.mock import patch

from agent.agent_loop import AgentLoop
from ai.chat_engine import ChatEngine
from config import OLLAMA_MODEL


class FileManagerOllamaClient:
    model = OLLAMA_MODEL

    def __init__(self):
        self.calls = []

    def chat_with_tools(self, messages, tools, model, tool_choice=None):
        self.calls.append(
            {
                "messages": messages,
                "tools": tools,
                "model": model,
                "tool_choice": tool_choice,
            }
        )
        if len(self.calls) == 1:
            return {
                "message": {
                    "role": "assistant",
                    "content": "I couldn't select a file tool.",
                }
            }
        return {
            "message": {
                "role": "assistant",
                "content": "File request completed.",
            }
        }

    def close(self):
        pass


class FileManagerChatIntegrationTests(unittest.TestCase):
    def _run_prompt(self, prompt, handler_name, result):
        client = FileManagerOllamaClient()
        engine = None
        try:
            with patch(
                f"tools.files.manager.{handler_name}",
                return_value=result,
            ) as handler, patch("builtins.input", return_value="yes"):
                engine = ChatEngine(client=client)
                response = engine.send_message("files", prompt)
        finally:
            if engine is not None:
                engine.close()
        return client, handler, response

    def test_file_manager_tools_are_registered_for_main_chat(self):
        engine = ChatEngine(client=FileManagerOllamaClient())
        try:
            for name in (
                "list_directory",
                "get_current_directory",
                "search_files",
                "locate_item",
                "open_file",
                "open_folder",
                "reveal_item",
                "create_file",
                "create_folder",
                "rename_item",
                "move_item",
                "copy_item",
                "delete_item",
                "organize_directory",
                "create_backup",
            ):
                self.assertTrue(engine.tool_manager.tool_exists(name), name)
        finally:
            engine.close()

    def test_listing_prompt_calls_file_manager_and_returns_result_to_model(self):
        client, list_directory, response = self._run_prompt(
            "Show files in Downloads",
            "list_directory",
            {"success": True, "path": "Downloads", "items": []},
        )

        self.assertEqual(response, "File request completed.")
        list_directory.assert_called_once_with(path="Downloads")
        self.assertEqual(
            client.calls[0]["tool_choice"],
            {
                "type": "function",
                "function": {"name": "list_directory"},
            },
        )
        self.assertTrue(
            any(message.get("role") == "tool" for message in client.calls[1]["messages"])
        )

    def test_create_prompt_passes_permission_and_manager_confirmation(self):
        _, create_file, response = self._run_prompt(
            "Create file notes.txt with content: Keep this sentence.",
            "create_file",
            {"success": True, "path": "notes.txt"},
        )

        self.assertEqual(response, "File request completed.")
        create_file.assert_called_once_with(
            path="notes.txt",
            content="Keep this sentence.",
            confirmed=True,
        )

    def test_delete_prompt_bridges_executor_permission_to_file_manager(self):
        _, delete_item, response = self._run_prompt(
            "Delete file notes.txt",
            "delete_item",
            {"success": True, "message": "Item moved to the Recycle Bin."},
        )

        self.assertEqual(response, "File request completed.")
        delete_item.assert_called_once_with(path="notes.txt", confirmed=True)

    def test_organization_defaults_to_preview_and_explicit_apply_executes(self):
        self.assertEqual(
            AgentLoop._extract_file_tool("Organize files in Downloads"),
            ("organize_directory", {"path": "Downloads", "preview_only": True}),
        )
        self.assertEqual(
            AgentLoop._extract_file_tool("Apply organization plan for Downloads"),
            ("organize_directory", {"path": "Downloads", "preview_only": False}),
        )

    def test_open_with_prompt_selects_confirmed_file_handler(self):
        self.assertEqual(
            AgentLoop._extract_file_tool("Open file notes.txt with Notepad"),
            (
                "open_file_with",
                {"path": "notes.txt", "application": "Notepad"},
            ),
        )

    def test_ambiguous_bulk_delete_is_not_routed(self):
        self.assertIsNone(AgentLoop._extract_file_tool("Delete all my files"))


if __name__ == "__main__":
    unittest.main()
