
# models.py

from dataclasses import dataclass
from enum import Enum


class Action(str, Enum):
    SHUTDOWN = "shutdown"
    RESTART = "restart"


class ScheduleStatus(str, Enum):
    SUBMITTING = "submitting"
    SCHEDULED = "scheduled"
    CANCELLED = "cancelled"
    ELAPSED_UNVERIFIED = "elapsed_unverified"
    FAILED = "failed"
    SUBMISSION_UNKNOWN = "submission_unknown"


@dataclass(frozen=True)
class Schedule:
    id: int
    action: Action
    target_timestamp: float
    created_at: float
    status: ScheduleStatus
    resolved_at: float | None = None
    error: str | None = None


@dataclass(frozen=True)
class Preset:
    id: int
    name: str
    kind: str
    value_seconds: int
    position: int
