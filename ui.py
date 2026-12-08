
# ui.py

import math
import tkinter as tk

from datetime import date, datetime, time, timedelta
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

        self.root.title("Shutdown Scheduler")
        self.root.geometry("780x710")
        self.root.minsize(680, 650)
        self.root.configure(bg="#F4F6FA")

        self._configure_style()
        self._create_variables()
        self._build_ui()
        self._bind_inputs()

        # Default duration: one hour.
        self._set_duration_fields(3600)
        self._duration_changed()

        # Restore any previously saved operation.
        self._load_startup_state()

    # ---------------------------------------------------------
    # STYLING
    # ---------------------------------------------------------

    def _configure_style(self):

        style = ttk.Style(self.root)

        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(
            "TFrame",
            background="#F4F6FA"
        )

        style.configure(
            "TLabel",
            background="#F4F6FA",
            foreground="#263247",
            font=("Segoe UI", 10)
        )

        style.configure(
            "Title.TLabel",
            font=("Segoe UI", 22, "bold"),
            foreground="#172033"
        )

        style.configure(
            "Subtitle.TLabel",
            font=("Segoe UI", 10),
            foreground="#718096"
        )

        style.configure(
            "TLabelframe",
            background="#FFFFFF",
            bordercolor="#DFE4EC",
            relief="solid"
        )

        style.configure(
            "TLabelframe.Label",
            background="#F4F6FA",
            foreground="#344054",
            font=("Segoe UI", 10, "bold")
        )

        style.configure(
            "TEntry",
            padding=6
        )

        style.configure(
            "TSpinbox",
            padding=5
        )

        style.configure(
            "TButton",
            padding=7,
            font=("Segoe UI", 9)
        )

    # ---------------------------------------------------------
    # VARIABLES
    # ---------------------------------------------------------

    def _create_variables(self):

        self.action_var = tk.StringVar(
            value=Action.SHUTDOWN.value
        )

        self.duration_hours = tk.StringVar(value="1")
        self.duration_minutes = tk.StringVar(value="00")
        self.duration_seconds = tk.StringVar(value="00")

        self.target_date = tk.StringVar()
        self.target_hour = tk.StringVar(value="00")
        self.target_minute = tk.StringVar(value="00")
        self.target_second = tk.StringVar(value="00")

        self.status_var = tk.StringVar(
            value="Ready to schedule."
        )

        self.active_var = tk.StringVar(
            value="No active schedule"
        )

        self.countdown_var = tk.StringVar(
            value="--:--:--"
        )

    # ---------------------------------------------------------
    # MAIN UI
    # ---------------------------------------------------------

    def _build_ui(self):

        container = ttk.Frame(
            self.root,
            padding=(24, 20)
        )

        container.pack(fill="both", expand=True)

        container.columnconfigure(0, weight=1)

        # Header
        header = ttk.Frame(container)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 18))
        header.columnconfigure(0, weight=1)

        ttk.Label(
            header,
            text="Shutdown Scheduler",
            style="Title.TLabel"
        ).grid(row=0, column=0, sticky="w")

        ttk.Label(
            header,
            text="Manage scheduled shutdowns and restarts.",
            style="Subtitle.TLabel"
        ).grid(row=1, column=0, sticky="w")

        ttk.Button(
            header,
            text="History",
            command=self._show_history
        ).grid(row=0, column=1, rowspan=2, padx=(10, 0))

        # Action selection
        action_frame = ttk.LabelFrame(
            container,
            text="Power action",
            padding=12
        )

        action_frame.grid(
            row=1,
            column=0,
            sticky="ew",
            pady=(0, 15)
        )

        self.shutdown_button = tk.Button(
            action_frame,
            text="Shutdown",
            command=lambda: self._select_action(Action.SHUTDOWN),
            relief="flat",
            padx=30,
            pady=9,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2"
        )

        self.restart_button = tk.Button(
            action_frame,
            text="Restart",
            command=lambda: self._select_action(Action.RESTART),
            relief="flat",
            padx=30,
            pady=9,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2"
        )

        self.shutdown_button.pack(side="left", padx=(0, 8))
        self.restart_button.pack(side="left")

        self._update_action_buttons()

        # Time inputs
        time_container = ttk.Frame(container)
        time_container.grid(
            row=2,
            column=0,
            sticky="ew",
            pady=(0, 15)
        )

        time_container.columnconfigure(0, weight=1)
        time_container.columnconfigure(1, weight=1)

        # Duration section
        duration_frame = ttk.LabelFrame(
            time_container,
            text="Duration from now",
            padding=14
        )

        duration_frame.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=(0, 7)
        )

        ttk.Label(
            duration_frame,
            text="How long until the action?"
        ).grid(row=0, column=0, columnspan=5, sticky="w", pady=(0, 12))

        self.duration_widgets = []

        self._add_segment(
            duration_frame,
            "Hours",
            self.duration_hours,
            87600,
            1,
            self.duration_widgets
        )

        self._add_separator(duration_frame, 1, 1)

        self._add_segment(
            duration_frame,
            "Minutes",
            self.duration_minutes,
            59,
            2,
            self.duration_widgets
        )

        self._add_separator(duration_frame, 3, 1)

        self._add_segment(
            duration_frame,
            "Seconds",
            self.duration_seconds,
            59,
            4,
            self.duration_widgets
        )

        # Exact time section
        exact_frame = ttk.LabelFrame(
            time_container,
            text="Exact date and time",
            padding=14
        )

        exact_frame.grid(
            row=0,
            column=1,
            sticky="nsew",
            padx=(7, 0)
        )

        ttk.Label(
            exact_frame,
            text="When should the action occur?"
        ).grid(row=0, column=0, columnspan=5, sticky="w", pady=(0, 12))

        ttk.Label(
            exact_frame,
            text="Date (YYYY-MM-DD)"
        ).grid(row=1, column=0, columnspan=5, sticky="w")

        self.date_entry = ttk.Entry(
            exact_frame,
            textvariable=self.target_date,
            width=18
        )

        self.date_entry.grid(
            row=2,
            column=0,
            columnspan=5,
            sticky="w",
            pady=(4, 12)
        )

        self.exact_widgets = [self.date_entry]

        self._add_segment(
            exact_frame,
            "Hour",
            self.target_hour,
            23,
            0,
            self.exact_widgets,
            start_row=3
        )

        self._add_separator(exact_frame, 1, 4)

        self._add_segment(
            exact_frame,
            "Minute",
            self.target_minute,
            59,
            2,
            self.exact_widgets,
            start_row=3
        )

        self._add_separator(exact_frame, 3, 4)

        self._add_segment(
            exact_frame,
            "Second",
            self.target_second,
            59,
            4,
            self.exact_widgets,
            start_row=3
        )

        # Quick presets
        preset_frame = ttk.Frame(container)
        preset_frame.grid(
            row=3,
            column=0,
            sticky="ew",
            pady=(0, 16)
        )

        ttk.Label(
            preset_frame,
            text="Quick presets:"
        ).pack(side="left", padx=(0, 10))

        self.preset_buttons = []

        for label, seconds in (
            ("30 minutes", 1800),
            ("1 hour", 3600)
        ):
            button = ttk.Button(
                preset_frame,
                text=label,
                command=lambda s=seconds: self._apply_preset(s)
            )

            button.pack(side="left", padx=4)
            self.preset_buttons.append(button)

        midnight_button = ttk.Button(
            preset_frame,
            text="Midnight",
            command=self._apply_midnight
        )

        midnight_button.pack(side="left", padx=4)
        self.preset_buttons.append(midnight_button)

        # Countdown panel
        self.active_frame = ttk.LabelFrame(
            container,
            text="Schedule status",
            padding=14
        )

        self.active_frame.grid(
            row=4,
            column=0,
            sticky="ew",
            pady=(0, 15)
        )

        ttk.Label(
            self.active_frame,
            textvariable=self.active_var,
            font=("Segoe UI", 11, "bold"),
            wraplength=650
        ).pack(anchor="center", pady=(0, 8))

        self.countdown_label = tk.Label(
            self.active_frame,
            textvariable=self.countdown_var,
            bg="#FFFFFF",
            fg="#172033",
            font=("Segoe UI", 34, "bold")
        )

        self.countdown_label.pack(anchor="center", pady=5)

        self.reconcile_button = ttk.Button(
            self.active_frame,
            text="I've verified that no Windows operation is pending",
            command=self._reconcile_unknown
        )

        self.reconcile_button.pack(pady=(8, 0))
        self.reconcile_button.pack_forget()

        # Status message
        self.status_label = ttk.Label(
            container,
            textvariable=self.status_var,
            wraplength=680,
            justify="center"
        )

        self.status_label.grid(
            row=5,
            column=0,
            sticky="ew",
            pady=(0, 12)
        )

        # Main actions
        button_frame = ttk.Frame(container)
        button_frame.grid(
            row=6,
            column=0,
            sticky="ew"
        )

        button_frame.columnconfigure(0, weight=1)
        button_frame.columnconfigure(1, weight=1)

        self.schedule_button = tk.Button(
            button_frame,
            text="Schedule",
            command=self._schedule,
            bg="#D9383A",
            fg="white",
            activebackground="#B82C2E",
            activeforeground="white",
            relief="flat",
            font=("Segoe UI", 11, "bold"),
            cursor="hand2",
            pady=12
        )

        self.schedule_button.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=(0, 6)
        )

        self.abort_button = tk.Button(
            button_frame,
            text="Abort",
            command=self._abort,
            bg="#2E8B57",
            fg="white",
            activebackground="#247348",
            activeforeground="white",
            relief="flat",
            font=("Segoe UI", 11, "bold"),
            cursor="hand2",
            pady=12,
            state="disabled"
        )

        self.abort_button.grid(
            row=0,
            column=1,
            sticky="ew",
            padx=(6, 0)
        )

        ttk.Label(
            container,
            text=(
                "Save your work before scheduling. "
                "Windows may force-close running applications."
            ),
            style="Subtitle.TLabel",
            wraplength=680
        ).grid(row=7, column=0, pady=(16, 0))

    # ---------------------------------------------------------
    # WIDGET HELPERS
    # ---------------------------------------------------------

    def _add_separator(self, parent, column, row):

        ttk.Label(
            parent,
            text=":",
            font=("Segoe UI", 18, "bold")
        ).grid(
            row=row,
            column=column,
            padx=2,
            pady=(16, 0)
        )

    def _add_segment(
        self,
        parent,
        label,
        variable,
        maximum,
        column,
        widget_list,
        start_row=1
    ):

        ttk.Label(
            parent,
            text=label
        ).grid(
            row=start_row,
            column=column,
            sticky="w"
        )

        widget = ttk.Spinbox(
            parent,
            from_=0,
            to=maximum,
            textvariable=variable,
            width=6,
            justify="center",
            wrap=True
        )

        widget.grid(
            row=start_row + 1,
            column=column,
            sticky="ew",
            pady=(5, 0)
        )

        widget_list.append(widget)

        return widget

    # ---------------------------------------------------------
    # INPUT BINDING
    # ---------------------------------------------------------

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

    def _set_duration_fields(self, total_seconds):

        total_seconds = max(0, int(total_seconds))

        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        seconds = total_seconds % 60

        self._is_syncing = True

        try:
            self.duration_hours.set(str(hours))
            self.duration_minutes.set(f"{minutes:02d}")
            self.duration_seconds.set(f"{seconds:02d}")

        finally:
            self._is_syncing = False

    def _set_exact_fields(self, target: datetime):

        if target.tzinfo is not None:
            target = target.astimezone().replace(tzinfo=None)

        self._is_syncing = True

        try:
            self.target_date.set(target.strftime("%Y-%m-%d"))
            self.target_hour.set(f"{target.hour:02d}")
            self.target_minute.set(f"{target.minute:02d}")
            self.target_second.set(f"{target.second:02d}")

        finally:
            self._is_syncing = False

    def _read_duration(self):

        try:
            hours = int(self.duration_hours.get())
            minutes = int(self.duration_minutes.get())
            seconds = int(self.duration_seconds.get())

        except ValueError:
            raise ValueError("Enter valid duration values.")

        if hours < 0 or hours > 87600:
            raise ValueError("Hours must be between 0 and 87600.")

        if minutes < 0 or minutes > 59:
            raise ValueError("Minutes must be between 0 and 59.")

        if seconds < 0 or seconds > 59:
            raise ValueError("Seconds must be between 0 and 59.")

        total = hours * 3600 + minutes * 60 + seconds

        if total < 1:
            raise ValueError("Duration must be greater than zero.")

        if total > MAX_TIMEOUT_SECONDS:
            raise ValueError("Duration exceeds Windows' maximum.")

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
                raise ValueError("Hour must be between 0 and 23.")

            if not 0 <= minute <= 59:
                raise ValueError("Minute must be between 0 and 59.")

            if not 0 <= second <= 59:
                raise ValueError("Second must be between 0 and 59.")

            return datetime.combine(
                selected_date,
                time(hour, minute, second)
            )

        except ValueError as exc:
            raise ValueError(
                "Enter a valid date and time."
            ) from exc

    # ---------------------------------------------------------
    # TWO-WAY TIME SYNCHRONIZATION
    # ---------------------------------------------------------

    def _duration_changed(self, *_):

        if self._is_syncing or self._locked:
            return

        try:
            duration = self._read_duration()

        except ValueError:
            return

        target = datetime.now() + timedelta(seconds=duration)

        self._set_exact_fields(target)

        self.status_var.set(
            "Exact target updated from the selected duration."
        )

    def _exact_time_changed(self, *_):

        if self._is_syncing or self._locked:
            return

        try:
            target = self._read_exact_datetime()

        except ValueError:
            return

        remaining = target.timestamp() - datetime.now().timestamp()

        if remaining <= 0:
            self.status_var.set(
                "The selected target time must be in the future."
            )
            return

        remaining = math.ceil(remaining)

        if remaining > MAX_TIMEOUT_SECONDS:
            self.status_var.set(
                "Target time exceeds Windows' maximum."
            )
            return

        self._set_duration_fields(remaining)

        self.status_var.set(
            "Duration updated from the selected target time."
        )

    def _get_target_timestamp(self):

        target = self._read_exact_datetime()
        timestamp = target.timestamp()

        if timestamp <= datetime.now().timestamp():
            raise ValueError(
                "The selected target time must be in the future."
            )

        remaining = timestamp - datetime.now().timestamp()

        if remaining > MAX_TIMEOUT_SECONDS:
            raise ValueError(
                "Target exceeds Windows' maximum timeout."
            )

        return timestamp

    # ---------------------------------------------------------
    # QUICK PRESETS
    # ---------------------------------------------------------

    def _apply_preset(self, seconds):

        self._set_duration_fields(seconds)
        self._duration_changed()

    def _apply_midnight(self):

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

    # ---------------------------------------------------------
    # ACTION SELECTION
    # ---------------------------------------------------------

    def _select_action(self, action):

        if self._locked:
            return

        self.action_var.set(action.value)
        self._update_action_buttons()

    def _update_action_buttons(self):

        selected = self.action_var.get()

        self.shutdown_button.configure(
            bg="#D9383A" if selected == "shutdown" else "#E5E9F0",
            fg="white" if selected == "shutdown" else "#344054"
        )

        self.restart_button.configure(
            bg="#D97706" if selected == "restart" else "#E5E9F0",
            fg="white" if selected == "restart" else "#344054"
        )

    # ---------------------------------------------------------
    # SCHEDULE OPERATION
    # ---------------------------------------------------------

    def _schedule(self):

        if self._locked:
            return

        try:
            target_timestamp = self._get_target_timestamp()
            action = Action(self.action_var.get())

        except ValueError as exc:
            messagebox.showerror(
                "Invalid schedule",
                str(exc),
                parent=self.root
            )
            return

        confirmed = messagebox.askyesno(
            "Confirm scheduled operation",
            (
                f"Schedule a {action.value} for "
                f"{datetime.fromtimestamp(target_timestamp).strftime('%d %b %Y, %I:%M:%S %p')}?\n\n"
                "WARNING: Windows timed shutdown/restart can "
                "force-close running applications and cause "
                "unsaved work to be lost.\n\n"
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
                "Scheduling failed",
                str(exc),
                parent=self.root
            )

            # Re-read persisted state in case Windows accepted
            # the command but database confirmation failed.
            self._load_startup_state()
            return

        self._show_scheduled(schedule)

    # ---------------------------------------------------------
    # ABORT OPERATION
    # ---------------------------------------------------------

    def _abort(self):

        if self._active_schedule is None:
            return

        confirmed = messagebox.askyesno(
            "Confirm cancellation",
            (
                "Cancel the scheduled Windows operation?\n\n"
                "Windows shutdown /a may cancel any pending "
                "system shutdown/restart, including one initiated "
                "outside this application."
            ),
            parent=self.root
        )

        if not confirmed:
            return

        try:
            schedule = self.scheduler.abort()

        except (SchedulerError, StorageError) as exc:

            messagebox.showerror(
                "Abort failed",
                str(exc),
                parent=self.root
            )

            self._load_startup_state()
            return

        self._show_ready()

        self.status_var.set(
            f"{schedule.action.value.title()} schedule cancelled."
        )

    # ---------------------------------------------------------
    # APPLICATION STATES
    # ---------------------------------------------------------

    def _set_controls_enabled(self, enabled):

        state = "normal" if enabled else "disabled"

        for widget in (
            self.duration_widgets
            + self.exact_widgets
            + self.preset_buttons
        ):
            widget.configure(state=state)

        self.shutdown_button.configure(state=state)
        self.restart_button.configure(state=state)

        self.schedule_button.configure(state=state)

    def _cancel_countdown_job(self):

        if self._countdown_job is not None:

            try:
                self.root.after_cancel(self._countdown_job)
            except tk.TclError:
                pass

            self._countdown_job = None

    def _show_ready(self):

        self._cancel_countdown_job()

        self._active_schedule = None
        self._locked = False

        self._set_controls_enabled(True)

        self.abort_button.configure(state="disabled")

        self.countdown_var.set("--:--:--")
        self.active_var.set("No active schedule")

        self.reconcile_button.pack_forget()

        self._update_action_buttons()

    def _show_scheduled(self, schedule):

        self._cancel_countdown_job()

        self._active_schedule = schedule
        self._locked = True

        self._set_controls_enabled(False)

        self.abort_button.configure(state="normal")

        self.action_var.set(schedule.action.value)
        self._update_action_buttons()

        target = datetime.fromtimestamp(
            schedule.target_timestamp
        )

        self.active_var.set(
            f"{schedule.action.value.upper()} scheduled for "
            f"{target.strftime('%A, %d %B %Y at %I:%M:%S %p')}"
        )

        self.reconcile_button.pack_forget()

        self._update_countdown()

    def _show_unknown(self, schedule):

        self._cancel_countdown_job()

        self._active_schedule = None
        self._locked = True

        self._set_controls_enabled(False)

        self.abort_button.configure(state="disabled")

        target = datetime.fromtimestamp(
            schedule.target_timestamp
        )

        self.active_var.set(
            "SCHEDULE REQUIRES VERIFICATION"
        )

        self.countdown_var.set("UNKNOWN")

        self.status_var.set(
            f"A previous {schedule.action.value} request for "
            f"{target.strftime('%d %b %Y at %I:%M:%S %p')} "
            "has an uncertain outcome. Do not schedule another "
            "operation until this is resolved."
        )

        self.reconcile_button.pack(pady=(8, 0))

    # ---------------------------------------------------------
    # COUNTDOWN
    # ---------------------------------------------------------

    def _update_countdown(self):

        schedule = self._active_schedule

        if schedule is None:
            return

        remaining = math.ceil(
            schedule.target_timestamp - datetime.now().timestamp()
        )

        if remaining <= 0:

            self._cancel_countdown_job()

            try:
                self.scheduler.recover()

                active = self.scheduler.get_active_schedule()

                if active is None:
                    self._show_ready()

                    self.status_var.set(
                        "The target time passed. The outcome "
                        "has been recorded as unverified."
                    )
                else:
                    self._show_scheduled(active)

            except Exception as exc:
                self.status_var.set(
                    f"Could not refresh schedule state: {exc}"
                )

            return

        days, remainder = divmod(remaining, 86400)
        hours, remainder = divmod(remainder, 3600)
        minutes, seconds = divmod(remainder, 60)

        if days:
            display = (
                f"{days}d {hours:02d}:{minutes:02d}:{seconds:02d}"
            )
        else:
            display = f"{hours:02d}:{minutes:02d}:{seconds:02d}"

        self.countdown_var.set(display)

        self._countdown_job = self.root.after(
            1000,
            self._update_countdown
        )

    # ---------------------------------------------------------
    # STARTUP RECOVERY
    # ---------------------------------------------------------

    def _load_startup_state(self):

        self._cancel_countdown_job()

        try:
            result = self.scheduler.recover()

        except Exception as exc:

            self._locked = True
            self._set_controls_enabled(False)

            self.status_var.set(
                "Could not verify the saved scheduling state. "
                "Scheduling has been disabled for safety."
            )

            messagebox.showerror(
                "Startup recovery failed",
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

        expired_count = len(result["expired_schedules"])

        if expired_count:
            self.status_var.set(
                f"{expired_count} previous schedule(s) elapsed. "
                "Their shutdown/restart outcomes are unverified."
            )
        else:
            self.status_var.set("Ready to schedule.")

    def _reconcile_unknown(self):

        schedule = self.scheduler.get_unresolved_schedule()

        if (
            schedule is None
            or schedule.status != ScheduleStatus.SUBMISSION_UNKNOWN
        ):
            messagebox.showerror(
                "Reconciliation unavailable",
                "The uncertain schedule could not be found.",
                parent=self.root
            )
            self._load_startup_state()
            return

        confirmed = messagebox.askyesno(
            "Verify Windows scheduling state",
            (
                "This will clear the uncertain record in this "
                "application. It will NOT cancel a Windows operation.\n\n"
                "Continue only after independently checking that "
                "no shutdown or restart remains pending.\n\n"
                "Have you verified this?"
            ),
            parent=self.root
        )

        if not confirmed:
            return

        try:
            self.scheduler.reconcile_unknown(schedule.id)

        except (SchedulerError, StorageError) as exc:

            messagebox.showerror(
                "Reconciliation failed",
                str(exc),
                parent=self.root
            )
            return

        self._show_ready()

        self.status_var.set(
            "Uncertain record reconciled following user verification."
        )

    # ---------------------------------------------------------
    # HISTORY WINDOW
    # ---------------------------------------------------------

    def _show_history(self):

        window = tk.Toplevel(self.root)

        window.title("Schedule History")
        window.geometry("760x400")
        window.minsize(600, 300)
        window.transient(self.root)

        container = ttk.Frame(window, padding=15)
        container.pack(fill="both", expand=True)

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
        tree.heading("target", text="Scheduled time")
        tree.heading("created", text="Created")
        tree.heading("status", text="Status")

        tree.column("action", width=100, anchor="center")
        tree.column("target", width=190)
        tree.column("created", width=190)
        tree.column("status", width=180)

        scrollbar = ttk.Scrollbar(
            container,
            orient="vertical",
            command=tree.yview
        )

        tree.configure(yscrollcommand=scrollbar.set)

        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        try:
            history = self.scheduler.get_history(100)

            for record in history:

                target = datetime.fromtimestamp(
                    record.target_timestamp
                ).strftime("%d %b %Y %I:%M:%S %p")

                created = datetime.fromtimestamp(
                    record.created_at
                ).strftime("%d %b %Y %I:%M:%S %p")

                tree.insert(
                    "",
                    "end",
                    values=(
                        record.action.value.title(),
                        target,
                        created,
                        record.status.value.replace(
                            "_", " "
                        ).title()
                    )
                )

        except Exception as exc:

            messagebox.showerror(
                "History error",
                str(exc),
                parent=window
            )

    # ---------------------------------------------------------


if __name__ == "__main__":

    root = tk.Tk()

    try:
        scheduler = Scheduler()
        app = ShutdownSchedulerApp(root, scheduler)

    except Exception as exc:

        messagebox.showerror(
            "Application startup failed",
            str(exc),
            parent=root
        )

        root.destroy()
        raise

    root.mainloop()
