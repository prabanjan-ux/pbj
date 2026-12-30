import math
import re
import sqlite3
import threading
import time
from datetime import datetime, time as datetime_time, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Mapping
from zoneinfo import ZoneInfo

from .model_provider import QuotaExceeded


_HEADER_FIELDS = {
    "x-ratelimit-limit-requests": "remote_limit_requests",
    "x-ratelimit-remaining-requests": "remote_remaining_requests",
    "x-ratelimit-limit-tokens": "remote_limit_tokens",
    "x-ratelimit-remaining-tokens": "remote_remaining_tokens",
}


class QuotaManager:
    def __init__(
        self,
        database_path: str | Path,
        limits: Mapping[tuple[str, str], Mapping[str, Any]],
    ) -> None:
        self._database_path = str(database_path)
        if self._database_path != ":memory:":
            Path(self._database_path).parent.mkdir(
                parents=True,
                exist_ok=True,
            )
        self._limits = dict(limits)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(
            self._database_path,
            timeout=10,
            check_same_thread=False,
        )
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA busy_timeout = 10000")
        self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS provider_usage_events (
                id INTEGER PRIMARY KEY,
                provider TEXT NOT NULL,
                model TEXT NOT NULL,
                started_at REAL NOT NULL,
                input_tokens INTEGER NOT NULL,
                output_tokens INTEGER NOT NULL
            )
            """
        )
        self._db.execute(
            """
            CREATE INDEX IF NOT EXISTS provider_usage_window_idx
            ON provider_usage_events(provider, model, started_at)
            """
        )
        self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS provider_quota_state (
                provider TEXT NOT NULL,
                model TEXT NOT NULL,
                cooldown_until REAL,
                remote_limit_requests INTEGER,
                remote_remaining_requests INTEGER,
                remote_reset_requests_at REAL,
                remote_limit_tokens INTEGER,
                remote_remaining_tokens INTEGER,
                remote_reset_tokens_at REAL,
                PRIMARY KEY(provider, model)
            )
            """
        )
        self._db.commit()

    def close(self) -> None:
        with self._lock:
            self._db.close()

    def reserve(
        self,
        provider: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
    ) -> int:
        if min(input_tokens, output_tokens) < 0:
            raise ValueError("Token estimates cannot be negative.")
        now = time.time()
        limits = self._limits.get((provider, model), {})
        with self._lock, self._db:
            state = self._state(provider, model)
            if state["cooldown_until"] and state["cooldown_until"] > now:
                raise QuotaExceeded("provider is cooling down")

            total_tokens = input_tokens + output_tokens
            self._check_static_limits(provider, model, limits, now, total_tokens)
            self._check_remote_limits(state, now, total_tokens)
            cursor = self._db.execute(
                """
                INSERT INTO provider_usage_events
                    (provider, model, started_at, input_tokens, output_tokens)
                VALUES (?, ?, ?, ?, ?)
                """,
                (provider, model, now, input_tokens, output_tokens),
            )
            self._reserve_remote(state, provider, model, now, total_tokens)
            return int(cursor.lastrowid)

    def finish(
        self,
        reservation_id: int,
        provider: str,
        model: str,
        *,
        prompt_tokens: int | None = None,
        completion_tokens: int | None = None,
        headers: Mapping[str, str] | None = None,
        retry_after: str | None = None,
    ) -> None:
        now = time.time()
        with self._lock, self._db:
            if prompt_tokens is not None or completion_tokens is not None:
                self._db.execute(
                    """
                    UPDATE provider_usage_events
                    SET input_tokens = COALESCE(?, input_tokens),
                        output_tokens = COALESCE(?, output_tokens)
                    WHERE id = ?
                    """,
                    (prompt_tokens, completion_tokens, reservation_id),
                )
            if headers:
                self._update_from_headers(provider, model, headers, now)
            if retry_after is not None:
                delay = self.parse_retry_after(retry_after, now)
                if delay is not None:
                    self._db.execute(
                        """
                        INSERT INTO provider_quota_state
                            (provider, model, cooldown_until)
                        VALUES (?, ?, ?)
                        ON CONFLICT(provider, model) DO UPDATE SET
                            cooldown_until = excluded.cooldown_until
                        """,
                        (provider, model, now + delay),
                    )

    def usage(self) -> list[dict[str, Any]]:
        now = time.time()
        with self._lock, self._db:
            rows = self._db.execute(
                """
                SELECT DISTINCT provider, model FROM provider_usage_events
                UNION
                SELECT provider, model FROM provider_quota_state
                """
            ).fetchall()
            keys = {(row["provider"], row["model"]) for row in rows}
            keys.update(self._limits)
            reports = []
            for provider, model in sorted(keys):
                limits = self._limits.get((provider, model), {})
                minute = self._window_totals(provider, model, now - 60)
                day = self._window_totals(
                    provider,
                    model,
                    self._daily_window_start(limits, now),
                )
                state = self._state(provider, model)
                reports.append(
                    {
                        "provider": provider,
                        "model": model,
                        "requests_per_minute_used": minute[0],
                        "tokens_per_minute_used": minute[1],
                        "requests_per_day_used": day[0],
                        "tokens_per_day_used": day[1],
                        "requests_per_minute_limit": limits.get(
                            "requests_per_minute"
                        ),
                        "requests_per_day_limit": (
                            state["remote_limit_requests"]
                            if state["remote_limit_requests"] is not None
                            else limits.get("requests_per_day")
                        ),
                        "tokens_per_minute_limit": (
                            state["remote_limit_tokens"]
                            if state["remote_limit_tokens"] is not None
                            else limits.get("tokens_per_minute")
                        ),
                        "tokens_per_day_limit": limits.get("tokens_per_day"),
                        "requests_per_day_remaining": state[
                            "remote_remaining_requests"
                        ],
                        "tokens_per_minute_remaining": state[
                            "remote_remaining_tokens"
                        ],
                        "cooldown_seconds": max(
                            0,
                            int((state["cooldown_until"] or 0) - now),
                        ),
                    }
                )
            return reports

    def _check_static_limits(
        self,
        provider: str,
        model: str,
        limits: Mapping[str, Any],
        now: float,
        estimated_tokens: int,
    ) -> None:
        minute_requests, minute_tokens = self._window_totals(
            provider,
            model,
            now - 60,
        )
        day_requests, day_tokens = self._window_totals(
            provider,
            model,
            self._daily_window_start(limits, now),
        )
        checks = (
            ("requests_per_minute", minute_requests, 1),
            ("requests_per_day", day_requests, 1),
            ("tokens_per_minute", minute_tokens, estimated_tokens),
            ("tokens_per_day", day_tokens, estimated_tokens),
        )
        for field, used, requested in checks:
            limit = limits.get(field)
            if limit is not None and used + requested > limit:
                raise QuotaExceeded(f"{field} limit reached")

    def _check_remote_limits(
        self,
        state: sqlite3.Row,
        now: float,
        estimated_tokens: int,
    ) -> None:
        requests_remaining = state["remote_remaining_requests"]
        requests_reset = state["remote_reset_requests_at"]
        if (
            requests_remaining is not None
            and requests_remaining <= 0
            and requests_reset is not None
            and requests_reset > now
        ):
            raise QuotaExceeded("provider request limit reached")

        tokens_remaining = state["remote_remaining_tokens"]
        tokens_reset = state["remote_reset_tokens_at"]
        if (
            tokens_remaining is not None
            and estimated_tokens > tokens_remaining
            and tokens_reset is not None
            and tokens_reset > now
        ):
            raise QuotaExceeded("provider token limit reached")

    def _reserve_remote(
        self,
        state: sqlite3.Row,
        provider: str,
        model: str,
        now: float,
        estimated_tokens: int,
    ) -> None:
        updates: dict[str, int] = {}
        if (
            state["remote_remaining_requests"] is not None
            and state["remote_reset_requests_at"] is not None
            and state["remote_reset_requests_at"] > now
        ):
            updates["remote_remaining_requests"] = max(
                0,
                state["remote_remaining_requests"] - 1,
            )
        if (
            state["remote_remaining_tokens"] is not None
            and state["remote_reset_tokens_at"] is not None
            and state["remote_reset_tokens_at"] > now
        ):
            updates["remote_remaining_tokens"] = max(
                0,
                state["remote_remaining_tokens"] - estimated_tokens,
            )
        if updates:
            assignments = ", ".join(f"{name} = ?" for name in updates)
            self._db.execute(
                f"""
                UPDATE provider_quota_state SET {assignments}
                WHERE provider = ? AND model = ?
                """,
                list(updates.values()) + [provider, model],
            )

    def _window_totals(
        self,
        provider: str,
        model: str,
        start: float,
    ) -> tuple[int, int]:
        row = self._db.execute(
            """
            SELECT COUNT(*) AS requests,
                   COALESCE(SUM(input_tokens + output_tokens), 0) AS tokens
            FROM provider_usage_events
            WHERE provider = ? AND model = ? AND started_at >= ?
            """,
            (provider, model, start),
        ).fetchone()
        return int(row["requests"]), int(row["tokens"])

    @staticmethod
    def _daily_window_start(limits: Mapping[str, Any], now: float) -> float:
        zone_name = limits.get("daily_reset_timezone")
        if not zone_name:
            return now - 86400
        zone = ZoneInfo(zone_name)
        local_now = datetime.fromtimestamp(now, zone)
        reset_time = datetime_time(
            hour=int(limits.get("daily_reset_hour", 0)),
            tzinfo=zone,
        )
        boundary = datetime.combine(local_now.date(), reset_time)
        if local_now < boundary:
            boundary -= timedelta(days=1)
        return boundary.timestamp()

    def _state(self, provider: str, model: str) -> sqlite3.Row:
        self._db.execute(
            """
            INSERT OR IGNORE INTO provider_quota_state(provider, model)
            VALUES (?, ?)
            """,
            (provider, model),
        )
        return self._db.execute(
            """
            SELECT * FROM provider_quota_state WHERE provider = ? AND model = ?
            """,
            (provider, model),
        ).fetchone()

    def _update_from_headers(
        self,
        provider: str,
        model: str,
        headers: Mapping[str, str],
        now: float,
    ) -> None:
        normalized = {key.lower(): value for key, value in headers.items()}
        self._state(provider, model)
        updates: dict[str, Any] = {}
        for header, field in _HEADER_FIELDS.items():
            value = self._nonnegative_int(normalized.get(header))
            if value is not None:
                updates[field] = value
        for suffix, field in (
            ("requests", "remote_reset_requests_at"),
            ("tokens", "remote_reset_tokens_at"),
        ):
            delay = self.parse_duration(
                normalized.get(f"x-ratelimit-reset-{suffix}")
            )
            if delay is not None:
                updates[field] = now + delay
        if updates:
            assignments = ", ".join(f"{name} = ?" for name in updates)
            values = list(updates.values()) + [provider, model]
            self._db.execute(
                f"""
                UPDATE provider_quota_state SET {assignments}
                WHERE provider = ? AND model = ?
                """,
                values,
            )

    @staticmethod
    def _nonnegative_int(value: str | None) -> int | None:
        if value is None:
            return None
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            return None
        return parsed if parsed >= 0 else None

    @staticmethod
    def parse_duration(value: str | None) -> float | None:
        if not value:
            return None
        try:
            parsed = float(value)
            return max(0.0, parsed) if math.isfinite(parsed) else None
        except ValueError:
            pass

        units = {"ms": 0.001, "s": 1, "m": 60, "h": 3600, "d": 86400}
        pieces = re.findall(r"(\d+(?:\.\d+)?)(ms|s|m|h|d)", value)
        if not pieces or "".join(number + unit for number, unit in pieces) != value:
            return None
        return sum(float(number) * units[unit] for number, unit in pieces)

    @classmethod
    def parse_retry_after(cls, value: str, now: float) -> float | None:
        delay = cls.parse_duration(value)
        if delay is not None:
            return delay
        try:
            retry_at = parsedate_to_datetime(value)
        except (TypeError, ValueError, OverflowError):
            return None
        if retry_at.tzinfo is None:
            retry_at = retry_at.replace(tzinfo=timezone.utc)
        return max(0.0, retry_at.timestamp() - now)
