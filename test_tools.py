import unittest
from types import SimpleNamespace
from unittest.mock import patch

from tools import (
    PermissionManager,
    ToolExecutor,
    ToolRegistry,
    get_default_tools,
)


class ToolExecutorTests(unittest.TestCase):
    def setUp(self):
        self.registry = ToolRegistry()
        self.executor = ToolExecutor(
            registry=self.registry,
            permission_manager=PermissionManager(),
        )

        for definition in get_default_tools():
            self.registry.register(
                definition,
                self.executor.handlers[definition.name],
            )

    def test_default_tools_are_registered(self):
        self.assertEqual(self.registry.count(), 5)
        self.assertTrue(self.registry.exists("get_current_time"))
        self.assertTrue(self.registry.exists("close_application"))

    def test_system_info_returns_disk_capacity(self):
        disk = SimpleNamespace(
            total=16 * 1024**3,
            free=8 * 1024**3,
        )

        with patch("tools.executor.shutil.disk_usage", return_value=disk):
            result = self.executor.execute("get_system_info", {})

        self.assertTrue(result["success"])
        self.assertEqual(result["data"]["total_disk_gb"], 16)
        self.assertEqual(result["data"]["free_disk_gb"], 8)

    def test_current_time_returns_date_time_and_timezone(self):
        result = self.executor.execute("get_current_time", {})

        self.assertTrue(result["success"])
        self.assertEqual(
            set(result["data"]),
            {"date", "time", "timezone"},
        )

    def test_allowlisted_application_uses_safe_process_options(self):
        with patch("tools.windows.applications.subprocess.Popen") as popen:
            result = self.executor.execute(
                "open_application",
                {"application": "notepad"},
            )

        self.assertTrue(result["success"])
        popen.assert_called_once()
        self.assertEqual(popen.call_args.args[0], ["notepad.exe"])
        self.assertFalse(popen.call_args.kwargs["shell"])

    def test_application_alias_command_arguments_are_preserved(self):
        with patch("tools.windows.applications.subprocess.Popen") as popen:
            result = self.executor.execute(
                "open_application",
                {"application": "ChatGPT"},
            )

        self.assertTrue(result["success"])
        self.assertEqual(
            popen.call_args.args[0],
            [
                "explorer.exe",
                r"shell:AppsFolder\OpenAI.ChatGPT-Desktop_2p2nqsd0c76g0!ChatGPT",
            ],
        )

    def test_unknown_application_is_not_launched(self):
        with patch("tools.windows.applications.subprocess.Popen") as popen:
            result = self.executor.execute(
                "open_application",
                {"application": "unknown_app"},
            )

        self.assertFalse(result["success"])
        popen.assert_not_called()

    def test_close_application_uses_allowlisted_process_name(self):
        with patch(
            "tools.executor.close_windows_application",
            return_value={
                "success": True,
                "message": "notepad.exe closed successfully.",
            },
        ) as close:
            result = self.executor.execute(
                "close_application",
                {"application": "Notepad"},
            )

        self.assertTrue(result["success"])
        close.assert_called_once_with("notepad.exe")

    def test_generic_close_falls_back_to_window_title_matching(self):
        with patch(
            "tools.executor.close_application_by_title",
            return_value={
                "success": True,
                "message": "Close request sent to 'My Custom App'.",
            },
        ) as close_by_title:
            result = self.executor.execute(
                "close_application",
                {"application": "My Custom App"},
            )

        self.assertTrue(result["success"])
        close_by_title.assert_called_once_with("my custom app")

    def test_generic_close_falls_back_when_mapped_process_has_no_window(self):
        with (
            patch(
                "tools.executor.close_windows_application",
                return_value={
                    "success": False,
                    "message": "No visible windows found.",
                },
            ),
            patch(
                "tools.executor.close_application_by_title",
                return_value={
                    "success": True,
                    "message": "Close request sent to 'Notepad'.",
                },
            ) as close_by_title,
        ):
            result = self.executor.execute(
                "close_application",
                {"application": "Notepad"},
            )

        self.assertTrue(result["success"])
        close_by_title.assert_called_once_with("notepad")

    def test_valid_website_is_opened(self):
        url = "https://example.com"
        with patch(
            "tools.executor.webbrowser.open",
            return_value=True,
        ) as open_browser:
            result = self.executor.execute("open_website", {"url": url})

        self.assertTrue(result["success"])
        open_browser.assert_called_once_with(url)

    def test_non_http_website_is_rejected(self):
        with patch("tools.executor.webbrowser.open") as open_browser:
            result = self.executor.execute(
                "open_website",
                {"url": "files:///C:/Windows/win.ini"},
            )

        self.assertFalse(result["success"])
        open_browser.assert_not_called()

    def test_unknown_tool_is_rejected(self):
        result = self.executor.execute("delete_everything", {})

        self.assertFalse(result["success"])
        self.assertIn("Unknown tool", result["error"])

    def test_unexpected_and_missing_arguments_are_rejected(self):
        unexpected = self.executor.execute(
            "open_application",
            {"application": "notepad", "command": "delete"},
        )
        missing = self.executor.execute("open_website", {})

        self.assertFalse(unexpected["success"])
        self.assertIn("Unexpected argument", unexpected["error"])
        self.assertFalse(missing["success"])
        self.assertIn("Missing required argument", missing["error"])


if __name__ == "__main__":
    unittest.main()
