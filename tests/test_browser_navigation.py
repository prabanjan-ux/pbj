import unittest
from unittest.mock import patch

from tools.browser.navigation import build_website_url, open_website


class BrowserNavigationTests(unittest.TestCase):
    def test_builds_encoded_youtube_and_google_search_urls(self):
        self.assertEqual(
            build_website_url("youtube", "lofi & rain"),
            "https://www.youtube.com/results?search_query=lofi+%26+rain",
        )
        self.assertEqual(
            build_website_url("google", "PBJ assistant"),
            "https://www.google.com/search?q=PBJ+assistant",
        )

    def test_rejects_non_http_schemes_and_credentials(self):
        for value in ("javascript://alert(1)", "https://user:pass@example.com"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                build_website_url(value)

    def test_opens_in_requested_browser_without_shell_interpolation(self):
        with patch(
            "tools.browser.navigation._browser_executable",
            return_value=r"C:\Program Files\Chrome\chrome.exe",
        ), patch("tools.browser.navigation.subprocess.Popen") as popen:
            result = open_website(
                browser="chrome",
                site="youtube",
                query="lofi",
            )

        self.assertTrue(result["success"])
        self.assertEqual(
            popen.call_args.args[0],
            [
                r"C:\Program Files\Chrome\chrome.exe",
                "https://www.youtube.com/results?search_query=lofi",
            ],
        )
        self.assertFalse(popen.call_args.kwargs["shell"])

    def test_default_browser_uses_webbrowser_and_rejects_invalid_browser(self):
        with patch(
            "tools.browser.navigation.webbrowser.open",
            return_value=True,
        ) as open_browser:
            result = open_website("default", "https://example.com")

        self.assertTrue(result["success"])
        open_browser.assert_called_once_with("https://example.com", new=2)
        invalid = open_website("powershell", "https://example.com")
        self.assertFalse(invalid["success"])


if __name__ == "__main__":
    unittest.main()
