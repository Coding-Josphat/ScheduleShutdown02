
# scheduler.py

from models import Action, Schedule, ScheduleStatus
from engine import (
    ShutdownEngine,
    EngineError,
    CommandOutcomeUnknown,
    get_system_boot_timestamp
)
from storage import Storage, StorageError

class SchedulerError(Exception):
    """Raised when a scheduling operation cannot be completed."""


class Scheduler:

    def __init__(
        self,
        engine: ShutdownEngine | None = None,
        storage: Storage | None = None
    ):
        self.engine = engine or ShutdownEngine()
        self.storage = storage or Storage()

    def schedule(
        self,
        target_timestamp: float,
        action: Action
    ) -> Schedule:
        """
        Save a pending schedule, submit it to Windows,
        and confirm it in the database.
        """

        # Step 1: Reserve the schedule in the database.
        record = self.storage.create_schedule(
            action,
            target_timestamp
        )

        # Step 2: Ask Windows to schedule the operation.
        try:
            self.engine.schedule(
                record.target_timestamp,
                record.action
            )

        except CommandOutcomeUnknown as exc:

            try:
                self.storage.mark_submission_unknown(
                    record.id,
                    str(exc)
                )

            except StorageError as storage_exc:
                raise SchedulerError(
                    "Windows command timed out and its outcome "
                    "could not be recorded."
                ) from storage_exc

            raise SchedulerError(
                "Windows command timed out. The scheduling "
                "outcome is unknown. Check Windows before "
                "attempting another operation."
            ) from exc

        except (EngineError, ValueError) as exc:

            try:
                self.storage.mark_failed(
                    record.id,
                    str(exc)
                )

            except StorageError as storage_exc:
                raise SchedulerError(
                    "Scheduling failed and the failure "
                    "could not be recorded."
                ) from storage_exc

            raise SchedulerError(
                f"Could not schedule operation: {exc}"
            ) from exc

        # Step 3: Windows accepted the command.
        # Confirm the schedule in our database.
        try:
            return self.storage.activate_schedule(record.id)

        except StorageError as exc:
            raise SchedulerError(
                "Windows accepted the command, but the database "
                "could not confirm it. The record will require "
                "reconciliation on the next application launch."
            ) from exc

    def abort(self) -> Schedule:
        """Cancel the current application-managed operation."""

        active = self.storage.get_active_schedule()

        if active is None:
            raise SchedulerError(
                "There is no active schedule to cancel."
            )

        # Step 1: Abort the Windows operation.
        try:
            self.engine.abort()

        except EngineError as exc:
            try:
                self.storage.mark_abort_failed(
                    active.id,
                    str(exc)
                )

            except StorageError as storage_exc:
                raise SchedulerError(
                    "Windows could not abort the operation, and "
                    "the saved schedule could not be cleared."
                ) from storage_exc

            raise SchedulerError(
                "Windows could not abort the operation. The saved "
                "schedule was cleared so you can continue, but "
                "Windows may still have a pending operation. "
                f"Verify its status. Details: {exc}"
            ) from exc

        # Step 2: Update the database only after abort succeeds.
        try:
            return self.storage.mark_cancelled(active.id)

        except StorageError as exc:
            raise SchedulerError(
                "Windows accepted the abort command, but the "
                "database could not record the cancellation."
            ) from exc

    def recover(
        self,
        now: float | None = None,
        boot_timestamp: float | None = None
    ) -> dict:
        """
        Run application startup recovery.

        A new system boot resolves any schedule from the previous boot,
        but does not establish whether the scheduled operation completed.
        """

        interrupted = (
            self.storage.recover_interrupted_submissions()
        )

        active = self.storage.get_active_schedule()
        rebooted = []

        if active is not None:
            if boot_timestamp is None:
                boot_timestamp = get_system_boot_timestamp()

            rebooted = self.storage.resolve_rebooted_schedules(
                boot_timestamp,
                now=now
            )

        expired = self.storage.resolve_expired_schedules(
            now=now
        )

        unresolved = self.storage.get_unresolved_schedule()

        return {
            "interrupted_count": interrupted,
            "rebooted_schedules": rebooted,
            "expired_schedules": expired,
            "unresolved_schedule": unresolved
        }

    def get_active_schedule(self) -> Schedule | None:

        return self.storage.get_active_schedule()

    def get_history(self, limit: int = 20) -> list[Schedule]:

        return self.storage.get_history(limit)

    def reconcile_unknown(self, schedule_id: int) -> Schedule:
        """Release an uncertain record following user verification."""

        record = self.storage.get_schedule(schedule_id)

        if (
            record is None
            or record.status != ScheduleStatus.SUBMISSION_UNKNOWN
        ):
            raise SchedulerError(
                "No uncertain schedule was found to reconcile."
            )

        return self.storage.mark_unknown_reconciled(schedule_id)
    

    def get_unresolved_schedule(self) -> Schedule | None:
        return self.storage.get_unresolved_schedule()

