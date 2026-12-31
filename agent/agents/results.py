import json
from typing import Any


def observation_text(observation: dict[str, Any]) -> str:
    result = observation.get("result", {})
    if result.get("success") is False:
        nested = result.get("result")
        if isinstance(nested, dict):
            return nested.get("message") or nested.get("error") or str(nested)
        return result.get("message") or "Tool execution failed."

    data = result.get("result")
    if not isinstance(data, dict):
        return result.get("message") or str(data or result)

    if "content" in data and isinstance(data["content"], str):
        return data["content"]
    tool_name = observation.get("tool_name")
    if tool_name == "get_battery_info":
        if not data.get("available", True):
            return data.get("message", "No battery detected.")
        if "percentage" in data:
            charge_state = "charging" if data.get("charging") else "not charging"
            remaining = data.get("remaining_time")
            suffix = f"; {remaining} remaining" if remaining else ""
            return f"Battery is at {data['percentage']}% ({charge_state}){suffix}."
    if tool_name == "get_memory_info" and "ram" in data:
        ram = data["ram"]
        return (
            f"RAM: {ram['available_gb']:.2f} GB available of "
            f"{ram['total_gb']:.2f} GB total ({ram['usage_percent']:.1f}% used)."
        )
    if tool_name == "get_cpu_usage" and "cpu_usage_percent" in data:
        temperature = data.get("temperature")
        suffix = (
            f" Temperature: {temperature}."
            if temperature and temperature != "Not available"
            else ""
        )
        return (
            f"CPU usage: {data['cpu_usage_percent']:.1f}% "
            f"across {data.get('logical_cores', 'unknown')} logical cores."
            f"{suffix}"
        )
    if tool_name == "get_storage_info" and "partitions" in data:
        partitions = []
        for partition in data["partitions"]:
            partitions.append(
                f"{partition['mountpoint']}: "
                f"{partition['free_gb']:.2f} GB free of "
                f"{partition['total_gb']:.2f} GB "
                f"({partition['usage_percent']:.1f}% used)"
            )
        return "Storage - " + "; ".join(partitions)
    if tool_name == "get_network_info":
        internet = "connected" if data.get("internet_connected") else "not connected"
        return f"Network: internet {internet}; upload {data.get('total_upload_mb', 0):.2f} MB, download {data.get('total_download_mb', 0):.2f} MB."
    if tool_name == "get_system_info":
        return (
            f"System: {data.get('operating_system', 'Unknown OS')} "
            f"{data.get('os_release', '')} ({data.get('architecture', 'unknown architecture')}). "
            f"Computer: {data.get('hostname', 'unknown hostname')}. "
            f"Processor: {data.get('processor', 'unknown processor')}. "
            f"Python: {data.get('python_version', 'unknown')}. "
            f"Uptime: {data.get('uptime', 'unknown')}."
        )
    message = data.get("message")
    details = {
        key: value
        for key, value in data.items()
        if key not in {"success", "message"}
    }
    if message and not details:
        return str(message)
    if message:
        return f"{message} {json.dumps(details, ensure_ascii=False)}"
    return json.dumps(data, ensure_ascii=False)


def final_observations(observations: list[dict[str, Any]]) -> str:
    lines = []
    for observation in observations:
        label = observation.get("tool_name", "Action")
        text = observation_text(observation)
        if not text:
            continue
        lines.append(f"{label}: {text}")
    return "\n".join(lines)


def finish_result(
    state: Any,
    response: str,
    observations: list[dict[str, Any]],
    *,
    success: bool = True,
    cancelled: bool = False,
    status: str | None = None,
) -> dict[str, Any]:
    if cancelled:
        state.set_status("cancelled")
    elif success:
        state.set_final_response(response)
    else:
        state.set_status(status or "failed")
    return {
        "success": success,
        "cancelled": cancelled,
        "response": response,
        "iterations": state.iteration,
        "model_calls": state.model_calls,
        "actions": state.actions,
        "executed_tools": state.executed_tools,
        "observations": observations,
        "sensitive": state.sensitive,
        "state": state,
    }


def cancel_result(state: Any, observations: list[dict[str, Any]]) -> dict[str, Any]:
    return finish_result(
        state,
        "Task stopped by user.",
        observations,
        success=False,
        cancelled=True,
    )
