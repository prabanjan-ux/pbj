import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path


class _PrivateRotatingFileHandler(RotatingFileHandler):
    def _open(self):
        stream = super()._open()
        if os.name != "nt":
            os.chmod(self.baseFilename, 0o600)
        return stream


def configure_logging(settings=None, *, force=False):
    if settings is None:
        from config import settings as app_settings

        settings = app_settings

    logging_settings = settings["logging"]
    directory = Path(logging_settings["directory"])
    if not directory.is_absolute():
        from config.loader import BASE_DIR

        directory = BASE_DIR / directory

    log_path = directory / logging_settings["filename"]
    level_name = str(logging_settings["level"]).upper()
    level = getattr(logging, level_name, None)
    if not isinstance(level, int):
        raise ValueError(f"Invalid logging level: {level_name}")
    if settings.get("app", {}).get("debug"):
        level = logging.DEBUG

    max_bytes = logging_settings["max_bytes"]
    backup_count = logging_settings["backup_count"]
    if max_bytes <= 0 or backup_count < 0:
        raise ValueError("Logging rotation settings are invalid.")

    config_key = (
        str(log_path.resolve()),
        level,
        max_bytes,
        backup_count,
    )
    root_logger = logging.getLogger()
    if (
        not force
        and getattr(root_logger, "_pbj_logging_config", None) == config_key
    ):
        return root_logger

    for handler in root_logger.handlers[:]:
        if getattr(handler, "_pbj_logging_handler", False):
            root_logger.removeHandler(handler)
            handler.close()

    directory.mkdir(parents=True, exist_ok=True)
    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = _PrivateRotatingFileHandler(
        log_path,
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)
    file_handler._pbj_logging_handler = True
    root_logger.addHandler(file_handler)

    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.WARNING)
    console_handler.setFormatter(formatter)
    console_handler._pbj_logging_handler = True
    root_logger.addHandler(console_handler)

    root_logger.setLevel(level)
    root_logger._pbj_logging_config = config_key
    return root_logger
