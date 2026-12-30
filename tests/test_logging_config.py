import logging
import os
import stat
import tempfile
import unittest
from pathlib import Path

from core.logging_config import configure_logging


class LoggingConfigurationTests(unittest.TestCase):
    def setUp(self):
        self.root_logger = logging.getLogger()
        self.original_level = self.root_logger.level
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.addCleanup(self._restore_logging)

    def _restore_logging(self):
        for handler in self.root_logger.handlers[:]:
            if getattr(handler, "_pbj_logging_handler", False):
                self.root_logger.removeHandler(handler)
                handler.close()
        self.root_logger.setLevel(self.original_level)
        if hasattr(self.root_logger, "_pbj_logging_config"):
            del self.root_logger._pbj_logging_config

    def _settings(self, *, level="INFO", debug=False, max_bytes=1024, backup_count=2):
        return {
            "app": {"debug": debug},
            "logging": {
                "level": level,
                "directory": self.temp_dir.name,
                "filename": "pbj.log",
                "max_bytes": max_bytes,
                "backup_count": backup_count,
            },
        }

    def test_writes_info_and_filters_debug_by_configured_level(self):
        configure_logging(self._settings(), force=True)
        logger = logging.getLogger("pbj.test")

        logger.debug("filtered diagnostic")
        logger.info("startup event")
        for handler in self.root_logger.handlers:
            handler.flush()

        log_contents = (Path(self.temp_dir.name) / "pbj.log").read_text(
            encoding="utf-8"
        )
        self.assertIn("startup event", log_contents)
        self.assertNotIn("filtered diagnostic", log_contents)

    def test_debug_mode_enables_debug_records(self):
        configure_logging(self._settings(debug=True), force=True)
        logging.getLogger("pbj.test").debug("debug event")
        for handler in self.root_logger.handlers:
            handler.flush()

        log_contents = (Path(self.temp_dir.name) / "pbj.log").read_text(
            encoding="utf-8"
        )
        self.assertIn("debug event", log_contents)

    def test_rotates_file_at_configured_size(self):
        configure_logging(
            self._settings(max_bytes=100, backup_count=1),
            force=True,
        )
        logger = logging.getLogger("pbj.test")
        for _ in range(5):
            logger.info("rotation record %s", "x" * 60)
        for handler in self.root_logger.handlers:
            handler.flush()

        self.assertTrue((Path(self.temp_dir.name) / "pbj.log.1").exists())

    def test_repeated_configuration_does_not_duplicate_handlers(self):
        settings = self._settings()
        configure_logging(settings, force=True)
        handler_count = sum(
            getattr(handler, "_pbj_logging_handler", False)
            for handler in self.root_logger.handlers
        )

        configure_logging(settings)
        repeated_count = sum(
            getattr(handler, "_pbj_logging_handler", False)
            for handler in self.root_logger.handlers
        )

        self.assertEqual(repeated_count, handler_count)

    @unittest.skipIf(os.name == "nt", "POSIX file mode bits are not portable on Windows")
    def test_log_file_is_owner_read_write_only(self):
        configure_logging(self._settings(), force=True)
        logging.getLogger("pbj.test").info("private event")

        path = Path(self.temp_dir.name) / "pbj.log"
        self.assertEqual(
            stat.S_IMODE(path.stat().st_mode),
            stat.S_IRUSR | stat.S_IWUSR,
        )


if __name__ == "__main__":
    unittest.main()
