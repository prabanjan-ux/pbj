from .loader import load_config

settings = load_config()

APP_NAME = settings["app"]["name"]
APP_VERSION = settings["app"]["version"]

OLLAMA_HOST = settings["ollama"]["host"]
OLLAMA_MODEL = settings["ollama"]["model"]
OLLAMA_TIMEOUT = settings["ollama"]["timeout"]
OLLAMA_TEMPERATURE = settings["ollama"]["temperature"]
OLLAMA_NUM_CTX = settings["ollama"]["num_ctx"]
PROVIDER_SETTINGS = settings["providers"]

DATABASE_NAME = settings["database"]["name"]

LOG_LEVEL = settings["logging"]["level"]
LOG_DIRECTORY = settings["logging"]["directory"]

ASSISTANT_NAME = settings["assistant"]["name"]

__all__ = [
    "APP_NAME",
    "APP_VERSION",
    "ASSISTANT_NAME",
    "DATABASE_NAME",
    "LOG_DIRECTORY",
    "LOG_LEVEL",
    "OLLAMA_HOST",
    "OLLAMA_MODEL",
    "OLLAMA_NUM_CTX",
    "OLLAMA_TEMPERATURE",
    "OLLAMA_TIMEOUT",
    "PROVIDER_SETTINGS",
    "load_config",
    "settings",
]
