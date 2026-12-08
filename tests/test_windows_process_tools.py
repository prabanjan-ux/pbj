import unittest
from types import SimpleNamespace
from unittest.mock import patch

from tools.windows.applications import (
    close_application,
    close_application_by_title,
    is_application_running,
)
from tools.windows.processes import find_processes


class WindowsProcessToolTests(unittest.TestCase):
    def test_find_processes_supports_exact_and_partial_matching(self):
        processes = [
            SimpleNamespace(info={"pid": 10, "name": "notepad.exe"}),
            SimpleNamespace(info={"pid": 11, "name": "notepad++.exe"}),
        ]

        with patch(
            "tools.windows.processes.psutil.process_iter",
            return_value=processes,
        ):
            exact = find_processes("NOTEPAD.EXE", exact_match=True)
            partial = find_processes("notepad")

        self.assertEqual([process["pid"] for process in exact], [10])
        self.assertEqual([process["pid"] for process in partial], [10, 11])

    def test_application_running_check_uses_shared_exact_process_lookup(self):
        with patch(
            "tools.windows.processes.find_processes",
            return_value=[{"pid": 10, "name": "notepad.exe"}],
        ) as find:
            result = is_application_running("notepad.exe")

        self.assertTrue(result["running"])
        find.assert_called_once_with("notepad.exe", exact_match=True)

    def test_close_application_requests_windows_close_without_termination(self):
        with (
            patch(
                "tools.windows.processes.find_processes",
                return_value=[{"pid": 10, "name": "notepad.exe"}],
            ) as find,
            patch(
                "tools.windows.applications._request_window_close",
                return_value=[100],
            ) as request_close,
        ):
            result = close_application("notepad.exe")

        self.assertTrue(result["success"])
        find.assert_called_once_with("notepad.exe", exact_match=True)
        request_close.assert_called_once_with({10})

    def test_close_application_reports_when_no_visible_window_exists(self):
        with (
            patch(
                "tools.windows.processes.find_processes",
                return_value=[{"pid": 10, "name": "notepad.exe"}],
            ),
            patch(
                "tools.windows.applications._request_window_close",
                return_value=[],
            ),
        ):
            result = close_application("notepad.exe")

        self.assertFalse(result["success"])
        self.assertIn("no process was terminated", result["message"])

    def test_generic_close_sends_request_for_unique_title_match(self):
        with (
            patch(
                "tools.windows.applications._enumerate_visible_windows",
                return_value=[
                    {"handle": 100, "process_id": 10, "title": "My Custom App"},
                    {"handle": 101, "process_id": 11, "title": "Other Window"},
                ],
            ),
            patch(
                "tools.windows.applications._post_window_close",
                return_value=True,
            ) as post_close,
        ):
            result = close_application_by_title("custom app")

        self.assertTrue(result["success"])
        post_close.assert_called_once_with(100)

    def test_generic_close_refuses_ambiguous_window_titles(self):
        with (
            patch(
                "tools.windows.applications._enumerate_visible_windows",
                return_value=[
                    {"handle": 100, "process_id": 10, "title": "Project - Editor"},
                    {"handle": 101, "process_id": 11, "title": "Project - Browser"},
                ],
            ),
            patch(
                "tools.windows.applications._post_window_close"
            ) as post_close,
        ):
            result = close_application_by_title("project")

        self.assertFalse(result["success"])
        self.assertIn("More than one window matched", result["message"])
        post_close.assert_not_called()


if __name__ == "__main__":
    unittest.main()
