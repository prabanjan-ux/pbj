from dataclasses import dataclass


# ==========================================================
# TOOL DEFINITION
# ==========================================================

@dataclass
class ToolDefinition:

    name: str
    description: str
    parameters: dict
    permission: str = "automatic"
    timeout: int = 15

    def to_ollama_format(self) -> dict:

        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters
            }
        }


# ==========================================================
# PROPERTY HELPER
# ==========================================================

def _property(
    value_type: str,
    description: str = "",
    **constraints
) -> dict:

    result = {
        "type": value_type
    }

    if description:
        result["description"] = description

    result.update(constraints)

    return result


# ==========================================================
# TOOL CREATION HELPER
# ==========================================================

def _tool(
    name: str,
    description: str,
    properties: dict | None = None,
    required: tuple[str, ...] = (),
    permission: str = "automatic",
    timeout: int = 15
) -> ToolDefinition:

    properties = properties or {}

    # Validate required parameters
    missing = set(required) - set(properties)

    if missing:
        raise ValueError(
            f"Undefined required parameters: {missing}"
        )

    if timeout <= 0:
        raise ValueError(
            "Timeout must be greater than zero."
        )

    return ToolDefinition(
        name=name,
        description=description,
        parameters={
            "type": "object",
            "properties": properties,
            "required": list(required),
            "additionalProperties": False
        },
        permission=permission,
        timeout=timeout
    )


# ==========================================================
# SYSTEM MONITORING TOOLS
# ==========================================================

