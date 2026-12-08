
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

        self.assertEqual(
            unresolved.status,
            ScheduleStatus.SUBMISSION_UNKNOWN
        )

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
