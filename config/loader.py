import os
from pathlib import Path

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
        "wake_word": str,
        "language": str,
    },
}


def _validate_config(config):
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


def _parse_bool(value, variable_name):
    normalized_value = value.strip().lower()
    if normalized_value not in {"true", "false"}:
        raise ValueError(f"{variable_name} must be 'true' or 'false'.")
    return normalized_value == "true"


def load_config():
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
