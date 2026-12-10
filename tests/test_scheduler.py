
# tests/test_scheduler.py

import tempfile
import time
import unittest

from pathlib import Path

from engine import (
    ShutdownEngine,
    EngineError,
    CommandOutcomeUnknown
)
from models import Action, ScheduleStatus
from storage import Storage
from scheduler import Scheduler, SchedulerError


class SchedulerTests(unittest.TestCase):

    def setUp(self):

        self.temp_dir = tempfile.TemporaryDirectory()

        db_path = Path(self.temp_dir.name) / "test.db"

        self.storage = Storage(db_path)

        self.commands = []

        def mock_runner(command):
            self.commands.append(tuple(command))

        self.engine = ShutdownEngine(
            command_runner=mock_runner
        )

        self.scheduler = Scheduler(
            engine=self.engine,
            storage=self.storage
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_schedule_success(self):

        target = time.time() + 300

        schedule = self.scheduler.schedule(
            target,
            Action.SHUTDOWN
        )

        self.assertEqual(
            schedule.status,
            ScheduleStatus.SCHEDULED
        )

        self.assertEqual(
            schedule.action,
            Action.SHUTDOWN
        )

        self.assertIsNotNone(
            self.storage.get_active_schedule()
        )

        self.assertEqual(
            self.commands[0][:3],
            ("shutdown.exe", "/s", "/t")
        )

    def test_schedule_failure(self):

        def failing_runner(command):
            raise EngineError("Simulated OS rejection")

        engine = ShutdownEngine(
            command_runner=failing_runner
        )

        scheduler = Scheduler(engine, self.storage)

        with self.assertRaises(SchedulerError):
            scheduler.schedule(
                time.time() + 300,
                Action.SHUTDOWN
            )

        history = self.storage.get_history()

        self.assertEqual(
            history[0].status,
            ScheduleStatus.FAILED
        )

        self.assertIsNone(
            self.storage.get_active_schedule()
        )

    def test_unknown_command_outcome(self):

        def timeout_runner(command):
            raise CommandOutcomeUnknown("Simulated timeout")

        engine = ShutdownEngine(
            command_runner=timeout_runner
        )

        scheduler = Scheduler(engine, self.storage)

        with self.assertRaises(SchedulerError):
            scheduler.schedule(
                time.time() + 300,
                Action.RESTART
            )

        unresolved = self.storage.get_unresolved_schedule()

        assert unresolved is not None
        self.assertEqual(
            unresolved.status,
            ScheduleStatus.SUBMISSION_UNKNOWN
        )

        assert unresolved.error is not None
        self.assertIn(
            "Simulated timeout",
            unresolved.error
        )

    def test_abort_success(self):

        self.scheduler.schedule(
            time.time() + 300,
            Action.SHUTDOWN
        )

        cancelled = self.scheduler.abort()

        self.assertEqual(
            cancelled.status,
            ScheduleStatus.CANCELLED
        )

        self.assertEqual(
            self.commands[-1],
            ("shutdown.exe", "/a")
        )

        self.assertIsNone(
            self.storage.get_active_schedule()
        )

    def test_abort_without_active_schedule(self):

        with self.assertRaises(SchedulerError):
            self.scheduler.abort()

        self.assertEqual(self.commands, [])

    def test_abort_failure_releases_local_schedule(self):

        self.scheduler.schedule(
            time.time() + 300,
            Action.SHUTDOWN
        )

        def failing_runner(command):
            raise EngineError("No shutdown was in progress.")

        self.scheduler.engine = ShutdownEngine(
            command_runner=failing_runner
        )

        with self.assertRaisesRegex(
            SchedulerError,
            "saved schedule was cleared"
        ):
            self.scheduler.abort()

        self.assertIsNone(self.storage.get_active_schedule())
        history = self.storage.get_history()
        self.assertEqual(history[0].status, ScheduleStatus.FAILED)
        self.assertEqual(
            history[0].error,
            "No shutdown was in progress."
        )

    def test_startup_recovery(self):

        schedule = self.storage.create_schedule(
            Action.SHUTDOWN,
            time.time() + 300
        )

        result = self.scheduler.recover()

        self.assertEqual(
            result["interrupted_count"],
            1
        )

        self.assertEqual(
            result["unresolved_schedule"].id,
            schedule.id
        )

        self.assertEqual(
            result["unresolved_schedule"].status,
            ScheduleStatus.SUBMISSION_UNKNOWN
        )

    def test_recovery_resolves_schedule_after_system_reboot(self):

        schedule = self.scheduler.schedule(
            time.time() + 300,
            Action.SHUTDOWN
        )
        boot_timestamp = schedule.created_at + 30

        result = self.scheduler.recover(
            now=boot_timestamp + 1,
            boot_timestamp=boot_timestamp
        )

        self.assertEqual(
            result["rebooted_schedules"][0].id,
            schedule.id
        )
        self.assertEqual(
            result["rebooted_schedules"][0].status,
            ScheduleStatus.FAILED
        )
        self.assertIn(
            "could not be verified",
            result["rebooted_schedules"][0].error
        )
        self.assertIsNone(self.storage.get_active_schedule())
        self.assertIsNone(result["unresolved_schedule"])

    def test_recovery_keeps_schedule_from_current_boot(self):

        schedule = self.scheduler.schedule(
            time.time() + 300,
            Action.SHUTDOWN
        )

        result = self.scheduler.recover(
            boot_timestamp=schedule.created_at - 1
        )

        self.assertEqual(result["rebooted_schedules"], [])
        self.assertEqual(
            result["unresolved_schedule"].id,
            schedule.id
        )


    def test_reconcile_unknown_schedule(self):

        schedule = self.storage.create_schedule(
            Action.SHUTDOWN,
            time.time() + 300
        )

        self.scheduler.recover()

        reconciled = self.scheduler.reconcile_unknown(
            schedule.id
        )

        self.assertEqual(
            reconciled.status,
            ScheduleStatus.CANCELLED
        )

        self.assertIsNone(
            self.scheduler.get_unresolved_schedule()
        )


if __name__ == "__main__":
    unittest.main()
