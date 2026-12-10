
# engine.py

from dataclasses import dataclass
from enum import Enum
import ctypes
import math
import os
import subprocess
import time
from typing import Callable, Sequence
from models import Action


MAX_TIMEOUT_SECONDS = 315_360_000  # Windows maximum: 10 years


def get_system_boot_timestamp() -> float:
    """Estimate the current Windows boot time as a Unix timestamp."""

    if os.name != "nt":
        raise EngineError("System boot detection currently supports Windows only.")

    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        get_tick_count64 = kernel32.GetTickCount64
        get_tick_count64.argtypes = []
        get_tick_count64.restype = ctypes.c_ulonglong
        uptime_seconds = get_tick_count64() / 1000
    except (AttributeError, OSError) as exc:
        raise EngineError(
            f"Could not determine Windows system uptime: {exc}"
        ) from exc

    return time.time() - uptime_seconds


class EngineError(Exception):
    """Raised when a Windows power operation fails."""


class CommandOutcomeUnknown(EngineError):
    """The command may have executed, but its result is unknown."""

@dataclass(frozen=True)
class ScheduleResult:
    action: Action
    target_timestamp: float
    timeout_seconds: int
    command: tuple[str, ...]


class ShutdownEngine:

    def __init__(
        self,
        command_runner: Callable[[Sequence[str]], None] | None = None
    ):
        # Dependency injection allows safe testing with mock commands.
        self._runner = command_runner or self._run_windows_command

    @staticmethod
    def _run_windows_command(command: Sequence[str]) -> None:
        if os.name != "nt":
            raise EngineError("This engine currently supports Windows only.")

        try:
            subprocess.run(
                list(command),
                check=True,
                capture_output=True,
                text=True,
                timeout=15,
                creationflags=getattr(
                    subprocess, "CREATE_NO_WINDOW", 0
                )
            )

        except subprocess.CalledProcessError as exc:
            message = (exc.stderr or exc.stdout or "").strip()
            raise EngineError(
                message or f"Windows command failed: {exc.returncode}"
            ) from exc

        except subprocess.TimeoutExpired as exc:
            raise CommandOutcomeUnknown(
                "Windows command timed out. Its outcome could not be verified."
            ) from exc

        except OSError as exc:
            raise EngineError(str(exc)) from exc


    def schedule(
        self,
        target_timestamp: float,
        action: Action
    ) -> ScheduleResult:

        try:
            action = Action(action)
        except ValueError as exc:
            raise ValueError("Unsupported action.") from exc

        if not math.isfinite(target_timestamp):
            raise ValueError("Invalid target timestamp.")

        # Calculate remaining seconds.
        # Ceiling prevents us from intentionally scheduling early.
        remaining = target_timestamp - time.time()
        timeout = math.ceil(remaining)

        if timeout < 1:
            raise ValueError("Target time must be in the future.")

        if timeout > MAX_TIMEOUT_SECONDS:
            raise ValueError("Target time exceeds Windows' maximum.")

        operation = (
            "/s" if action == Action.SHUTDOWN else "/r"
        )

        command = (
            "shutdown.exe",
            operation,
            "/t",
            str(timeout)
        )

        self._runner(command)

        return ScheduleResult(
            action=action,
            target_timestamp=target_timestamp,
            timeout_seconds=timeout,
            command=command
        )

    def abort(self) -> None:
        """Attempt to cancel a pending Windows shutdown or restart."""

        command = ("shutdown.exe", "/a")
        self._runner(command)
