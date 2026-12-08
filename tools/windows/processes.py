import psutil


def find_processes(
    process_name: str,
    exact_match: bool = False,
) -> list:
    normalized_name = process_name.casefold().strip()
    if not normalized_name:
        return []

    results = []
    for process in psutil.process_iter(["pid", "name"]):
        try:
            name = process.info["name"]
            if not name:
                continue

            candidate = name.casefold()
            matches = (
                candidate == normalized_name
                if exact_match
                else normalized_name in candidate
            )
            if matches:
                results.append({
                    "pid": process.info["pid"],
                    "name": name,
                })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    return results


def list_processes(limit: int = 30) -> dict:
    """
    Return currently running processes.
    """

    processes = []

    for process in psutil.process_iter(
        ["pid", "name", "cpu_percent", "memory_info"]
    ):
        try:
            info = process.info

            memory = info["memory_info"]

            processes.append({
                "pid": info["pid"],
                "name": info["name"],
                "cpu_percent": info["cpu_percent"],
                "memory_mb": round(
                    memory.rss / (1024 * 1024), 2
                ) if memory else 0
            })

        except (
            psutil.NoSuchProcess,
            psutil.AccessDenied
        ):
            continue

    processes.sort(
        key=lambda x: x["memory_mb"],
        reverse=True
    )

    return {
        "success": True,
        "processes": processes[:limit],
        "total": len(processes)
    }


def search_process(process_name: str) -> dict:
    """
    Search for a running process by name.
    """

    results = find_processes(process_name)

    return {
        "success": True,
        "results": results,
        "count": len(results)
    }


def get_process_details(pid: int) -> dict:
    """
    Get detailed information about a process.
    """

    try:
        process = psutil.Process(pid)

        return {
            "success": True,
            "pid": pid,
            "name": process.name(),
            "status": process.status(),
            "cpu_percent": process.cpu_percent(interval=0.5),
            "memory_mb": round(
                process.memory_info().rss / (1024 * 1024), 2
            ),
            "created": process.create_time()
        }

    except psutil.NoSuchProcess:
        return {
            "success": False,
            "message": "Process does not exist."
        }

    except psutil.AccessDenied:
        return {
            "success": False,
            "message": "Access denied."
        }


def terminate_process(
    pid: int,
    confirm: bool = False,
    force: bool = False,
) -> dict:
    """
    Terminate a process after explicit confirmation.

    Does not terminate protected or critical Windows processes.
    """

    if not confirm:
        return {
            "success": False,
            "message": "Confirmation required."
        }

    return _terminate_process(pid, force=force)


def close_process(
    pid: int,
    confirm: bool = False,
    force: bool = False,
) -> dict:
    if force and not confirm:
        return {
            "success": False,
            "message": "Confirmation required for force termination."
        }

    return _terminate_process(pid, force=force)


def _terminate_process(pid: int, force: bool) -> dict:
    try:
        process = psutil.Process(pid)

        name = process.name().lower()

        protected_processes = {
            "system",
            "registry",
            "smss.exe",
            "csrss.exe",
            "wininit.exe",
            "winlogon.exe",
            "services.exe",
            "lsass.exe",
            "svchost.exe",
            "explorer.exe"
        }

        if name in protected_processes:
            return {
                "success": False,
                "message": "Termination of this protected process is blocked."
            }

        if force:
            process.kill()
        else:
            process.terminate()

        try:
            process.wait(timeout=3)
        except psutil.TimeoutExpired:
            if not force:
                return {
                    "success": False,
                    "message": "Process did not terminate within the timeout.",
                    "requires_confirmation": True,
                }

            process.kill()
            process.wait(timeout=3)

        return {
            "success": True,
            "message": f"Process {pid} terminated."
        }

    except psutil.NoSuchProcess:
        return {
            "success": False,
            "message": "Process not found."
        }

    except psutil.TimeoutExpired:
        return {
            "success": False,
            "message": "Process did not terminate within the timeout."
        }

    except psutil.AccessDenied:
        return {
            "success": False,
            "message": "Access denied."
        }