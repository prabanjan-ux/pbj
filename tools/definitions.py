from dataclasses import dataclass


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


def _property(value_type: str, description: str = "", **constraints) -> dict:
    result = {"type": value_type}
    if description:
        result["description"] = description
    result.update(constraints)
    return result


def _tool(
    name: str,
    description: str,
    properties: dict | None = None,
    required: tuple[str, ...] = (),
    permission: str = "automatic",
    timeout: int = 15,
) -> ToolDefinition:
    return ToolDefinition(
        name=name,
        description=description,
        parameters={
            "type": "object",
            "properties": properties or {},
            "required": list(required),
            "additionalProperties": False,
        },
        permission=permission,
        timeout=timeout,
    )


def get_default_tools() -> list[ToolDefinition]:
    string = lambda description="": _property("string", description)
    integer = lambda description="": _property("integer", description)
    number = lambda description="": _property("number", description)
    boolean = lambda description="": _property("boolean", description)
    confirmed = "confirmation"

    return [
        _tool(
            "get_system_info",
            "Get basic computer information, including operating system, CPU, and disk space.",
            timeout=10,
        ),
        _tool(
            "open_website",
            "Open a URL in the default browser only when the user explicitly "
            "asks for a website, link, or browser page. Do not use this for "
            "a named desktop application, even if it has a website.",
            {"url": string("Website URL")},
            ("url",),
            timeout=10,
        ),
        _tool(
            "open_application",
            "Launch an installed, allowlisted Windows application by name. "
            "Always use this when the user asks to open, run, or launch a "
            "named application, even if it also has a website. Pass the "
            "requested application name. Do not answer that no app tool is "
            "available without first trying this tool.",
            {"application": string("Application name")},
            ("application",),
            timeout=10,
        ),
        _tool(
            "close_application",
            "Close a running Windows application when the user explicitly "
            "asks to close, quit, or exit it. Pass the application name, "
            "not a process ID. If multiple windows match, ask the user to "
            "specify which one. Do not use this to close a browser tab.",
            {"application": string("Application name")},
            ("application",),
            timeout=10,
        ),
        _tool("get_current_time", "Get the current local date and time.", timeout=5),
        _tool("open_folder", "Open Downloads, Documents, or Desktop.",
              {"folder": string("Allowlisted folder name")}, ("folder",), permission=confirmed),

        # System monitoring
        _tool("get_detailed_system_info", "Get operating system, hostname, processor, Python version, boot time, and uptime."),
        _tool("get_cpu_usage", "Get CPU utilization, core count, frequency, and available temperature readings."),
        _tool("get_memory_info", "Get RAM and swap memory usage."),
        _tool("get_storage_info", "Get storage usage for mounted disk partitions."),
        _tool("get_battery_info", "Get battery percentage, charging status, and remaining time."),
        _tool("get_network_info", "Get network interface addresses, link status, and traffic counters."),
        _tool("get_gpu_info", "Get NVIDIA GPU utilization, temperature, and VRAM information."),
        _tool("get_full_system_report", "Get a combined report of CPU, memory, storage, battery, network, GPU, and system status."),

        # Browser
        _tool("launch_pbj_browser", "Launch the PBJ-managed browser.", permission=confirmed),
        _tool("close_pbj_browser", "Close the PBJ-managed browser and its tabs.", permission=confirmed),
        _tool("get_pbj_browser_status", "Check whether the PBJ-managed browser is running."),

        # Application and process information
        _tool(
            "is_application_running",
            "Check whether an application process is running by exact process name.",
            {"process_name": string("Exact process name, including extension when applicable")},
            ("process_name",),
        ),
        _tool("discover_applications", "List application shortcuts in the Windows Start Menu; discovery does not grant launch permission."),
        _tool("list_processes", "List running processes, sorted by memory use, up to the requested limit.",
              {"limit": integer("Maximum number of processes to return")}),
        _tool("search_process", "Search running processes by name.",
              {"process_name": string("Process name or partial name")}, ("process_name",)),
        _tool("get_process_details", "Get status, CPU, memory, and start time for a process ID.",
              {"pid": integer("Process ID")}, ("pid",)),
        _tool("terminate_process", "Terminate a process after explicit user confirmation; protected Windows processes remain blocked.",
              {"pid": integer("Process ID"), "force": boolean("Whether to force termination")},
              ("pid",), permission=confirmed),
        _tool("close_process", "Terminate a process after explicit user confirmation; protected Windows processes remain blocked.",
              {"pid": integer("Process ID"), "force": boolean("Whether to force termination")},
              ("pid",), permission=confirmed),

        # Windows and desktop interaction
        _tool("get_all_windows", "List visible windows and their titles."),
        _tool("get_active_window", "Get the title of the active window."),
        _tool("switch_window", "Bring a matching window to the foreground.",
              {"title": string("Window title or distinctive part of its title")}, ("title",), permission=confirmed),
        _tool("minimize_window", "Minimize a matching window.",
              {"title": string("Window title or distinctive part of its title")}, ("title",), permission=confirmed),
        _tool("maximize_window", "Maximize a matching window.",
              {"title": string("Window title or distinctive part of its title")}, ("title",), permission=confirmed),
        _tool("restore_window", "Restore a matching window.",
              {"title": string("Window title or distinctive part of its title")}, ("title",), permission=confirmed),
        _tool("minimize_active_window", "Minimize the active window.", permission=confirmed),
        _tool("type_text", "Type text into the currently focused application.",
              {"text": string("Text to type")}, ("text",), permission=confirmed),
        _tool("press_key", "Press a keyboard key in the currently focused application.",
              {"key": string("Key name")}, ("key",), permission=confirmed),
        _tool("hotkey", "Execute a keyboard shortcut in the currently focused application.",
              {"keys": _property("array", "Shortcut keys, for example [\"ctrl\", \"c\"]",
                                 items={"type": "string"})},
              ("keys",), permission=confirmed),
        _tool("move_mouse", "Move the mouse pointer to screen coordinates.",
              {"x": integer("Horizontal screen coordinate"), "y": integer("Vertical screen coordinate"),
               "duration": number("Movement duration in seconds")},
              ("x", "y"), permission=confirmed),
        _tool("click_mouse", "Click at screen coordinates, or click at the current pointer location when coordinates are omitted.",
              {"x": integer("Horizontal screen coordinate"), "y": integer("Vertical screen coordinate"),
               "clicks": integer("Number of clicks"), "button": string("Mouse button: left, right, or middle")},
              permission=confirmed),
        _tool("double_click", "Double-click at screen coordinates or the current pointer location.",
              {"x": integer("Horizontal screen coordinate"), "y": integer("Vertical screen coordinate")},
              permission=confirmed),
        _tool("right_click", "Right-click at screen coordinates or the current pointer location.",
              {"x": integer("Horizontal screen coordinate"), "y": integer("Vertical screen coordinate")},
              permission=confirmed),
        _tool("scroll_mouse", "Scroll the current window up or down.",
              {"direction": string("up or down"), "amount": integer("Scroll amount")},
              ("direction",), permission=confirmed),
        _tool("drag_mouse", "Drag the mouse from a start coordinate to an end coordinate.",
              {"start_x": integer(), "start_y": integer(), "end_x": integer(), "end_y": integer(),
               "duration": number("Drag duration in seconds")},
              ("start_x", "start_y", "end_x", "end_y"), permission=confirmed),
        _tool("get_mouse_position", "Get the current mouse pointer coordinates."),
        _tool("copy_to_clipboard", "Replace the clipboard contents with the supplied text.",
              {"text": string("Text to copy")}, ("text",), permission=confirmed),
        _tool("read_clipboard", "Read the current clipboard contents.", permission=confirmed),
        _tool("clear_clipboard", "Clear the current clipboard contents.", permission=confirmed),
        _tool("take_screenshot", "Capture the current desktop and save an image file.", permission=confirmed),

        # File management. File operations are confined to the configured allowed roots.
        _tool("get_current_directory", "Get the current user's home directory."),
        _tool("list_directory", "List files and folders in an allowed directory.",
              {"path": string("Directory path; defaults to the home directory"),
               "include_hidden": boolean("Include hidden entries")}),
        _tool("search_files", "Search an allowed directory by name, extension, size, and modified-time filters.",
              {"query": string("Optional name substring"), "directory": string("Search directory"),
               "extension": string("Optional file extension"), "recursive": boolean("Search subdirectories"),
               "max_depth": integer("Maximum recursive depth"), "max_results": integer("Maximum results"),
               "min_size_bytes": integer(), "max_size_bytes": integer(),
               "modified_after": number("Earliest modified-time timestamp"),
               "modified_before": number("Latest modified-time timestamp"),
               "include_folders": boolean("Include folders in results")}),
        _tool("locate_item", "Locate files or folders by name in allowed directories.",
              {"name": string("File or folder name"), "search_directories": _property("array", items={"type": "string"}),
               "extension": string("Optional file extension"), "max_results": integer("Maximum results")},
              ("name",)),
        _tool("open_file", "Open a file from an allowed directory with its default application.",
              {"path": string("File path")}, ("path",), permission=confirmed),
        _tool("open_file_with", "Open an allowed file using an installed application.",
              {"path": string("File path"), "application": string("Application executable or path")},
              ("path", "application"), permission=confirmed),
        _tool("open_managed_folder", "Open an allowed directory in File Explorer.",
              {"path": string("Directory path")}, ("path",), permission=confirmed),
        _tool("reveal_item", "Open File Explorer at an allowed item, selecting it when it is a file.",
              {"path": string("File or folder path")}, ("path",), permission=confirmed),
        _tool("create_file", "Create a file in an allowed directory; existing items are never overwritten.",
              {"path": string("File path"), "content": string("File contents")}, ("path",), permission=confirmed),
        _tool("create_folder", "Create a folder in an allowed directory.",
              {"path": string("Folder path"), "exist_ok": boolean("Allow the folder to already exist")},
              ("path",), permission=confirmed),
        _tool("create_nested_folders", "Create a folder and any missing parent folders in an allowed directory.",
              {"path": string("Folder path")}, ("path",), permission=confirmed),
        _tool("rename_item", "Rename an item in an allowed directory.",
              {"path": string("Existing item path"), "new_name": string("New file or folder name")},
              ("path", "new_name"), permission=confirmed),
        _tool("move_item", "Move an item within allowed directories; existing destinations are not overwritten.",
              {"source": string("Source path"), "destination": string("Destination path")},
              ("source", "destination"), permission=confirmed),
        _tool("copy_item", "Copy an item within allowed directories; existing destinations are not overwritten.",
              {"source": string("Source path"), "destination": string("Destination path")},
              ("source", "destination"), permission=confirmed),
        _tool("delete_item", "Move a file or folder to the Recycle Bin after confirmation.",
              {"path": string("File or folder path")}, ("path",), permission=confirmed),
        _tool("get_file_info", "Get metadata for an item in an allowed directory.",
              {"path": string("File or folder path")}, ("path",)),
        _tool("get_folder_size", "Calculate the total size of files in an allowed folder.",
              {"path": string("Folder path"), "max_files": integer("Maximum files to scan")},
              ("path",)),
        _tool("find_empty_folders", "Find empty folders under an allowed directory.",
              {"path": string("Folder path"), "max_depth": integer("Maximum recursive depth")},
              ("path",)),
        _tool("find_large_files", "Find the largest files above a size threshold in an allowed folder.",
              {"path": string("Folder path"), "min_size_mb": number("Minimum file size in MB"),
               "max_results": integer("Maximum results")}, ("path",)),
        _tool("find_old_files", "Find files not modified within the requested number of days.",
              {"path": string("Folder path"), "days": integer("Age in days"),
               "max_results": integer("Maximum results")}, ("path",)),
        _tool("find_duplicates", "Find files with matching SHA-256 hashes in an allowed folder.",
              {"path": string("Folder path"), "max_files": integer("Maximum files to scan")},
              ("path",)),
        _tool("preview_organize_directory", "Preview organizing immediate files into subfolders; this does not move files.",
              {"path": string("Folder path"), "mode": string("extension or category"),
               "max_files": integer("Maximum files to include")}, ("path",)),
        _tool("organize_directory", "Organize immediate files into extension or category folders after confirmation.",
              {"path": string("Folder path"), "mode": string("extension or category"),
               "max_files": integer("Maximum files to move")}, ("path",), permission=confirmed),
        _tool("create_backup", "Copy an item to a new destination within allowed directories.",
              {"source": string("Source path"), "destination": string("Backup destination")},
              ("source", "destination"), permission=confirmed),
    ]
