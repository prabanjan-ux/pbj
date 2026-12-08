
from .manager import browser_manager
from .foundation import (
    launch_browser,
    close_browser,
    get_browser_status
)

__all__ = [
    "browser_manager",
    "launch_browser",
    "close_browser",
    "get_browser_status"
]
