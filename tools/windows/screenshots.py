
import pyautogui
from pathlib import Path
from datetime import datetime

# Screenshot storage directory
SCREENSHOT_DIR = Path("data/screenshots")

def take_screenshot():
    """Capture the current desktop and save the screenshot."""

    try:
        # Create screenshot directory if it doesn't exist
        SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

        # Generate a unique filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"screenshot_{timestamp}.png"

        # Get the full files path
        file_path = SCREENSHOT_DIR / filename

        # Capture the screen
        screenshot = pyautogui.screenshot()

        # Save the screenshot
        screenshot.save(file_path)

        # Return actual saved location
        return {
            "success": True,
            "message": "Screenshot captured successfully.",
            "file_path": str(file_path.resolve())
        }

    except Exception as e:
        return {
            "success": False,
            "message": f"Could not capture screenshot: {e}",
            "file_path": None
        }