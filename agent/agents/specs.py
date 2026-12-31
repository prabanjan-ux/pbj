from dataclasses import dataclass


@dataclass(frozen=True)
class WorkerSpec:
    name: str
    description: str
    prompt_file: str
    tools: tuple[str, ...]


WORKERS = (
    WorkerSpec(
        "system",
        "Reads computer health, hardware and home-directory information.",
        "system.txt",
        (
            "get_cpu_usage",
            "get_memory_info",
            "get_storage_info",
            "get_battery_info",
            "get_network_info",
            "get_gpu_info",
            "get_system_info",
            "get_full_system_report",
            "get_current_directory",
            "get_folder_size",
        ),
    ),
    WorkerSpec(
        "apps_processes",
        "Launches approved or installed apps and inspects or manages processes.",
        "apps_processes.txt",
        (
            "launch_application",
            "close_application",
            "close_application_by_title",
            "is_application_running",
            "discover_applications",
            "find_processes",
            "list_processes",
            "search_process",
            "get_process_details",
            "terminate_process",
            "close_process",
            "open_file_with",
        ),
    ),
    WorkerSpec(
        "file_reading",
        "Lists, searches, inspects, opens, and reads files in permitted folders.",
        "file_reading.txt",
        (
            "read_file",
            "list_directory",
            "get_file_info",
            "search_files",
            "locate_item",
            "find_empty_folders",
            "find_large_files",
            "find_old_files",
            "find_duplicates",
            "open_file",
            "open_folder",
            "reveal_item",
        ),
    ),
    WorkerSpec(
        "file_changes",
        "Creates, organizes, backs up, copies, moves, renames, and deletes files.",
        "file_changes.txt",
        (
            "create_file",
            "create_folder",
            "create_nested_folders",
            "rename_item",
            "move_item",
            "copy_item",
            "delete_item",
            "organize_directory",
            "create_backup",
        ),
    ),
    WorkerSpec(
        "windows",
        "Inspects and manages visible Windows desktop windows.",
        "windows.txt",
        (
            "get_all_windows",
            "get_active_window",
            "switch_window",
            "minimize_window",
            "maximize_window",
            "restore_window",
            "minimize_active_window",
        ),
    ),
    WorkerSpec(
        "input",
        "Uses mouse, keyboard, and screenshot tools when explicitly requested.",
        "input.txt",
        (
            "type_text",
            "press_key",
            "hotkey",
            "move_mouse",
            "click_mouse",
            "double_click",
            "right_click",
            "scroll_mouse",
            "drag_mouse",
            "get_mouse_position",
            "take_screenshot",
        ),
    ),
    WorkerSpec(
        "clipboard",
        "Copies, reads, and clears Windows clipboard text.",
        "clipboard.txt",
        ("copy_to_clipboard", "read_clipboard", "clear_clipboard"),
    ),
    WorkerSpec(
        "browser",
        "Manages PBJ's browser or opens YouTube, Google, and HTTP/HTTPS sites.",
        "browser.txt",
        ("launch_browser", "close_browser", "browser_status", "open_website"),
    ),
)

WORKER_BY_NAME = {worker.name: worker for worker in WORKERS}
WORKER_BY_TOOL = {
    tool_name: worker.name
    for worker in WORKERS
    for tool_name in worker.tools
}

if sum(len(worker.tools) for worker in WORKERS) != len(WORKER_BY_TOOL):
    raise ValueError("A tool is assigned to more than one worker.")

