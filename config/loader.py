import os
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import yaml
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

_REQUIRED_FIELDS = {
    "app": {
        "name": str,
        "version": str,
        "environment": str,
        "debug": bool,
    },
    "ollama": {
        "host": str,
        "model": str,
        "timeout": int,
        "temperature": float,
        "num_ctx": int,
    },
    "database": {
        "type": str,
        "name": str,
    },
    "logging": {
        "level": str,
        "directory": str,
        "filename": str,
        "max_bytes": int,
        "backup_count": int,
    },
    "assistant": {
        "name": str,
    },
    "providers": {
        "order": list,
        "planner_order": list,
        "worker_order": list,
        "timeout": int,
        "max_output_tokens": int,
        "temperature": float,
        "grok": dict,
        "gemini": dict,
        "ollama": dict,
        "quota": dict,
    },
}


def _validate_config(config: dict[str, Any]) -> None:
    if not isinstance(config, dict):
        raise ValueError("Configuration must be a YAML mapping.")

    for section_name, fields in _REQUIRED_FIELDS.items():
        section = config.get(section_name)
        if not isinstance(section, dict):
            raise ValueError(
                f"Configuration section '{section_name}' must be a mapping."
            )

        for field_name, expected_type in fields.items():
            value = section.get(field_name)
            if expected_type is int:
                valid_type = type(value) is int
            else:
                valid_type = isinstance(value, expected_type)

            if not valid_type:
                raise ValueError(
                    f"Configuration value '{section_name}.{field_name}' "
                    f"must be {expected_type.__name__}."
                )

    providers = config["providers"]
    for order_name in ("order", "planner_order", "worker_order"):
        order = providers[order_name]
        if not order or any(
            not isinstance(name, str)
            or name not in {"groq", "xai", "gemini", "ollama"}
            for name in order
        ):
            raise ValueError(
                f"providers.{order_name} must contain supported provider names."
            )
        if len(set(order)) != len(order):
            raise ValueError(f"providers.{order_name} cannot contain duplicates.")
        if "ollama" not in order:
            raise ValueError(
                f"providers.{order_name} must include the Ollama fallback."
            )
    if type(config["ollama"]["num_ctx"]) is not int or config["ollama"]["num_ctx"] <= 0:
        raise ValueError("ollama.num_ctx must be a positive integer.")
    if not 0 <= config["ollama"]["temperature"] <= 2:
        raise ValueError("ollama.temperature must be between 0 and 2.")
    if (
        type(providers["timeout"]) not in {int, float}
        or providers["timeout"] <= 0
    ):
        raise ValueError("providers.timeout must be positive.")
    if (
        type(providers["max_output_tokens"]) is not int
        or providers["max_output_tokens"] <= 0
    ):
        raise ValueError("providers.max_output_tokens must be a positive integer.")
    if (
        type(providers["temperature"]) not in {int, float}
        or not 0 <= providers["temperature"] <= 2
    ):
        raise ValueError("providers.temperature must be between 0 and 2.")

    for provider_name in ("gemini", "ollama"):
        provider = providers[provider_name]
        if not isinstance(provider.get("limits"), dict):
            raise ValueError(
                f"providers.{provider_name}.limits must be a mapping."
            )
        _validate_provider_limits(
            provider["limits"],
            f"providers.{provider_name}.limits",
        )

    grok = providers["grok"]
    if not isinstance(grok.get("api_key_env"), str) or not grok["api_key_env"]:
        raise ValueError("providers.grok.api_key_env must be a string.")
    if not isinstance(grok.get("groq"), dict) or not isinstance(
        grok.get("xai"), dict
    ):
        raise ValueError("providers.grok must define groq and xai routes.")
    for route_name in ("groq", "xai"):
        route = grok[route_name]
        if not isinstance(route.get("limits"), dict):
            raise ValueError(
                f"providers.grok.{route_name}.limits must be a mapping."
            )
        for field in ("base_url", "model"):
            if not isinstance(route.get(field), str) or not route[field]:
                raise ValueError(
                    f"providers.grok.{route_name}.{field} must be a string."
                )
        _validate_provider_limits(
            route["limits"],
            f"providers.grok.{route_name}.limits",
        )

    gemini = providers["gemini"]
    for field in ("api_key_env", "base_url", "model"):
        if not isinstance(gemini.get(field), str) or not gemini[field]:
            raise ValueError(f"providers.gemini.{field} must be a string.")
    if not isinstance(providers["quota"].get("database"), str):
        raise ValueError("providers.quota.database must be a string.")


def _validate_provider_limits(limits: dict[str, Any], location: str) -> None:
    for field in (
        "requests_per_minute",
        "requests_per_day",
        "tokens_per_minute",
        "tokens_per_day",
    ):
        value = limits.get(field)
        if value is not None and (type(value) is not int or value < 0):
            raise ValueError(f"{location}.{field} must be a non-negative integer or null.")
    reset_hour = limits.get("daily_reset_hour", 0)
    if type(reset_hour) is not int or not 0 <= reset_hour < 24:
        raise ValueError(f"{location}.daily_reset_hour must be between 0 and 23.")
    timezone_name = limits.get("daily_reset_timezone")
    if timezone_name is not None and not isinstance(timezone_name, str):
        raise ValueError(f"{location}.daily_reset_timezone must be a string or null.")
    if timezone_name:
        try:
            ZoneInfo(timezone_name)
        except ZoneInfoNotFoundError as error:
            raise ValueError(
                f"{location}.daily_reset_timezone is not a known timezone."
            ) from error


def _parse_bool(value: str, variable_name: str) -> bool:
    normalized_value = value.strip().lower()
    if normalized_value not in {"true", "false"}:
        raise ValueError(f"{variable_name} must be 'true' or 'false'.")
    return normalized_value == "true"


def load_config() -> dict[str, Any]:
    config_path = BASE_DIR / "config" / "settings.yaml"

    with config_path.open("r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    _validate_config(config)

    if "PBJ_ENV" in os.environ:
        config["app"]["environment"] = os.environ["PBJ_ENV"]

    if "PBJ_DEBUG" in os.environ:
        config["app"]["debug"] = _parse_bool(
            os.environ["PBJ_DEBUG"],
            "PBJ_DEBUG",
        )

    if "OLLAMA_HOST" in os.environ:
        config["ollama"]["host"] = os.environ["OLLAMA_HOST"]

    _validate_config(config)
    return config
