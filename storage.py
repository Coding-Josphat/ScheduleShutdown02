
# storage.py

import os
import math
import sqlite3
import time

from pathlib import Path
from contextlib import contextmanager
from typing import Generator

from models import Action, Preset, Schedule, ScheduleStatus


MAX_PRESET_SECONDS = 315_360_000


class StorageError(Exception):
    """Raised when a database operation fails."""


def get_database_path() -> Path:
    """Return the application database location."""

    local_app_data = os.environ.get("LOCALAPPDATA")

    if local_app_data:
        base_dir = Path(local_app_data)
    else:
        base_dir = Path.home() / ".local" / "share"

    app_dir = base_dir / "ShutdownScheduler"
    app_dir.mkdir(parents=True, exist_ok=True)

    return app_dir / "scheduler.db"


class Storage:

    def __init__(self, db_path: str | Path | None = None):
        self.db_path = Path(db_path or get_database_path())

        self.db_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        self.initialize()

    def _connect(self) -> sqlite3.Connection:

        connection = sqlite3.connect(
            self.db_path,
            timeout=10,
            isolation_level=None
        )

        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")

        return connection

    @contextmanager
    def _transaction(self) -> Generator[sqlite3.Connection, None, None]:
        """Run a write operation inside a transaction."""

        connection = self._connect()

        try:
            connection.execute("BEGIN IMMEDIATE")

            yield connection

            connection.commit()

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()

    def initialize(self) -> None:
        """Create database tables and indexes if necessary."""

        connection = self._connect()

        try:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS schedules (

                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    action TEXT NOT NULL
                        CHECK(action IN ('shutdown', 'restart')),

                    target_timestamp REAL NOT NULL,

                    created_at REAL NOT NULL,

                    status TEXT NOT NULL
                        CHECK(status IN (
                            'submitting',
                            'scheduled',
                            'cancelled',
                            'elapsed_unverified',
                            'failed',
                            'submission_unknown'
                        )),

                    resolved_at REAL,

                    error TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_schedule_history
                ON schedules(created_at DESC);

                CREATE INDEX IF NOT EXISTS idx_schedule_target
                ON schedules(target_timestamp);

                CREATE UNIQUE INDEX IF NOT EXISTS idx_one_active_schedule
                ON schedules(status)
                WHERE status IN (
                    'submitting',
                    'scheduled',
                    'submission_unknown'
                );

                CREATE TABLE IF NOT EXISTS presets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL
                        CHECK(length(trim(name)) BETWEEN 1 AND 40),
                    kind TEXT NOT NULL
                        CHECK(kind IN ('duration', 'clock')),
                    value_seconds INTEGER NOT NULL
                        CHECK(value_seconds >= 0),
                    position INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS app_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

            """)

        except sqlite3.Error as exc:
            raise StorageError(
                f"Database initialization failed: {exc}"
            ) from exc

        finally:
            connection.close()

        self._seed_default_presets()

    def _seed_default_presets(self) -> None:

        defaults = (
            ("30 min", "duration", 1800, 0),
            ("1 hour", "duration", 3600, 1),
            ("2 hours", "duration", 7200, 2),
            ("Midnight", "clock", 0, 3),
            ("12:30 AM", "clock", 1800, 4)
        )

        try:
            with self._transaction() as connection:
                seeded = connection.execute("""
                    SELECT value FROM app_settings
                    WHERE key = 'default_presets_seeded'
                """).fetchone()

                if seeded is not None:
                    return

                connection.executemany("""
                    INSERT INTO presets (
                        name, kind, value_seconds, position
                    )
                    VALUES (?, ?, ?, ?)
                """, defaults)

                connection.execute("""
                    INSERT INTO app_settings (key, value)
                    VALUES ('default_presets_seeded', '1')
                """)

        except sqlite3.Error as exc:
            raise StorageError(
                f"Default preset initialization failed: {exc}"
            ) from exc

    @staticmethod
    def _to_schedule(row: sqlite3.Row) -> Schedule:

        return Schedule(
            id=row["id"],
            action=Action(row["action"]),
            target_timestamp=row["target_timestamp"],
            created_at=row["created_at"],
            status=ScheduleStatus(row["status"]),
            resolved_at=row["resolved_at"],
            error=row["error"]
        )

    @staticmethod
    def _to_preset(row: sqlite3.Row) -> Preset:
        return Preset(
            id=row["id"],
            name=row["name"],
            kind=row["kind"],
            value_seconds=row["value_seconds"],
            position=row["position"]
        )

    @staticmethod
    def _validate_preset(name, kind, value_seconds):
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Preset name cannot be empty.")

        name = name.strip()
        if len(name) > 40:
            raise ValueError("Preset names must be 40 characters or fewer.")

        if kind not in ("duration", "clock"):
            raise ValueError("Preset type must be duration or clock.")

        if not isinstance(value_seconds, int):
            raise ValueError("Preset time must be a whole number of seconds.")

        maximum = MAX_PRESET_SECONDS if kind == "duration" else 86_399
        minimum = 1 if kind == "duration" else 0
        if not minimum <= value_seconds <= maximum:
            raise ValueError("Preset time is outside the permitted range.")

        return name

    def get_presets(self) -> list[Preset]:
        connection = self._connect()

        try:
            rows = connection.execute("""
                SELECT * FROM presets
                ORDER BY position, id
            """).fetchall()
            return [self._to_preset(row) for row in rows]

        except sqlite3.Error as exc:
            raise StorageError(
                f"Could not load presets: {exc}"
            ) from exc

        finally:
            connection.close()

    def create_preset(
        self,
        name: str,
        kind: str,
        value_seconds: int
    ) -> Preset:
        name = self._validate_preset(name, kind, value_seconds)

        try:
            with self._transaction() as connection:
                position = connection.execute("""
                    SELECT COALESCE(MAX(position), -1) + 1
                    FROM presets
                """).fetchone()[0]

                cursor = connection.execute("""
                    INSERT INTO presets (
                        name, kind, value_seconds, position
                    )
                    VALUES (?, ?, ?, ?)
                """, (name, kind, value_seconds, position))

                row = connection.execute("""
                    SELECT * FROM presets WHERE id = ?
                """, (cursor.lastrowid,)).fetchone()
                return self._to_preset(row)

        except sqlite3.Error as exc:
            raise StorageError(
                f"Could not create preset: {exc}"
            ) from exc

    def update_preset(
        self,
        preset_id: int,
        name: str,
        kind: str,
        value_seconds: int
    ) -> Preset:
        name = self._validate_preset(name, kind, value_seconds)

        try:
            with self._transaction() as connection:
                cursor = connection.execute("""
                    UPDATE presets
                    SET name = ?, kind = ?, value_seconds = ?
                    WHERE id = ?
                """, (name, kind, value_seconds, preset_id))

                if cursor.rowcount != 1:
                    raise StorageError("Preset not found.")

                row = connection.execute("""
                    SELECT * FROM presets WHERE id = ?
                """, (preset_id,)).fetchone()
                return self._to_preset(row)

        except sqlite3.Error as exc:
            raise StorageError(
                f"Could not update preset: {exc}"
            ) from exc

    def delete_preset(self, preset_id: int) -> None:

        try:
            with self._transaction() as connection:
                cursor = connection.execute("""
                    DELETE FROM presets WHERE id = ?
                """, (preset_id,))

                if cursor.rowcount != 1:
                    raise StorageError("Preset not found.")

        except sqlite3.Error as exc:
            raise StorageError(
                f"Could not delete preset: {exc}"
            ) from exc

    def create_schedule(
        self,
        action: Action,
        target_timestamp: float
    ) -> Schedule:
        """
        Reserve a schedule before submitting the OS command.

        The schedule initially enters SUBMITTING state.
        """

        try:
            action = Action(action)
        except ValueError as exc:
            raise ValueError("Unsupported schedule action.") from exc

        if not math.isfinite(target_timestamp):
            raise ValueError("Invalid target timestamp.")

        created_at = time.time()

        if target_timestamp <= created_at:
            raise ValueError("Target time must be in the future.")

        try:
            with self._transaction() as connection:

                cursor = connection.execute("""
                    INSERT INTO schedules (
                        action,
                        target_timestamp,
                        created_at,
                        status
                    )
                    VALUES (?, ?, ?, ?)
                """, (
                    action.value,
                    target_timestamp,
                    created_at,
                    ScheduleStatus.SUBMITTING.value
                ))

                row = connection.execute("""
                    SELECT * FROM schedules
                    WHERE id = ?
                """, (cursor.lastrowid,)).fetchone()

                return self._to_schedule(row)

        except sqlite3.IntegrityError as exc:
            raise StorageError(
                "Another schedule is already active or unresolved."
            ) from exc

        except sqlite3.Error as exc:
            raise StorageError(
                f"Could not create schedule: {exc}"
            ) from exc

    def activate_schedule(self, schedule_id: int) -> Schedule:
        """Mark a successfully submitted Windows command as scheduled."""

        return self._resolve_submission(
            schedule_id,
            ScheduleStatus.SCHEDULED
        )

    def mark_failed(
        self,
        schedule_id: int,
        error: str
    ) -> Schedule:
        """Record an unsuccessful scheduling operation."""

        return self._resolve_submission(
            schedule_id,
            ScheduleStatus.FAILED,
            error=error
        )

    def mark_submission_unknown(
        self,
        schedule_id: int,
        error: str
    ) -> Schedule:

        return self._resolve_submission(
            schedule_id,
            ScheduleStatus.SUBMISSION_UNKNOWN,
            error=error
        )

    def _resolve_submission(
        self,
        schedule_id: int,
        status: ScheduleStatus,
        error: str | None = None
    ) -> Schedule:

        with self._transaction() as connection:

            cursor = connection.execute("""
                UPDATE schedules
                SET status = ?,
                    resolved_at = ?,
                    error = ?
                WHERE id = ?
                  AND status = ?
            """, (
                status.value,
                time.time() if status in (
                    ScheduleStatus.FAILED,
                    ScheduleStatus.SUBMISSION_UNKNOWN
                ) else None,
                error,
                schedule_id,
                ScheduleStatus.SUBMITTING.value
            ))

            if cursor.rowcount != 1:
                raise StorageError(
                    "Schedule does not exist or is not awaiting submission."
                )

            row = connection.execute("""
                SELECT * FROM schedules
                WHERE id = ?
            """, (schedule_id,)).fetchone()

            return self._to_schedule(row)

    def mark_cancelled(self, schedule_id: int) -> Schedule:
        """Mark an active schedule as successfully cancelled."""

        return self._resolve_active_schedule(
            schedule_id,
            ScheduleStatus.CANCELLED
        )

    def mark_abort_failed(
        self,
        schedule_id: int,
        error: str
    ) -> Schedule:
        """Release a schedule whose Windows abort command failed."""

        with self._transaction() as connection:

            cursor = connection.execute("""
                UPDATE schedules
                SET status = ?,
                    resolved_at = ?,
                    error = ?
                WHERE id = ?
                  AND status = ?
            """, (
                ScheduleStatus.FAILED.value,
                time.time(),
                error,
                schedule_id,
                ScheduleStatus.SCHEDULED.value
            ))

            if cursor.rowcount != 1:
                raise StorageError(
                    "No matching active schedule was found."
                )

            row = connection.execute("""
                SELECT * FROM schedules
                WHERE id = ?
            """, (schedule_id,)).fetchone()

            return self._to_schedule(row)

    def mark_elapsed_unverified(
        self,
        schedule_id: int
    ) -> Schedule:
        """Record that the target time passed without verifying shutdown."""

        return self._resolve_active_schedule(
            schedule_id,
            ScheduleStatus.ELAPSED_UNVERIFIED
        )

    def _resolve_active_schedule(
        self,
        schedule_id: int,
        status: ScheduleStatus
    ) -> Schedule:

        with self._transaction() as connection:

            cursor = connection.execute("""
                UPDATE schedules
                SET status = ?,
                    resolved_at = ?
                WHERE id = ?
                  AND status = ?
            """, (
                status.value,
                time.time(),
                schedule_id,
                ScheduleStatus.SCHEDULED.value
            ))

            if cursor.rowcount != 1:
                raise StorageError(
                    "No matching active schedule was found."
                )

            row = connection.execute("""
                SELECT * FROM schedules
                WHERE id = ?
            """, (schedule_id,)).fetchone()

            return self._to_schedule(row)

    def get_active_schedule(self) -> Schedule | None:
        """Return the currently scheduled operation, if one exists."""

        connection = self._connect()

        try:
            row = connection.execute("""
                SELECT * FROM schedules
                WHERE status = ?
                ORDER BY created_at DESC
                LIMIT 1
            """, (
                ScheduleStatus.SCHEDULED.value,
            )).fetchone()

            return self._to_schedule(row) if row else None

        finally:
            connection.close()
    
    def get_unresolved_schedule(self) -> Schedule | None:
        """Return any schedule that still requires reconciliation."""

        connection = self._connect()

        try:
            row = connection.execute("""
                SELECT * FROM schedules
                WHERE status IN (?, ?, ?)
                ORDER BY created_at DESC
                LIMIT 1
            """, (
                ScheduleStatus.SUBMITTING.value,
                ScheduleStatus.SCHEDULED.value,
                ScheduleStatus.SUBMISSION_UNKNOWN.value
            )).fetchone()

            return self._to_schedule(row) if row else None

        finally:
            connection.close()    
    
    def get_schedule(self, schedule_id: int) -> Schedule | None:

        connection = self._connect()

        try:
            row = connection.execute("""
                SELECT * FROM schedules WHERE id = ?
            """, (schedule_id,)).fetchone()

            return self._to_schedule(row) if row else None

        finally:
            connection.close()

    def recover_interrupted_submissions(self) -> int:
        """
        Mark unfinished submissions as unknown after an app restart.

        We cannot know whether Windows accepted the command before
        the application stopped running.
        """

        with self._transaction() as connection:

            cursor = connection.execute("""
                UPDATE schedules
                SET status = ?,
                    resolved_at = ?,
                    error = ?
                WHERE status = ?
            """, (
                ScheduleStatus.SUBMISSION_UNKNOWN.value,
                time.time(),
                "Application stopped during command submission.",
                ScheduleStatus.SUBMITTING.value
            ))

            return cursor.rowcount

    def resolve_expired_schedules(
        self,
        now: float | None = None
    ) -> list[Schedule]:
        """
        Mark overdue schedules as elapsed_unverified.

        This does not establish that Windows actually shut down.
        """

        now = time.time() if now is None else now

        if not math.isfinite(now):
            raise ValueError("Invalid current timestamp.")

        with self._transaction() as connection:

            rows = connection.execute("""
                SELECT id FROM schedules
                WHERE status = ?
                  AND target_timestamp <= ?
            """, (
                ScheduleStatus.SCHEDULED.value,
                now
            )).fetchall()

            if not rows:
                return []

            ids = [row["id"] for row in rows]
            placeholders = ",".join("?" for _ in ids)

            connection.execute(f"""
                UPDATE schedules
                SET status = ?,
                    resolved_at = ?
                WHERE id IN ({placeholders})
            """, (
                ScheduleStatus.ELAPSED_UNVERIFIED.value,
                now,
                *ids
            ))

            updated_rows = connection.execute(f"""
                SELECT * FROM schedules
                WHERE id IN ({placeholders})
                ORDER BY created_at DESC
            """, ids).fetchall()

            return [
                self._to_schedule(row)
                for row in updated_rows
            ]

    def resolve_rebooted_schedules(
        self,
        boot_timestamp: float,
        now: float | None = None
    ) -> list[Schedule]:
        """Resolve active schedules created before the current system boot."""

        now = time.time() if now is None else now

        if not math.isfinite(boot_timestamp) or not math.isfinite(now):
            raise ValueError("Invalid system timestamp.")

        error = (
            "Windows restarted after this schedule was created. "
            "Whether the scheduled operation completed could not be verified."
        )

        with self._transaction() as connection:

            rows = connection.execute("""
                SELECT id FROM schedules
                WHERE status = ?
                  AND created_at < ?
            """, (
                ScheduleStatus.SCHEDULED.value,
                boot_timestamp
            )).fetchall()

            if not rows:
                return []

            ids = [row["id"] for row in rows]
            placeholders = ",".join("?" for _ in ids)

            connection.execute(f"""
                UPDATE schedules
                SET status = ?,
                    resolved_at = ?,
                    error = ?
                WHERE id IN ({placeholders})
            """, (
                ScheduleStatus.FAILED.value,
                now,
                error,
                *ids
            ))

            updated_rows = connection.execute(f"""
                SELECT * FROM schedules
                WHERE id IN ({placeholders})
                ORDER BY created_at DESC
            """, ids).fetchall()

            return [
                self._to_schedule(row)
                for row in updated_rows
            ]

    def get_history(self, limit: int = 20) -> list[Schedule]:
        """Return recently resolved schedules."""

        if not isinstance(limit, int) or limit < 1:
            raise ValueError("Limit must be a positive integer.")

        connection = self._connect()

        try:
            rows = connection.execute("""
                SELECT * FROM schedules
                WHERE status NOT IN (?, ?)
                ORDER BY COALESCE(resolved_at, created_at) DESC
                LIMIT ?
            """, (
                ScheduleStatus.SCHEDULED.value,
                ScheduleStatus.SUBMITTING.value,
                limit
            )).fetchall()

            return [
                self._to_schedule(row)
                for row in rows
            ]

        finally:
            connection.close()
    

    def mark_unknown_reconciled(self, schedule_id: int) -> Schedule:
        """Resolve an uncertain record after explicit user verification."""

        with self._transaction() as connection:

            cursor = connection.execute("""
                UPDATE schedules
                SET status = ?,
                    resolved_at = ?,
                    error = ?
                WHERE id = ?
                  AND status = ?
            """, (
                ScheduleStatus.CANCELLED.value,
                time.time(),
                "User independently verified that no Windows operation remains pending.",
                schedule_id,
                ScheduleStatus.SUBMISSION_UNKNOWN.value
            ))

            if cursor.rowcount != 1:
                raise StorageError(
                    "No matching uncertain schedule was found."
                )

            row = connection.execute("""
                SELECT * FROM schedules
                WHERE id = ?
            """, (schedule_id,)).fetchone()

            return self._to_schedule(row)

    