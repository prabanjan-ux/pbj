
from .manager import browser_manager
from .navigation import open_website

def launch_browser():
    return browser_manager.launch()

def close_browser():
    return browser_manager.close()

def get_browser_status():
    running = browser_manager.is_running()

    return {
        "running": running,
        "profile": str(browser_manager.profile_path)
    }