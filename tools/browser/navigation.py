import os
import shutil
import subprocess
import webbrowser
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


_BROWSER_PATHS = {
    "chrome": (
        ("PROGRAMFILES", r"Google\Chrome\Application\chrome.exe"),
        ("PROGRAMFILES(X86)", r"Google\Chrome\Application\chrome.exe"),
        ("LOCALAPPDATA", r"Google\Chrome\Application\chrome.exe"),
    ),
    "edge": (
        ("PROGRAMFILES(X86)", r"Microsoft\Edge\Application\msedge.exe"),
        ("PROGRAMFILES", r"Microsoft\Edge\Application\msedge.exe"),
        ("LOCALAPPDATA", r"Microsoft\Edge\Application\msedge.exe"),
    ),
}


def build_website_url(site: str, query: str | None = None) -> str:
    if not isinstance(site, str) or not site.strip():
        raise ValueError("A website name or URL is required.")

    site = site.strip()
    normalized = site.casefold()
    if normalized in {"youtube", "youtube.com"}:
        if query:
            return "https://www.youtube.com/results?" + urlencode(
                {"search_query": query}
            )
        return "https://www.youtube.com/"
    if normalized in {"google", "google.com"}:
        if query:
            return "https://www.google.com/search?" + urlencode({"q": query})
        return "https://www.google.com/"

    candidate = site if "://" in site else f"https://{site}"
    parts = urlsplit(candidate)
    if (
        parts.scheme.casefold() not in {"http", "https"}
        or not parts.hostname
        or parts.username is not None
        or parts.password is not None
        or any(character in candidate for character in "\r\n\t ")
    ):
        raise ValueError("Only valid HTTP and HTTPS URLs are allowed.")

    if query:
        parameters = parse_qsl(parts.query, keep_blank_values=True)
        parameters.append(("q", query))
        candidate = urlunsplit(
            (
                parts.scheme,
                parts.netloc,
                parts.path,
                urlencode(parameters),
                parts.fragment,
            )
        )
    return candidate


def _browser_executable(browser: str) -> str | None:
    executable_name = {
        "chrome": "chrome.exe",
        "edge": "msedge.exe",
    }[browser]
    found = shutil.which(executable_name)
    if found:
        return found

    for environment_name, relative_path in _BROWSER_PATHS[browser]:
        root = os.environ.get(environment_name)
        if not root:
            continue
        candidate = Path(root) / relative_path
        if candidate.is_file():
            return str(candidate)
    return None


def open_website(
    browser: str,
    site: str,
    query: str | None = None,
) -> dict:
    browser = browser.casefold().strip() if isinstance(browser, str) else ""
    if browser not in {"chrome", "edge", "default"}:
        return {
            "success": False,
            "message": "Browser must be chrome, edge, or default.",
        }

    try:
        url = build_website_url(site, query)
    except ValueError as error:
        return {"success": False, "message": str(error)}

    if browser == "default":
        if not webbrowser.open(url, new=2):
            return {
                "success": False,
                "message": "Windows could not open the URL in the default browser.",
            }
    else:
        executable = _browser_executable(browser)
        if executable is None:
            return {
                "success": False,
                "message": f"{browser.title()} is not installed.",
            }
        try:
            subprocess.Popen(
                [executable, url],
                shell=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError as error:
            return {
                "success": False,
                "message": f"Could not open the URL in {browser.title()}: {error}",
            }

    return {
        "success": True,
        "message": f"Opened {url} in {browser.title()}.",
        "url": url,
    }
