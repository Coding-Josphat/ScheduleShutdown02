
# tests/test_storage.py

import tempfile
import time
import unittest

from pathlib import Path

from models import Action, ScheduleStatus
from storage import Storage, StorageError


class StorageTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()

        db_path = Path(self.temp_dir.name) / "test.db"

        self.storage = Storage(db_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def create_schedule(self, offset=300):
        return self.storage.create_schedule(
            Action.SHUTDOWN,
            time.time() + offset
        )

    def test_create_schedule(self):

        schedule = self.create_schedule()

        self.assertEqual(
            schedule.status,
            ScheduleStatus.SUBMITTING
        )

        self.assertEqual(
            schedule.action,
            Action.SHUTDOWN
        )

        self.assertIsNone(
            self.storage.get_active_schedule()
        )

    def test_activate_schedule(self):

        schedule = self.create_schedule()

        activated = self.storage.activate_schedule(
            schedule.id
        )

        self.assertEqual(
            activated.status,
            ScheduleStatus.SCHEDULED
        )

        self.assertEqual(
            self.storage.get_active_schedule().id,
            schedule.id
        )

    def test_prevent_multiple_active_schedules(self):

        self.create_schedule()

        with self.assertRaises(StorageError):
            self.create_schedule()

    def test_mark_schedule_failed(self):

        schedule = self.create_schedule()

        failed = self.storage.mark_failed(
            schedule.id,
            "Simulated Windows command failure"
        )

        self.assertEqual(
            failed.status,
            ScheduleStatus.FAILED
        )

        self.assertIn(
            "Simulated",
            failed.error
        )

    def test_cancel_schedule(self):

        schedule = self.create_schedule()

        self.storage.activate_schedule(schedule.id)

        cancelled = self.storage.mark_cancelled(
            schedule.id
        )

        self.assertEqual(
            cancelled.status,
            ScheduleStatus.CANCELLED
        )

        self.assertIsNone(
            self.storage.get_active_schedule()
        )

    def test_expired_schedule(self):

        target = time.time() + 60

        schedule = self.storage.create_schedule(
            Action.RESTART,
            target
        )

        self.storage.activate_schedule(schedule.id)

        expired = self.storage.resolve_expired_schedules(
            now=target + 1
        )

        self.assertEqual(len(expired), 1)

        self.assertEqual(
            expired[0].status,
            ScheduleStatus.ELAPSED_UNVERIFIED
        )

        self.assertIsNone(
            self.storage.get_active_schedule()
        )

    def test_interrupted_submission_recovery(self):

        schedule = self.create_schedule()

        recovered = self.storage.recover_interrupted_submissions()

        self.assertEqual(recovered, 1)

        recovered_schedule = self.storage.get_schedule(
            schedule.id
        )

        self.assertEqual(
            recovered_schedule.status,
            ScheduleStatus.SUBMISSION_UNKNOWN
        )

    def test_history(self):

        schedule = self.create_schedule()

        self.storage.mark_failed(
            schedule.id,
            "Test failure"
        )

        history = self.storage.get_history()

        self.assertEqual(len(history), 1)

        self.assertEqual(
            history[0].status,
            ScheduleStatus.FAILED
        )

    def test_default_presets_and_preset_crud_persist(self):
        presets = self.storage.get_presets()
        self.assertEqual(
            [preset.name for preset in presets],
            ["30 min", "1 hour", "2 hours", "Midnight", "12:30 AM"]
        )

        preset = self.storage.create_preset(
            "Evening",
            "duration",
            5400
        )
        updated = self.storage.update_preset(
            preset.id,
            "Late evening",
            "clock",
            81000
        )

        self.assertEqual(updated.name, "Late evening")
        self.assertEqual(updated.kind, "clock")
        self.assertEqual(updated.value_seconds, 81000)

        self.storage.delete_preset(preset.id)
        reopened_storage = Storage(self.storage.db_path)
        self.assertNotIn(
            preset.id,
            [item.id for item in reopened_storage.get_presets()]
        )
        self.assertEqual(
            [item.name for item in reopened_storage.get_presets()],
            ["30 min", "1 hour", "2 hours", "Midnight", "12:30 AM"]
        )

    def test_deleted_defaults_are_not_reseeded(self):
        for preset in self.storage.get_presets():
            self.storage.delete_preset(preset.id)

        reopened_storage = Storage(self.storage.db_path)

        self.assertEqual(reopened_storage.get_presets(), [])

    def test_preset_values_are_validated(self):
        with self.assertRaises(ValueError):
            self.storage.create_preset("Empty", "duration", 0)

        with self.assertRaises(ValueError):
            self.storage.create_preset("Invalid clock", "clock", 86400)

    def test_reconcile_unknown_schedule(self):

        schedule = self.create_schedule()

        # Simulate an interrupted application submission.
        self.storage.recover_interrupted_submissions()

        reconciled = self.storage.mark_unknown_reconciled(
            schedule.id
        )

        self.assertEqual(
            reconciled.status,
            ScheduleStatus.CANCELLED
        )

        self.assertIsNotNone(reconciled.resolved_at)


if __name__ == "__main__":
    unittest.main()