def get_default_tools() -> list[ToolDefinition]:

    return [

        # --------------------------------------------------
        # 1. CPU MONITORING
        # --------------------------------------------------

        _tool(
            name="get_cpu_usage",
            description=(
                "Get CPU utilization, per-core usage, "
                "physical and logical core count, "
                "CPU frequency and available temperature readings."
            ),
            timeout=10
        ),

        # --------------------------------------------------
        # 2. MEMORY MONITORING
        # --------------------------------------------------

        _tool(
            name="get_memory_info",
            description=(
                "Get RAM and swap memory information, "
                "including total, used, available, free "
                "memory and utilization percentage."
            ),
            timeout=5
        ),

        # --------------------------------------------------
        # 3. STORAGE MONITORING
        # --------------------------------------------------

        _tool(
            name="get_storage_info",
            description=(
                "Get storage information for mounted disk partitions, "
                "including total, used, free space and utilization."
            ),
            timeout=10
        ),

        # --------------------------------------------------
        # 4. BATTERY MONITORING
        # --------------------------------------------------

        _tool(
            name="get_battery_info",
            description=(
                "Get battery percentage, charging status "
                "and estimated remaining battery time."
            ),
            timeout=5
        ),

        # --------------------------------------------------
        # 5. NETWORK MONITORING
        # --------------------------------------------------

        _tool(
            name="get_network_info",
            description=(
                "Get network interface information, IP addresses, "
                "connection status, upload and download statistics, "
                "and internet connectivity."
            ),
            timeout=10
        ),

        # --------------------------------------------------
        # 6. GPU MONITORING
        # --------------------------------------------------

        _tool(
            name="get_gpu_info",
            description=(
                "Get NVIDIA GPU information, including GPU utilization, "
                "temperature, VRAM usage, total VRAM and available VRAM."
            ),
            timeout=10
        ),

        # --------------------------------------------------
        # 7. SYSTEM INFORMATION
        # --------------------------------------------------

        _tool(
            name="get_system_info",
            description=(
                "Get computer information including operating system, "
                "OS version, hostname, processor, architecture, "
                "Python version, boot time and system uptime."
            ),
            timeout=5
        ),

        # --------------------------------------------------
        # 8. COMPLETE SYSTEM REPORT
        # --------------------------------------------------

        _tool(
            name="get_full_system_report",
            description=(
                "Get a complete computer health report combining "
                "CPU, memory, storage, battery, network, GPU "
                "and general system information."
            ),
            timeout=30
        ),

        # ==========================================================
        # APPLICATION MANAGEMENT TOOLS
        # ==========================================================

        _tool(
            name="launch_application",
            description=(
                "Launch a Windows application by name. Try configured direct "
                "launch entries first, then match installed apps in the Start "
                "menu, including Store apps."
            ),
            properties={
                "app_name": _property(
                    "string",
                    "Name of the application to launch."
                )
            },
            required=("app_name",),
            permission="automatic",
            timeout=10
        ),

        _tool(
            name="close_application",
            description=(
                "Request a graceful close of an application using its "
                "exact process name. Does not forcefully terminate processes."
            ),
            properties={
                "process_name": _property(
                    "string",
                    "Name of the application process."
                )
            },
            required=("process_name",),
            permission="confirmation",
            timeout=10
        ),

        _tool(
            name="close_application_by_title",
            description=(
                "Close a visible application window using its window title. "
                "If multiple windows match, request a more specific title."
            ),
            properties={
                "application_name": _property(
                    "string",
                    "Application window title."
                )
            },
            required=("application_name",),
            permission="confirmation",
            timeout=10
        ),

        _tool(
            name="is_application_running",
            description=(
                "Check whether an application is currently running "
                "using its exact process name."
            ),
            properties={
                "process_name": _property(
                    "string",
                    "Application process name, such as chrome.exe."
                )
            },
            required=("process_name",),
            permission="automatic",
            timeout=5
        ),

        _tool(
            name="discover_applications",
            description=(
                "Discover application shortcuts available in the "
                "Windows Start Menu. Discovery does not authorize launching."
            ),
            permission="automatic",
            timeout=15
        ),

        # ==========================================================
        # PROCESS MANAGEMENT TOOLS
        # ==========================================================

        _tool(
            name="find_processes",
            description=(
                "Find running processes by name. Supports exact "
                "and partial matching."
            ),
            properties={
                "process_name": _property(
                    "string",
                    "Process name to search for."
                ),
                "exact_match": _property(
                    "boolean",
                    "Whether to perform exact matching."
                )
            },
            required=("process_name",),
            permission="automatic",
            timeout=10
        ),

        _tool(
            name="list_processes",
            description=(
                "List currently running processes with PID, CPU usage "
                "and memory consumption, sorted by memory usage."
            ),
            properties={
                "limit": _property(
                    "integer",
                    "Maximum number of processes to return."
                )
            },
            permission="automatic",
            timeout=15
        ),

        _tool(
            name="search_process",
            description=(
                "Search for running processes by name "
                "and return matching process information."
            ),
            properties={
                "process_name": _property(
                    "string",
                    "Process name to search for."
                )
            },
            required=("process_name",),
            permission="automatic",
            timeout=10
        ),

        _tool(
            name="get_process_details",
            description=(
                "Get detailed information about a process, including "
                "PID, name, status, CPU usage, memory usage and creation time."
            ),
            properties={
                "pid": _property(
                    "integer",
                    "Process ID."
                )
            },
            required=("pid",),
            permission="automatic",
            timeout=10
        ),

        _tool(
            name="terminate_process",
            description=(
                "Terminate a process using its PID. Requires explicit "
                "user confirmation. Protected Windows processes cannot "
                "be terminated."
            ),
            properties={
                "pid": _property(
                    "integer",
                    "Process ID."
                ),
                "force": _property(
                    "boolean",
                    "Whether to forcefully terminate the process."
                )
            },
            required=("pid",),
            permission="restricted",
            timeout=10
        ),

        _tool(
            name="close_process",
            description=(
                "Close a process using its PID. Force termination "
                "requires explicit user confirmation."
            ),
            properties={
                "pid": _property(
                    "integer",
                    "Process ID."
                ),
                "force": _property(
                    "boolean",
                    "Whether to forcefully terminate the process."
                )
            },
            required=("pid",),
            permission="restricted",
            timeout=10
        ),

        # ==========================================================
        # CLIPBOARD MANAGEMENT TOOLS
        # ==========================================================

        # --------------------------------------------------
        # 1. COPY TO CLIPBOARD
        # --------------------------------------------------

        _tool(
            name="copy_to_clipboard",
            description=(
                "Copy text to the Windows clipboard. "
                "Replaces the existing clipboard content with new text."
            ),
            properties={
                "text": _property(
                    "string",
                    "Text content to copy to the clipboard."
                )
            },
            required=("text",),
            permission="automatic",
            timeout=5
        ),

        # --------------------------------------------------
        # 2. READ CLIPBOARD
        # --------------------------------------------------

        _tool(
            name="read_clipboard",
            description=(
                "Read and return the current text content "
                "stored in the Windows clipboard."
            ),
            permission="automatic",
            timeout=5
        ),

        # --------------------------------------------------
        # 3. CLEAR CLIPBOARD
        # --------------------------------------------------

        _tool(
            name="clear_clipboard",
            description=(
                "Clear the current Windows clipboard content."
            ),
            permission="confirmation",
            timeout=5
        ),


        # ==========================================================
        # KEYBOARD & TEXT INPUT TOOLS
        # ==========================================================

        # --------------------------------------------------
        # 1. TYPE TEXT
        # --------------------------------------------------

        _tool(
            name="type_text",
            description=(
                "Type the provided text into the currently focused "
                "application or input field using keyboard automation."
            ),
            properties={
                "text": _property(
                    "string",
                    "Text to type into the currently focused application."
                )
            },
            required=("text",),
            permission="confirmation",
            timeout=30
        ),

        # --------------------------------------------------
        # 2. PRESS KEY
        # --------------------------------------------------

        _tool(
            name="press_key",
            description=(
                "Press a single keyboard key such as Enter, Escape, "
                "Tab, Backspace, Space, or an arrow key."
            ),
            properties={
                "key": _property(
                    "string",
                    "Keyboard key to press."
                )
            },
            required=("key",),
            permission="automatic",
            timeout=5
        ),

        # --------------------------------------------------
        # 3. KEYBOARD SHORTCUT
        # --------------------------------------------------

        _tool(
            name="hotkey",
            description=(
                "Execute a keyboard shortcut using multiple keys "
                "such as Ctrl+C, Ctrl+V, Ctrl+A, Alt+Tab, "
                "Ctrl+Shift+Esc, or Win+D."
            ),
            properties={
                "keys": _property(
                    "array",
                    "List of keyboard keys to press together.",
                    items={
                        "type": "string"
                    },
                    minItems=1
                )
            },
            required=("keys",),
            permission="automatic",
            timeout=5
        ),

        # ==========================================================
# MOUSE AUTOMATION
# ==========================================================

_tool(
    name="move_mouse",
    description="Move the mouse pointer to specific screen coordinates.",
    properties={
        "x": _property("integer", "Horizontal screen coordinate."),
        "y": _property("integer", "Vertical screen coordinate."),
        "duration": _property("number", "Movement duration in seconds.")
    },
    required=("x", "y"),
    permission="automatic"
),

_tool(
    name="click_mouse",
    description="Click the mouse at specified coordinates or its current position.",
    properties={
        "x": _property("integer", "Horizontal coordinate."),
        "y": _property("integer", "Vertical coordinate."),
        "clicks": _property("integer", "Number of clicks."),
        "button": _property("string", "Mouse button: left, right, or middle.")
    },
    permission="confirmation"
),

_tool(
    name="double_click",
    description="Double-click at specified coordinates or current position.",
    properties={
        "x": _property("integer", "Horizontal coordinate."),
        "y": _property("integer", "Vertical coordinate.")
    },
    permission="automatic"
),

_tool(
    name="right_click",
    description="Right-click at specified coordinates or current position.",
    properties={
        "x": _property("integer", "Horizontal coordinate."),
        "y": _property("integer", "Vertical coordinate.")
    },
    permission="confirmation"
),

_tool(
    name="scroll_mouse",
    description="Scroll the mouse wheel up or down.",
    properties={
        "direction": _property("string", "Scroll direction: up or down."),
        "amount": _property("integer", "Number of scroll units.")
    },
    required=("direction",),
    permission="automatic"
),

_tool(
    name="drag_mouse",
    description="Drag the mouse from a starting position to an ending position.",
    properties={
        "start_x": _property("integer", "Starting horizontal coordinate."),
        "start_y": _property("integer", "Starting vertical coordinate."),
        "end_x": _property("integer", "Ending horizontal coordinate."),
        "end_y": _property("integer", "Ending vertical coordinate."),
        "duration": _property("number", "Drag duration in seconds.")
    },
    required=("start_x", "start_y", "end_x", "end_y"),
    permission="confirmation",
    timeout=15
),

_tool(
    name="get_mouse_position",
    description="Get the current mouse pointer coordinates.",
    permission="automatic"
),

# ==========================================================
# SCREENSHOT
# ==========================================================

_tool(
    name="take_screenshot",
    description=(
        "Capture the current desktop screen and save it as a PNG image. "
        "Returns the screenshot file path."
    ),
    permission="confirmation",
    timeout=15
),


# ==========================================================
# WINDOW MANAGEMENT
# ==========================================================

_tool(
    name="get_all_windows",
    description=(
        "Get a list of all currently open desktop windows, "
        "including their titles and window handles."
    ),
    permission="automatic"
),

_tool(
    name="get_active_window",
    description="Get the title of the currently active desktop window.",
    permission="automatic"
),

_tool(
    name="switch_window",
    description="Switch focus to an open window using its title.",
    properties={
        "title": _property("string", "Window title or partial title.")
    },
    required=("title",),
    permission="automatic"
),

_tool(
    name="minimize_window",
    description="Minimize an open window using its title.",
    properties={
        "title": _property("string", "Window title or partial title.")
    },
    required=("title",),
    permission="automatic"
),

_tool(
    name="maximize_window",
    description="Maximize an open window using its title.",
    properties={
        "title": _property("string", "Window title or partial title.")
    },
    required=("title",),
    permission="automatic"
),

_tool(
    name="restore_window",
    description="Restore a minimized or maximized window using its title.",
    properties={
        "title": _property("string", "Window title or partial title.")
    },
    required=("title",),
    permission="automatic"
),

_tool(
    name="minimize_active_window",
    description="Minimize the currently active desktop window.",
    permission="automatic"
),



# ==========================================================
# FILE & FOLDER MANAGEMENT
# ==========================================================

# -------------------- DIRECTORY NAVIGATION --------------------

_tool(
    name="list_directory",
    description="List files and folders inside a specified directory.",
    properties={
        "path": _property("string", "Directory path."),
        "include_hidden": _property("boolean", "Include hidden files and folders.")
    },
    permission="automatic"
),

_tool(
    name="get_current_directory",
    description="Get the user's home directory path.",
    permission="automatic"
),

_tool(
    name="read_file",
    description=(
        "Read a bounded amount of UTF-8 text from a file in PBJ's permitted "
        "directories. File contents are sensitive and stay on the local model."
    ),
    properties={
        "path": _property("string", "File path."),
        "max_bytes": _property(
            "integer",
            "Maximum bytes to read, from 1 to 65536.",
            minimum=1,
            maximum=65536,
        ),
    },
    required=("path",),
    permission="automatic",
    timeout=10,
),

_tool(
    name="get_file_info",
    description="Get detailed information about a file or folder.",
    properties={
        "path": _property("string", "File or folder path.")
    },
    required=("path",),
    permission="automatic"
),

_tool(
    name="get_folder_size",
    description="Calculate the total size of a folder and count its files.",
    properties={
        "path": _property("string", "Folder path."),
        "max_files": _property("integer", "Maximum number of files to scan.")
    },
    required=("path",),
    permission="automatic",
    timeout=30
),

# -------------------- FILE SEARCH --------------------

_tool(
    name="search_files",
    description="Search files and folders by name, extension, size, modification date and directory.",
    properties={
        "query": _property("string", "Name or partial name to search for."),
        "directory": _property("string", "Directory to search."),
        "extension": _property("string", "File extension such as pdf, py or txt."),
        "recursive": _property("boolean", "Search subdirectories."),
        "max_depth": _property("integer", "Maximum search depth."),
        "max_results": _property("integer", "Maximum number of results."),
        "min_size_bytes": _property("integer", "Minimum file size in bytes."),
        "max_size_bytes": _property("integer", "Maximum file size in bytes."),
        "modified_after": _property("number", "Unix timestamp lower modification-time limit."),
        "modified_before": _property("number", "Unix timestamp upper modification-time limit."),
        "include_folders": _property("boolean", "Include folders in results.")
    },
    permission="automatic",
    timeout=30
),

_tool(
    name="locate_item",
    description="Locate a file or folder by name across permitted directories.",
    properties={
        "name": _property("string", "File or folder name to locate."),
        "search_directories": _property(
            "array",
            "Directories to search.",
            items={"type": "string"}
        ),
        "extension": _property("string", "Optional file extension filter."),
        "max_results": _property("integer", "Maximum number of results.")
    },
    required=("name",),
    permission="automatic",
    timeout=30
),

_tool(
    name="find_empty_folders",
    description="Find empty folders inside a specified directory.",
    properties={
        "path": _property("string", "Root directory to inspect."),
        "max_depth": _property("integer", "Maximum directory traversal depth.")
    },
    required=("path",),
    permission="automatic",
    timeout=30
),

_tool(
    name="find_large_files",
    description="Find files larger than a specified size in a directory.",
    properties={
        "path": _property("string", "Directory to search."),
        "min_size_mb": _property("number", "Minimum file size in MB."),
        "max_results": _property("integer", "Maximum number of results.")
    },
    required=("path",),
    permission="automatic",
    timeout=30
),

_tool(
    name="find_old_files",
    description="Find files that have not been modified within a specified number of days.",
    properties={
        "path": _property("string", "Directory to search."),
        "days": _property("integer", "Minimum age in days."),
        "max_results": _property("integer", "Maximum number of results.")
    },
    required=("path",),
    permission="automatic",
    timeout=30
),

_tool(
    name="find_duplicates",
    description="Find duplicate files using file sizes and SHA-256 hashes.",
    properties={
        "path": _property("string", "Directory to scan."),
        "max_files": _property("integer", "Maximum number of files to scan.")
    },
    required=("path",),
    permission="automatic",
    timeout=60
),

# -------------------- OPEN FILES AND FOLDERS --------------------

_tool(
    name="open_file",
    description="Open a file using its default Windows application.",
    properties={
        "path": _property("string", "File path.")
    },
    required=("path",),
    permission="automatic"
),

_tool(
    name="open_file_with",
    description="Open a file using a specified installed application.",
    properties={
        "path": _property("string", "File path."),
        "application": _property("string", "Application executable or path.")
    },
    required=("path", "application"),
    permission="confirmation"
),

_tool(
    name="open_folder",
    description="Open a folder in Windows File Explorer.",
    properties={
        "path": _property("string", "Folder path.")
    },
    required=("path",),
    permission="automatic"
),

_tool(
    name="reveal_item",
    description="Open File Explorer and select a file, or open the folder itself.",
    properties={
        "path": _property("string", "File or folder path.")
    },
    required=("path",),
    permission="automatic"
),

# -------------------- CREATE FILES AND FOLDERS --------------------

_tool(
    name="create_file",
    description="Create a text file with optional content. Existing files require approval before overwriting.",
    properties={
        "path": _property("string", "Destination file path."),
        "content": _property("string", "Text content to write."),
        "overwrite": _property("boolean", "Whether to overwrite an existing file.")
    },
    required=("path",),
    permission="confirmation"
),

_tool(
    name="create_folder",
    description="Create a new folder at the specified path.",
    properties={
        "path": _property("string", "New folder path."),
        "exist_ok": _property("boolean", "Allow the folder to already exist.")
    },
    required=("path",),
    permission="confirmation"
),

_tool(
    name="create_nested_folders",
    description="Create a folder and all missing parent directories.",
    properties={
        "path": _property("string", "Nested folder path.")
    },
    required=("path",),
    permission="confirmation"
),

# -------------------- RENAME, MOVE, COPY AND DELETE --------------------

_tool(
    name="rename_item",
    description="Rename an existing file or folder.",
    properties={
        "path": _property("string", "Current file or folder path."),
        "new_name": _property("string", "New file or folder name.")
    },
    required=("path", "new_name"),
    permission="confirmation"
),

_tool(
    name="move_item",
    description="Move a file or folder to another permitted location.",
    properties={
        "source": _property("string", "Source file or folder path."),
        "destination": _property("string", "Destination path.")
    },
    required=("source", "destination"),
    permission="confirmation",
    timeout=30
),

_tool(
    name="copy_item",
    description="Copy a file or folder to another permitted location.",
    properties={
        "source": _property("string", "Source file or folder path."),
        "destination": _property("string", "Destination path.")
    },
    required=("source", "destination"),
    permission="confirmation",
    timeout=60
),

_tool(
    name="delete_item",
    description="Move a file or folder to the Windows Recycle Bin.",
    properties={
        "path": _property("string", "File or folder path to delete.")
    },
    required=("path",),
    permission="confirmation",
    timeout=30
),

# -------------------- FILE ORGANIZATION --------------------

_tool(
    name="organize_directory",
    description="Organize files into subfolders based on extensions or categories. Preview the plan before execution.",
    properties={
        "path": _property("string", "Directory to organize."),
        "mode": _property("string", "Organization mode: extension or category."),
        "preview_only": _property("boolean", "Preview without moving files."),
        "max_files": _property("integer", "Maximum number of files to organize.")
    },
    required=("path",),
    permission="confirmation",
    timeout=60
),

_tool(
    name="create_backup",
    description="Create a backup copy of a file or folder at a new destination.",
    properties={
        "source": _property("string", "Source file or folder."),
        "destination": _property("string", "Backup destination.")
    },
    required=("source", "destination"),
    permission="confirmation",
    timeout=60
),



# ==========================================================
# BROWSER MANAGEMENT
# ==========================================================

_tool(
    name="launch_browser",
    description=(
        "Launch PBJ's persistent Chromium browser using Playwright. "
        "Opens a visible browser window and restores the existing browser profile. "
        "If the browser is already running, it will not launch another instance."
    ),
    permission="automatic",
    timeout=30
),

_tool(
    name="close_browser",
    description=(
        "Close PBJ's managed Chromium browser and release Playwright resources. "
        "Use when the user explicitly asks to close the browser."
    ),
    permission="confirmation",
    timeout=15
),

_tool(
    name="browser_status",
    description=(
        "Check whether PBJ's managed browser is currently running. "
        "Returns the browser's running status."
    ),
    permission="automatic"
),

_tool(
    name="open_website",
    description=(
        "Open YouTube, Google, or an HTTP/HTTPS URL in Chrome, Edge, or the "
        "default browser. An optional query searches the selected site."
    ),
    properties={
        "browser": _property(
            "string",
            "Browser to use.",
            enum=["chrome", "edge", "default"],
        ),
        "site": _property(
            "string",
            "youtube, google, or an HTTP/HTTPS URL.",
        ),
        "query": _property("string", "Optional search text."),
    },
    required=("browser", "site"),
    permission="automatic",
    timeout=10,
),

    ]