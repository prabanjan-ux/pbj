import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from tools.windows.applications import launch_application


class LaunchApplicationTests(unittest.TestCase):
    def _mock_start_apps(self, entries):
        return patch(
            "tools.windows.applications.subprocess.run",
            return_value=SimpleNamespace(stdout=json.dumps(entries)),
        )

    def test_allowlisted_application_launches_without_start_menu_lookup(self):
        with (
            patch(
                "tools.windows.applications.shutil.which",
                return_value=r"C:\Windows\System32\notepad.exe",
            ),
            patch("tools.windows.applications.subprocess.Popen") as popen,
            patch("tools.windows.applications.subprocess.run") as run,
        ):
            result = launch_application("Notepad")

        self.assertTrue(result["success"])
        self.assertIn("Notepad", result["message"])
        self.assertFalse(popen.call_args.kwargs["shell"])
        run.assert_not_called()

    def test_missing_allowlisted_executable_falls_back_to_start_menu(self):
        entries = [{"Name": "Notepad", "AppID": "Microsoft.WindowsNotepad"}]
        with (
            patch("tools.windows.applications.shutil.which", return_value=None),
            self._mock_start_apps(entries) as run,
            patch("tools.windows.applications.subprocess.Popen") as popen,
        ):
            result = launch_application("Notepad")

        self.assertTrue(result["success"])
        self.assertEqual(result["message"], "Opened Notepad.")
        self.assertEqual(
            popen.call_args.args[0],
            [
                "explorer.exe",
                "shell:AppsFolder\\Microsoft.WindowsNotepad",
            ],
        )
        self.assertFalse(popen.call_args.kwargs["shell"])
        powershell_args = run.call_args.args[0]
        self.assertFalse(run.call_args.kwargs["shell"])
        self.assertEqual(
            powershell_args[-1],
            "Get-StartApps | Select-Object Name, AppID | ConvertTo-Json -Compress",
        )
        self.assertNotIn("Notepad", " ".join(powershell_args))

    def test_exact_name_precedes_prefix_match_case_insensitively(self):
        entries = [
            {"Name": "Chrome Beta", "AppID": "Chrome.Beta"},
            {"Name": "cHrOmE", "AppID": "Chrome.Stable"},
        ]
        with (
            self._mock_start_apps(entries),
            patch("tools.windows.applications.subprocess.Popen") as popen,
        ):
            result = launch_application("chrome", allowed_applications={})

        self.assertTrue(result["success"])
        self.assertEqual(result["message"], "Opened cHrOmE.")
        self.assertEqual(
            popen.call_args.args[0][1],
            "shell:AppsFolder\\Chrome.Stable",
        )

    def test_prefix_precedes_contains_and_unsafe_shortcuts_are_skipped(self):
        entries = [
            {"Name": "Sticky Notes", "AppID": "Notes.App"},
            {"Name": "Uninstall Notepad", "AppID": "Notepad.Uninstall"},
            {"Name": "Notebook", "AppID": "Notebook.App"},
        ]
        with (
            self._mock_start_apps(entries),
            patch("tools.windows.applications.subprocess.Popen") as popen,
        ):
            result = launch_application("note", allowed_applications={})

        self.assertTrue(result["success"])
        self.assertEqual(result["message"], "Opened Notebook.")
        self.assertEqual(
            popen.call_args.args[0][1],
            "shell:AppsFolder\\Notebook.App",
        )

    def test_contains_match_is_used_when_no_exact_or_prefix_match_exists(self):
        entries = [{"Name": "Control Panel", "AppID": "ControlPanel.App"}]
        with (
            self._mock_start_apps(entries),
            patch("tools.windows.applications.subprocess.Popen") as popen,
        ):
            result = launch_application("panel", allowed_applications={})

        self.assertTrue(result["success"])
        self.assertEqual(result["message"], "Opened Control Panel.")
        self.assertEqual(
            popen.call_args.args[0][1],
            "shell:AppsFolder\\ControlPanel.App",
        )

    def test_uninstall_remove_and_repair_entries_are_never_opened(self):
        entries = [
            {"Name": "Uninstall App", "AppID": "App.Uninstall"},
            {"Name": "Remove App", "AppID": "App.Remove"},
            {"Name": "Repair App", "AppID": "App.Repair"},
        ]
        with (
            self._mock_start_apps(entries),
            patch("tools.windows.applications.subprocess.Popen") as popen,
        ):
            result = launch_application("App", allowed_applications={})

        self.assertFalse(result["success"])
        self.assertEqual(
            result["message"],
            "App is not installed or not in the Start menu.",
        )
        popen.assert_not_called()

    def test_no_match_uses_requested_name_in_not_found_message(self):
        with self._mock_start_apps([]):
            result = launch_application(
                "My Missing App",
                allowed_applications={},
            )

        self.assertFalse(result["success"])
        self.assertEqual(
            result["message"],
            "My Missing App is not installed or not in the Start menu.",
        )


if __name__ == "__main__":
    unittest.main()
