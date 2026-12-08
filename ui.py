
# ui.py

import math
import time
import tkinter as tk

from datetime import date, datetime, time as dt_time, timedelta
from tkinter import ttk, messagebox

from models import Action, ScheduleStatus
from scheduler import Scheduler, SchedulerError
from storage import StorageError


MAX_TIMEOUT_SECONDS = 315_360_000


class ShutdownSchedulerApp:

    def __init__(self, root: tk.Tk, scheduler: Scheduler):

        self.root = root
        self.scheduler = scheduler

        self._is_syncing = False
        self._locked = False
        self._active_schedule = None
        self._countdown_job = None

        self.root.title("Shutdown GUI")
        self.root.geometry("570x590")
        self.root.minsize(520, 550)
        self.root.configure(bg="#F0F2F5")

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self._configure_style()
        self._create_variables()
        self._build_ui()
        self._bind_inputs()

        # Default countdown: one hour.
        self._set_duration_fields(3600)
        self._duration_changed()

        # Default action: Shutdown.
        self._update_action_button()

        # Restore any previously saved operation.
        self._load_startup_state()

    # =========================================================
    # STYLING
    # =========================================================

    def _configure_style(self):

        style = ttk.Style(self.root)

        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(
            "TFrame",
            background="#F0F2F5"
        )

        style.configure(
            "TLabel",
            background="#F0F2F5",
            foreground="#252525",
            font=("Segoe UI", 9)
        )

        style.configure(
            "Header.TLabel",
            font=("Segoe UI", 20, "bold"),
            foreground="#202020"
        )

        style.configure(
            "Group.TLabelframe",
            background="#F0F2F5",
            borderwidth=2,
            relief="groove"
        )

        style.configure(
            "Group.TLabelframe.Label",
            background="#F0F2F5",
            foreground="#252525",
            font=("Segoe UI", 10, "bold")
        )

        # Larger incrementor arrows and compact input fields.
        style.configure(
            "Time.TSpinbox",
            font=("Segoe UI", 16, "bold"),
            padding=(3, 5),
            arrowsize=22
        )

        style.configure(
            "Date.TEntry",
            font=("Segoe UI", 10),
            padding=4
        )

        style.configure(
            "Action.TRadiobutton",
            font=("Segoe UI", 10)
        )

        style.configure(
            "TButton",
            font=("Segoe UI", 9),
            padding=(8, 5)
        )

    # =========================================================
    # VARIABLES
    # =========================================================

    def _create_variables(self):

        # Shutdown is the default action.
        self.action_var = tk.StringVar(
            value=Action.SHUTDOWN.value
        )

        # Duration fields.
        self.duration_hours = tk.StringVar(value="01")
        self.duration_minutes = tk.StringVar(value="00")
        self.duration_seconds = tk.StringVar(value="00")

        # Exact target fields.
        self.target_date = tk.StringVar()
        self.target_hour = tk.StringVar(value="00")
        self.target_minute = tk.StringVar(value="00")
        self.target_second = tk.StringVar(value="00")

        # Status.
        self.status_var = tk.StringVar(
            value="Ready. Set a countdown or choose an exact time."
        )

        # Widget references.
        self.time_widgets = []
        self.preset_buttons = []
        self.radio_widgets = []

    # =========================================================
    # MAIN UI
    # =========================================================

    def _build_ui(self):

        self.container = ttk.Frame(
            self.root,
            padding=(18, 14)
        )

        self.container.pack(
            fill="both",
            expand=True
        )

        self.container.columnconfigure(0, weight=1)

        # -----------------------------------------------------
        # HEADER
        # -----------------------------------------------------

        header = ttk.Frame(self.container)

        header.grid(
            row=0,
            column=0,
            sticky="ew",
            pady=(0, 12)
        )

        header.columnconfigure(0, weight=1)

        ttk.Label(
            header,
            text="Shutdown GUI",
            style="Header.TLabel"
        ).grid(
            row=0,
            column=0,
            sticky="w"
        )

        self.history_button = ttk.Button(
            header,
            text="History",
            command=self._show_history
        )

        self.history_button.grid(
            row=0,
            column=1,
            sticky="e"
        )

        # -----------------------------------------------------
        # SECTION 1: COUNTDOWN
        # -----------------------------------------------------

        self.duration_frame = ttk.LabelFrame(
            self.container,
            text="Countdown (HH : MM : SS)",
            style="Group.TLabelframe",
            padding=(12, 10)
        )

        self.duration_frame.grid(
            row=1,
            column=0,
            sticky="ew",
            pady=(0, 10)
        )

        duration_row = self._create_time_segments(
            parent=self.duration_frame,
            variables=[
                self.duration_hours,
                self.duration_minutes,
                self.duration_seconds
            ],
            maximums=[87600, 59, 59],
            wrap_values=[False, True, True]
        )

        duration_row.pack(
            anchor="center",
            pady=(2, 9)
        )

        # Quick presets.
        preset_frame = ttk.Frame(self.duration_frame)

        preset_frame.pack(
            anchor="center",
            pady=(2, 0)
        )

        presets = [
            ("15 min", 900),
            ("30 min", 1800),
            ("1 hour", 3600),
            ("2 hours", 7200)
        ]

        for label, seconds in presets:

            button = ttk.Button(
                preset_frame,
                text=label,
                command=lambda s=seconds: self._apply_preset(s)
            )

            button.pack(
                side="left",
                padx=3
            )

            self.preset_buttons.append(button)

        midnight_button = ttk.Button(
            preset_frame,
            text="Midnight",
            command=self._apply_midnight
        )

        midnight_button.pack(
            side="left",
            padx=3
        )

        self.preset_buttons.append(midnight_button)

        # -----------------------------------------------------
        # SECTION 2: EXACT DATE AND TIME
        # -----------------------------------------------------

        self.exact_frame = ttk.LabelFrame(
            self.container,
            text="Target Date & Time",
            style="Group.TLabelframe",
            padding=(12, 10)
        )

        self.exact_frame.grid(
            row=2,
            column=0,
            sticky="ew",
            pady=(0, 10)
        )

        # Date field.
        self.date_entry = ttk.Entry(
            self.exact_frame,
            textvariable=self.target_date,
            style="Date.TEntry",
            justify="center",
            width=15
        )

        self.date_entry.pack(
            anchor="center",
            pady=(0, 8)
        )

        # Exact clock time.
        exact_row = self._create_time_segments(
            parent=self.exact_frame,
            variables=[
                self.target_hour,
                self.target_minute,
                self.target_second
            ],
            maximums=[23, 59, 59],
            wrap_values=[True, True, True]
        )

        exact_row.pack(anchor="center")

        # -----------------------------------------------------
        # SECTION 3: ACTION SELECTION
        # -----------------------------------------------------

        self.action_frame = ttk.LabelFrame(
            self.container,
            text="Choose Action",
            style="Group.TLabelframe",
            padding=(12, 9)
        )

        self.action_frame.grid(
            row=3,
            column=0,
            sticky="ew",
            pady=(0, 10)
        )

        radio_row = ttk.Frame(self.action_frame)
        radio_row.pack(anchor="center")

        self.shutdown_radio = ttk.Radiobutton(
            radio_row,
            text="Shutdown",
            variable=self.action_var,
            value=Action.SHUTDOWN.value,
            command=self._update_action_button,
            style="Action.TRadiobutton"
        )

        self.restart_radio = ttk.Radiobutton(
            radio_row,
            text="Restart",
            variable=self.action_var,
            value=Action.RESTART.value,
            command=self._update_action_button,
            style="Action.TRadiobutton"
        )

        self.shutdown_radio.pack(
            side="left",
            padx=25
        )

        self.restart_radio.pack(
            side="left",
            padx=25
        )

        self.radio_widgets = [
            self.shutdown_radio,
            self.restart_radio
        ]

        # -----------------------------------------------------
        # STATUS MESSAGE
        # -----------------------------------------------------

        self.status_frame = ttk.Frame(self.container)

        self.status_frame.grid(
            row=4,
            column=0,
            sticky="ew",
            pady=(0, 7)
        )

        self.status_label = ttk.Label(
            self.status_frame,
            textvariable=self.status_var,
            wraplength=510,
            justify="center"
        )

        self.status_label.pack(
            fill="x",
            pady=3
        )

        self.reconcile_button = ttk.Button(
            self.status_frame,
            text="I've verified no Windows operation is pending",
            command=self._reconcile_unknown
        )

        # Hidden until an uncertain operation is detected.
        self.reconcile_button.pack_forget()

        # -----------------------------------------------------
        # SECTION 4: ACTION BUTTONS
        # -----------------------------------------------------

        self.button_frame = ttk.Frame(self.container)

        self.button_frame.grid(
            row=5,
            column=0,
            sticky="ew",
            pady=(5, 0)
        )

        # Give the longer buttons more space.
        weights = [100, 100, 115, 175]

        for column, weight in enumerate(weights):
            self.button_frame.columnconfigure(
                column,
                weight=weight,
                uniform="action"
            )

        # Cancel.
        self.cancel_button = ttk.Button(
            self.button_frame,
            text="Cancel",
            command=self._on_close
        )

        # Reset.
        self.reset_button = ttk.Button(
            self.button_frame,
            text="Reset",
            command=self._reset
        )

        # Abort.
        self.abort_button = tk.Button(
            self.button_frame,
            text="Abort",
            command=self._abort,
            bg="#249B65",
            fg="#FFFFFF",
            activebackground="#18794E",
            activeforeground="#FFFFFF",
            disabledforeground="#FFFFFF",
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
            state="disabled",
            padx=8,
            pady=9
        )

        # Dynamic Shutdown / Restart button.
        self.schedule_button = tk.Button(
            self.button_frame,
            text="Schedule Shutdown",
            command=self._schedule,
            bg="#E25353",
            fg="#FFFFFF",
            activebackground="#C83E3E",
            activeforeground="#FFFFFF",
            disabledforeground="#FFFFFF",
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
            padx=8,
            pady=9
        )

        self.cancel_button.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=(0, 4)
        )

        self.reset_button.grid(
            row=0,
            column=1,
            sticky="ew",
            padx=4
        )

        self.abort_button.grid(
            row=0,
            column=2,
            sticky="ew",
            padx=4
        )

        self.schedule_button.grid(
            row=0,
            column=3,
            sticky="ew",
            padx=(4, 0)
        )

        # Footer.
        ttk.Label(
            self.container,
            text="Save your work before scheduling a power operation.",
            foreground="#777777",
            font=("Segoe UI", 8)
        ).grid(
            row=6,
            column=0,
            pady=(10, 0)
        )

    # =========================================================
    # TIME SEGMENT BUILDER
    # =========================================================

    def _create_time_segments(
        self,
        parent,
        variables,
        maximums,
        wrap_values
    ):

        row = ttk.Frame(parent)

        for index, (variable, maximum, wrap) in enumerate(
            zip(variables, maximums, wrap_values)
        ):

            segment = ttk.Frame(row)

            segment.grid(
                row=0,
                column=index * 2,
                padx=5
            )

            spinbox = ttk.Spinbox(
                segment,
                from_=0,
                to=maximum,
                increment=1,
                wrap=wrap,
                textvariable=variable,
                width=4,
                justify="center",
                style="Time.TSpinbox"
            )

            spinbox.pack()

            self.time_widgets.append(spinbox)

            # Separator.
            if index < 2:

                ttk.Label(
                    row,
                    text=":",
                    font=("Segoe UI", 19, "bold"),
                    foreground="#555555"
                ).grid(
                    row=0,
                    column=index * 2 + 1,
                    padx=2
                )

        return row

    # =========================================================
    # INPUT BINDING
    # =========================================================

    def _bind_inputs(self):

        for variable in (
            self.duration_hours,
            self.duration_minutes,
            self.duration_seconds
        ):

            variable.trace_add(
                "write",
                self._duration_changed
            )

        for variable in (
            self.target_date,
            self.target_hour,
            self.target_minute,
            self.target_second
        ):

            variable.trace_add(
                "write",
                self._exact_time_changed
            )

    # =========================================================
    # INPUT HELPERS
    # =========================================================

    def _set_duration_fields(self, total_seconds):

        total_seconds = max(0, int(total_seconds))

        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        seconds = total_seconds % 60

        self._is_syncing = True

        try:

            self.duration_hours.set(f"{hours:02d}")
            self.duration_minutes.set(f"{minutes:02d}")
            self.duration_seconds.set(f"{seconds:02d}")

        finally:
            self._is_syncing = False

    def _set_exact_fields(self, target):

        if target.tzinfo is not None:
            target = target.astimezone().replace(tzinfo=None)

        self._is_syncing = True

        try:

            self.target_date.set(
                target.strftime("%Y-%m-%d")
            )

            self.target_hour.set(
                f"{target.hour:02d}"
            )

            self.target_minute.set(
                f"{target.minute:02d}"
            )

            self.target_second.set(
                f"{target.second:02d}"
            )

        finally:
            self._is_syncing = False

        self._update_day_date()

    def _read_duration(self):

        try:

            hours = int(self.duration_hours.get())
            minutes = int(self.duration_minutes.get())
            seconds = int(self.duration_seconds.get())

        except ValueError as exc:

            raise ValueError(
                "Enter valid hours, minutes and seconds."
            ) from exc

        if not 0 <= hours <= 87600:
            raise ValueError(
                "Hours must be between 0 and 87600."
            )

        if not 0 <= minutes <= 59:
            raise ValueError(
                "Minutes must be between 0 and 59."
            )

        if not 0 <= seconds <= 59:
            raise ValueError(
                "Seconds must be between 0 and 59."
            )

        total = hours * 3600 + minutes * 60 + seconds

        if total < 1:
            raise ValueError(
                "Countdown duration must be greater than zero."
            )

        if total > MAX_TIMEOUT_SECONDS:
            raise ValueError(
                "Countdown exceeds Windows' maximum timeout."
            )

        return total

    def _read_exact_datetime(self):

        try:

            selected_date = date.fromisoformat(
                self.target_date.get().strip()
            )

            hour = int(self.target_hour.get())
            minute = int(self.target_minute.get())
            second = int(self.target_second.get())

            if not 0 <= hour <= 23:
                raise ValueError("Invalid hour.")

            if not 0 <= minute <= 59:
                raise ValueError("Invalid minute.")

            if not 0 <= second <= 59:
                raise ValueError("Invalid second.")

            return datetime.combine(
                selected_date,
                dt_time(hour, minute, second)
            )

        except ValueError as exc:

            raise ValueError(
                "Enter a valid date and time."
            ) from exc

    # =========================================================
    # TWO-WAY TIME SYNCHRONIZATION
    # =========================================================

    def _update_day_date(self):

        try:

            selected_date = date.fromisoformat(
                self.target_date.get().strip()
            )

            display = (
                f"Target — {selected_date:%A}, "
                f"{selected_date.day} "
                f"{selected_date:%B} "
                f"{selected_date:%Y}"
            )

            # ttk.LabelFrame uses text, NOT textvariable.
            self.exact_frame.configure(text=display)

        except ValueError:

            self.exact_frame.configure(
                text="Target Date & Time (YYYY-MM-DD)"
            )

    def _duration_changed(self, *_):

        if self._is_syncing or self._locked:
            return

        try:
            duration = self._read_duration()
        except ValueError:
            return

        # Synchronize duration to exact local time.
        now = datetime.now().replace(microsecond=0)

        target = now + timedelta(seconds=duration)

        self._set_exact_fields(target)

    def _exact_time_changed(self, *_):

        if self._is_syncing or self._locked:
            return

        self._update_day_date()

        try:
            target = self._read_exact_datetime()
        except ValueError:
            return

        remaining = target.timestamp() - time.time()

        if remaining <= 0:

            self.status_var.set(
                "The selected date and time must be in the future."
            )
            return

        remaining_seconds = math.ceil(remaining)

        if remaining_seconds > MAX_TIMEOUT_SECONDS:

            self.status_var.set(
                "The selected target exceeds Windows' maximum timeout."
            )
            return

        self._set_duration_fields(remaining_seconds)

        self.status_var.set(
            "Target date and time updated."
        )

    def _get_target_timestamp(self):

        target = self._read_exact_datetime()

        timestamp = target.timestamp()
        remaining = timestamp - time.time()

        if remaining <= 0:

            raise ValueError(
                "The selected target time has already passed."
            )

        if remaining > MAX_TIMEOUT_SECONDS:

            raise ValueError(
                "The selected target exceeds Windows' maximum timeout."
            )

        return timestamp

    # =========================================================
    # QUICK PRESETS
    # =========================================================

    def _apply_preset(self, seconds):

        if self._locked:
            return

        self._set_duration_fields(seconds)
        self._duration_changed()

        if seconds >= 3600 and seconds % 3600 == 0:
            description = f"{seconds // 3600} hour(s)"
        else:
            description = f"{seconds // 60} minutes"

        self.status_var.set(
            f"Target set for {description} from now."
        )

    def _apply_midnight(self):

        if self._locked:
            return

        now = datetime.now()

        midnight = (now + timedelta(days=1)).replace(
            hour=0,
            minute=0,
            second=0,
            microsecond=0
        )

        seconds = math.ceil(
            (midnight - now).total_seconds()
        )

        self._apply_preset(seconds)

    # =========================================================
    # ACTION SELECTION
    # =========================================================

    def _update_action_button(self):

        action = self.action_var.get()

        if action == Action.SHUTDOWN.value:

            self.schedule_button.configure(
                text="Schedule Shutdown",
                bg="#E25353",
                activebackground="#C83E3E"
            )

        else:

            self.schedule_button.configure(
                text="Schedule Restart",
                bg="#E89B38",
                activebackground="#CF8122"
            )

    # =========================================================
    # RESET
    # =========================================================

    def _reset(self):

        if self._locked:
            return

        self._is_syncing = True

        try:

            self.action_var.set(Action.SHUTDOWN.value)

            self.duration_hours.set("01")
            self.duration_minutes.set("00")
            self.duration_seconds.set("00")

        finally:
            self._is_syncing = False

        self._duration_changed()
        self._update_action_button()

        self.status_var.set(
            "Inputs reset. Default action is Shutdown with a one-hour countdown."
        )

    # =========================================================
    # SCHEDULE
    # =========================================================

    def _schedule(self):

        if self._locked:
            return

        try:

            target_timestamp = self._get_target_timestamp()
            action = Action(self.action_var.get())

        except ValueError as exc:

            messagebox.showerror(
                "Invalid Schedule",
                str(exc),
                parent=self.root
            )
            return

        target = datetime.fromtimestamp(
            target_timestamp
        )

        confirmed = messagebox.askyesno(
            "Confirm Scheduled Operation",
            (
                f"Schedule {action.value.upper()}?\n\n"
                f"{target.strftime('%A, %d %B %Y')}\n"
                f"{target.strftime('%I:%M:%S %p')}\n\n"
                "WARNING: Windows timed shutdown/restart can "
                "force-close running applications, potentially "
                "causing unsaved work to be lost.\n\n"
                "Save your work before continuing."
            ),
            parent=self.root
        )

        if not confirmed:
            return

        try:

            schedule = self.scheduler.schedule(
                target_timestamp,
                action
            )

        except (SchedulerError, StorageError, ValueError) as exc:

            messagebox.showerror(
                "Scheduling Failed",
                str(exc),
                parent=self.root
            )

            self._load_startup_state()
            return

        except Exception as exc:

            messagebox.showerror(
                "Unexpected Error",
                str(exc),
                parent=self.root
            )

            self._load_startup_state()
            return

        self._show_scheduled(schedule)

    # =========================================================
    # ABORT
    # =========================================================

    def _abort(self):

        if self._active_schedule is None:
            return

        confirmed = messagebox.askyesno(
            "Confirm Abort",
            (
                "Abort the scheduled Windows operation?\n\n"
                "Windows shutdown /a may also cancel a pending "
                "shutdown or restart initiated outside this application."
            ),
            parent=self.root
        )

        if not confirmed:
            return

        try:

            schedule = self.scheduler.abort()

        except Exception as exc:

            messagebox.showerror(
                "Abort Failed",
                str(exc),
                parent=self.root
            )

            self._load_startup_state()
            return

        self._show_ready()

        self.status_var.set(
            f"{schedule.action.value.title()} successfully cancelled."
        )

    # =========================================================
    # CONTROL STATES
    # =========================================================

    def _set_inputs_enabled(self, enabled):

        state = "normal" if enabled else "disabled"

        for widget in self.time_widgets:
            widget.configure(state=state)

        self.date_entry.configure(state=state)

        for widget in self.preset_buttons:
            widget.configure(state=state)

        for widget in self.radio_widgets:
            widget.configure(state=state)

        self.reset_button.configure(state=state)
        self.schedule_button.configure(state=state)

        # Cancel and History remain available.

    def _cancel_countdown_job(self):

        if self._countdown_job is not None:

            try:
                self.root.after_cancel(self._countdown_job)
            except tk.TclError:
                pass

            self._countdown_job = None

    # =========================================================
    # READY STATE
    # =========================================================

    def _show_ready(self):

        self._cancel_countdown_job()

        self._active_schedule = None
        self._locked = False

        self._set_inputs_enabled(True)

        self.abort_button.configure(
            state="disabled"
        )

        self.duration_frame.configure(
            text="Countdown (HH : MM : SS)"
        )

        self._set_duration_fields(3600)
        self._duration_changed()

        self.reconcile_button.pack_forget()

        self._update_action_button()

    # =========================================================
    # ACTIVE SCHEDULE STATE
    # =========================================================

    def _show_scheduled(self, schedule):

        self._cancel_countdown_job()

        self._active_schedule = schedule
        self._locked = True

        self._set_inputs_enabled(False)

        self.abort_button.configure(
            state="normal"
        )

        self.action_var.set(schedule.action.value)

        self.duration_frame.configure(
            text="Time Remaining (HH : MM : SS)"
        )

        target = datetime.fromtimestamp(
            schedule.target_timestamp
        )

        # Restore the exact target.
        self._set_exact_fields(target)

        self._update_action_button()

        self.reconcile_button.pack_forget()

        # Start the actual countdown display.
        self._update_countdown()

    # =========================================================
    # UNKNOWN SCHEDULE STATE
    # =========================================================

    def _show_unknown(self, schedule):

        self._cancel_countdown_job()

        self._active_schedule = None
        self._locked = True

        self._set_inputs_enabled(False)

        self.abort_button.configure(
            state="disabled"
        )

        self.action_var.set(schedule.action.value)

        target = datetime.fromtimestamp(
            schedule.target_timestamp
        )

        self._set_exact_fields(target)

        self.duration_frame.configure(
            text="Countdown Unavailable"
        )

        self._is_syncing = True

        try:

            self.duration_hours.set("--")
            self.duration_minutes.set("--")
            self.duration_seconds.set("--")

        finally:
            self._is_syncing = False

        self.status_var.set(
            "A previous Windows command has an uncertain outcome. "
            "Verify its status before scheduling another operation."
        )

        self.reconcile_button.pack(
            pady=(7, 0)
        )

    # =========================================================
    # LIVE COUNTDOWN
    # =========================================================

    def _update_countdown(self):

        schedule = self._active_schedule

        if schedule is None:
            return

        remaining = math.ceil(
            schedule.target_timestamp - time.time()
        )

        if remaining <= 0:

            self._cancel_countdown_job()

            try:

                result = self.scheduler.recover()

                unresolved = result["unresolved_schedule"]

                if unresolved is not None:

                    if unresolved.status == ScheduleStatus.SCHEDULED:
                        self._show_scheduled(unresolved)
                    else:
                        self._show_unknown(unresolved)

                    return

                self._show_ready()

                self.status_var.set(
                    "The target time has passed. "
                    "Shutdown/restart completion could not be verified."
                )

            except Exception as exc:

                # Do not silently release the scheduling lock.
                self._locked = True
                self._set_inputs_enabled(False)

                self.status_var.set(
                    f"Unable to refresh scheduling state: {exc}"
                )

            return

        # Update the duration Spinboxes themselves.
        self._set_duration_fields(remaining)

        self._countdown_job = self.root.after(
            1000,
            self._update_countdown
        )

    # =========================================================
    # STARTUP RECOVERY
    # =========================================================

    def _load_startup_state(self):

        self._cancel_countdown_job()

        try:

            result = self.scheduler.recover()

        except Exception as exc:

            self._locked = True
            self._set_inputs_enabled(False)

            self.status_var.set(
                "Saved scheduling state could not be verified. "
                "Scheduling has been disabled for safety."
            )

            messagebox.showerror(
                "Startup Recovery Failed",
                str(exc),
                parent=self.root
            )

            return

        unresolved = result["unresolved_schedule"]

        if unresolved is not None:

            if unresolved.status == ScheduleStatus.SCHEDULED:
                self._show_scheduled(unresolved)

            else:
                self._show_unknown(unresolved)

            return

        self._show_ready()

        expired_count = len(
            result["expired_schedules"]
        )

        if expired_count:

            self.status_var.set(
                f"{expired_count} previous schedule(s) elapsed. "
                "Their outcomes remain unverified."
            )

        else:

            self.status_var.set(
                "Ready. Set a countdown or choose an exact date and time."
            )

    # =========================================================
    # RECONCILE UNCERTAIN SCHEDULE
    # =========================================================

    def _reconcile_unknown(self):

        schedule = self.scheduler.get_unresolved_schedule()

        if (
            schedule is None
            or schedule.status != ScheduleStatus.SUBMISSION_UNKNOWN
        ):

            messagebox.showerror(
                "Reconciliation Unavailable",
                "No uncertain schedule was found.",
                parent=self.root
            )

            self._load_startup_state()
            return

        confirmed = messagebox.askyesno(
            "Verify Windows Scheduling State",
            (
                "This will clear the uncertain record in this application.\n\n"
                "It will NOT cancel a Windows operation.\n\n"
                "Continue only after independently verifying "
                "that no shutdown or restart remains pending.\n\n"
                "Have you completed this verification?"
            ),
            parent=self.root
        )

        if not confirmed:
            return

        try:

            self.scheduler.reconcile_unknown(
                schedule.id
            )

        except Exception as exc:

            messagebox.showerror(
                "Reconciliation Failed",
                str(exc),
                parent=self.root
            )

            return

        self._show_ready()

        self.status_var.set(
            "Uncertain schedule reconciled following verification."
        )

    # =========================================================
    # HISTORY WINDOW
    # =========================================================

    def _show_history(self):

        window = tk.Toplevel(self.root)

        window.title("Schedule History")
        window.geometry("790x420")
        window.minsize(620, 320)
        window.transient(self.root)

        container = ttk.Frame(
            window,
            padding=15
        )

        container.pack(
            fill="both",
            expand=True
        )

        ttk.Label(
            container,
            text="Schedule History",
            font=("Segoe UI", 15, "bold")
        ).pack(
            anchor="w",
            pady=(0, 12)
        )

        columns = (
            "action",
            "target",
            "created",
            "status"
        )

        tree = ttk.Treeview(
            container,
            columns=columns,
            show="headings"
        )

        tree.heading("action", text="Action")
        tree.heading("target", text="Target Date & Time")
        tree.heading("created", text="Scheduled On")
        tree.heading("status", text="Result")

        tree.column(
            "action",
            width=100,
            anchor="center"
        )

        tree.column(
            "target",
            width=215
        )

        tree.column(
            "created",
            width=190
        )

        tree.column(
            "status",
            width=170
        )

        scrollbar = ttk.Scrollbar(
            container,
            orient="vertical",
            command=tree.yview
        )

        tree.configure(
            yscrollcommand=scrollbar.set
        )

        tree.pack(
            side="left",
            fill="both",
            expand=True
        )

        scrollbar.pack(
            side="right",
            fill="y"
        )

        try:

            history = self.scheduler.get_history(100)

            for record in history:

                target = datetime.fromtimestamp(
                    record.target_timestamp
                )

                created = datetime.fromtimestamp(
                    record.created_at
                )

                tree.insert(
                    "",
                    "end",
                    values=(
                        record.action.value.title(),

                        target.strftime(
                            "%A, %d %B %Y %I:%M:%S %p"
                        ),

                        created.strftime(
                            "%d %b %Y %I:%M:%S %p"
                        ),

                        record.status.value.replace(
                            "_", " "
                        ).title()
                    )
                )

            if not history:

                tree.insert(
                    "",
                    "end",
                    values=(
                        "",
                        "No schedule history available.",
                        "",
                        ""
                    )
                )

        except Exception as exc:

            messagebox.showerror(
                "History Error",
                str(exc),
                parent=window
            )

    # =========================================================
    # CLOSE APPLICATION
    # =========================================================

    def _on_close(self):

        if self._active_schedule is not None:

            confirmed = messagebox.askyesno(
                "Close Shutdown GUI",
                (
                    "A Windows operation is currently scheduled.\n\n"
                    "Closing this application will NOT cancel it. "
                    "Windows will continue the countdown independently.\n\n"
                    "Do you want to close the application?"
                ),
                parent=self.root
            )

            if not confirmed:
                return

        elif self._locked:

            confirmed = messagebox.askyesno(
                "Close Application",
                (
                    "There is an unresolved scheduling operation.\n\n"
                    "Closing the application will not resolve or "
                    "cancel that operation.\n\n"
                    "Continue?"
                ),
                parent=self.root
            )

            if not confirmed:
                return

        self._cancel_countdown_job()
        self.root.destroy()
