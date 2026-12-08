
import threading
from pathlib import Path
from playwright.sync_api import (
    sync_playwright,
    BrowserContext,
    Error as PlaywrightError
)

class BrowserManager:

    def __init__(self):
        self._playwright = None
        self._context: BrowserContext | None = None
        self._lock = threading.RLock()

        self.profile_path = (
            Path(__file__).resolve().parents[2]
            / "data"
            / "browser_profile"
        )

    def launch(self):
        with self._lock:
            if self.is_running():
                return {
                    "success": True,
                    "message": "Browser is already running."
                }

            try:
                self.profile_path.mkdir(
                    parents=True,
                    exist_ok=True
                )

                self._playwright = sync_playwright().start()

                self._context = (
                    self._playwright.chromium
                    .launch_persistent_context(
                        user_data_dir=str(self.profile_path),
                        headless=False,
                        viewport={
                            "width": 1366,
                            "height": 768
                        },
                        accept_downloads=False
                    )
                )

                # Create an initial tab if none exists.
                if not self._context.pages:
                    self._context.new_page()

                return {
                    "success": True,
                    "message": "PBJ browser launched."
                }

            except Exception as e:
                self.close()
                return {
                    "success": False,
                    "error": str(e)
                }

    def close(self):
        with self._lock:
            try:
                if self._context:
                    self._context.close()

            except PlaywrightError:
                pass

            finally:
                self._context = None

                if self._playwright:
                    try:
                        self._playwright.stop()
                    except PlaywrightError:
                        pass

                self._playwright = None

            return {
                "success": True,
                "message": "PBJ browser closed."
            }

    def is_running(self):
        with self._lock:
            if self._context is None:
                return False

            try:
                return not self._context.pages[0].is_closed() \
                    if self._context.pages else True

            except PlaywrightError:
                return False

    def get_context(self):
        if not self.is_running():
            raise RuntimeError(
                "PBJ browser is not running."
            )

        return self._context

# Shared browser manager
browser_manager = BrowserManager()