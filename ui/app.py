
# ui/app.py

import math
import time
import tkinter as tk

from datetime import date, datetime, time as dt_time, timedelta
from tkinter import ttk, messagebox

from models import Action, Preset, ScheduleStatus
from scheduler import Scheduler, SchedulerError
from storage import StorageError

from .styles import configure_styles
from .components import create_time_segments
from .history import show_history
from .preset_dialog import PresetDialog


MAX_TIMEOUT_SECONDS = 315_360_000


class ShutdownSchedulerApp:

    def __init__(self, root: tk.Tk, scheduler: Scheduler):

        self.root = root
        self.scheduler = scheduler

        self._is_syncing = False
        self._locked = False
        self._active_schedule = None
        self._countdown_job = None
        self._time_input_mode = "duration"

        self.time_widgets = []
        self.preset_buttons = []
        self.radio_widgets = []

        self.root.title("Schedule Shutdown")
        self.root.geometry("570x610")
        self.root.minsize(520, 570)
        self.root.configure(bg="#F0F2F5")
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self._style = configure_styles(self.root)
        self.presets = self.scheduler.storage.get_presets()
        self.preset_widgets = {}

        self._create_variables()
        self._build_ui()
        self._bind_inputs()

        # Default duration and action.
        self._set_duration_fields(3600)
        self._duration_changed()
        self._update_action_button()

        # Restore previous state.
        self._load_startup_state()

        if not self._locked and self._countdown_job is None:
            self._update_countdown()

    # =========================================================
    # VARIABLES
    # =========================================================

    def _create_variables(self):

        self.action_var = tk.StringVar(
            value=Action.SHUTDOWN.value
        )

        # Duration.
        self.duration_hours = tk.StringVar(value="01")
        self.duration_minutes = tk.StringVar(value="00")
        self.duration_seconds = tk.StringVar(value="00")

        # Exact date and time.
        self.target_date = tk.StringVar()
        self.target_hour = tk.StringVar(value="00")
        self.target_minute = tk.StringVar(value="00")
        self.target_second = tk.StringVar(value="00")

        self.status_var = tk.StringVar(
            value="Ready. Set a countdown or choose an exact time."
        )
        self.current_time_var = tk.StringVar()

    # =========================================================
    # BUILD MAIN WINDOW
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

        header.columnconfigure(1, weight=1)

        self.current_time_label = ttk.Label(
            header,
            textvariable=self.current_time_var,
            font=("Segoe UI", 9, "bold"),
            foreground="#707782",
            anchor="w"
        )

        self.current_time_label.grid(
            row=0,
            column=0,
            sticky="w"
        )

        self.history_button = ttk.Button(
            header,
            text="History",
            style="Neutral.TButton",
            command=self._show_history
        )

        self.history_button.grid(
            row=0,
            column=2,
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

        duration_row, duration_widgets = create_time_segments(
            parent=self.duration_frame,
            variables=[
                self.duration_hours,
                self.duration_minutes,
                self.duration_seconds
            ],
            maximums=[87600, 59, 59],
            wrap_values=[False, True, True]
        )

        self.time_widgets.extend(duration_widgets)

        duration_row.pack(
            anchor="center",
            pady=(2, 9)
        )

        # Quick presets.
        self.preset_frame = ttk.Frame(self.duration_frame)

        self.preset_frame.pack(
            fill="x",
            pady=(2, 0)
        )

        self.add_preset_button = ttk.Button(
            self.preset_frame,
            text="Add +",
            style="AddPreset.TButton",
            command=self._add_preset
        )
        self.add_preset_button.grid(row=0, column=0, padx=4, pady=2)
        self.preset_buttons.append(self.add_preset_button)

        self.preset_frame.grid_anchor("center")
        for preset in self.presets:
            self._create_preset_button(preset)

        self.preset_frame.bind(
            "<Configure>",
            self._layout_preset_buttons
        )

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

        exact_row, exact_widgets = create_time_segments(
            parent=self.exact_frame,
            variables=[
                self.target_hour,
                self.target_minute,
                self.target_second
            ],
            maximums=[23, 59, 59],
            wrap_values=[True, True, True]
        )

        self.time_widgets.extend(exact_widgets)

        exact_row.pack(anchor="center")

        # -----------------------------------------------------
        # SECTION 3: ACTION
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
        # STATUS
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
            style="Neutral.TButton",
            command=self._reconcile_unknown
        )

        self.reconcile_button.pack_forget()

        # -----------------------------------------------------
        # SECTION 4: BOTTOM BUTTONS
        # All buttons use ttk.Button for consistent appearance.
        # -----------------------------------------------------

        self.button_frame = ttk.Frame(self.container)

        self.button_frame.grid(
            row=5,
            column=0,
            sticky="ew",
            pady=(5, 0)
        )

        # Tkinter grid weights must be integers.
        weights = [100, 100, 115, 175]

        for column, weight in enumerate(weights):

            self.button_frame.columnconfigure(
                column,
                weight=weight,
                uniform="action"
            )

        self.cancel_button = ttk.Button(
            self.button_frame,
            text="Cancel",
            style="Neutral.TButton",
            command=self._on_close
        )

        self.reset_button = ttk.Button(
            self.button_frame,
            text="Reset",
            style="Neutral.TButton",
            command=self._reset
        )

        self.abort_button = ttk.Button(
            self.button_frame,
            text="Abort",
            style="Abort.TButton",
            command=self._abort,
            state="disabled"
        )

        self.schedule_button = ttk.Button(
            self.button_frame,
            text="Schedule Shutdown",
            style="Shutdown.TButton",
            command=self._schedule
        )

        buttons = [
            self.cancel_button,
            self.reset_button,
            self.abort_button,
            self.schedule_button
        ]

        for column, button in enumerate(buttons):

            button.grid(
                row=0,
                column=column,
                sticky="ew",
                padx=3,
                pady=2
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
    # TIME FIELD HELPERS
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

        self._update_date_heading()

    def _read_duration(self, allow_zero=False):

        try:

            hours = int(self.duration_hours.get())
            minutes = int(self.duration_minutes.get())
            seconds = int(self.duration_seconds.get())

        except ValueError as exc:

            raise ValueError(
                "Enter valid hours, minutes and seconds."
            ) from exc

        if not 0 <= hours <= 87600:
            raise ValueError("Hours must be between 0 and 87600.")

        if not 0 <= minutes <= 59:
            raise ValueError("Minutes must be between 0 and 59.")

        if not 0 <= seconds <= 59:
            raise ValueError("Seconds must be between 0 and 59.")

        total = hours * 3600 + minutes * 60 + seconds

        if total < 0 or (total == 0 and not allow_zero):
            raise ValueError("Countdown must be greater than zero.")

        if total > MAX_TIMEOUT_SECONDS:
            raise ValueError("Countdown exceeds Windows' maximum timeout.")

        return total

    def _duration_target_timestamp(self, allow_zero=False):
        duration = self._read_duration(allow_zero=allow_zero)
        now = time.time()

        if duration == 0:
            return math.floor(now)

        return math.ceil(now + duration)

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
    # DATE HEADING
    # =========================================================

    def _update_date_heading(self):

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

            # LabelFrame uses text, not textvariable.
            self.exact_frame.configure(text=display)

        except ValueError:

            self.exact_frame.configure(
                text="Target Date & Time (YYYY-MM-DD)"
            )

    # =========================================================
    # TWO-WAY SYNCHRONIZATION
    # =========================================================

    def _duration_changed(self, *_):

        if self._is_syncing or self._locked:
            return

        self._time_input_mode = "duration"

        try:
            duration = self._read_duration(allow_zero=True)
            target_timestamp = self._duration_target_timestamp(
                allow_zero=True
            )
        except ValueError:
            return

        self._set_exact_fields(
            datetime.fromtimestamp(target_timestamp)
        )
        self.status_var.set(
            self._format_duration_status(duration)
        )

    @staticmethod
    def _format_duration_status(duration):

        if duration == 0:
            return "Target time is now."

        parts = []

        for unit, unit_seconds in (
            ("hour", 3600),
            ("minute", 60),
            ("second", 1)
        ):
            amount, duration = divmod(duration, unit_seconds)

            if amount:
                suffix = "" if amount == 1 else "s"
                parts.append(f"{amount} {unit}{suffix}")

        if len(parts) == 1:
            readable_duration = parts[0]
        elif len(parts) == 2:
            readable_duration = f"{parts[0]} and {parts[1]}"
        else:
            readable_duration = (
                f"{', '.join(parts[:-1])}, and {parts[-1]}"
            )

        return f"Target set for {readable_duration} from now."

    def _exact_time_changed(self, *_):

        if self._is_syncing or self._locked:
            return

        self._time_input_mode = "exact"
        self._update_date_heading()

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

        self.status_var.set("Target date and time updated.")

    def _get_target_timestamp(self):

        if self._time_input_mode == "duration":
            timestamp = self._duration_target_timestamp()
            self._set_exact_fields(
                datetime.fromtimestamp(timestamp)
            )
        else:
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
    # PRESETS
    # =========================================================

    def _create_preset_button(self, preset: Preset):
        button = ttk.Button(
            self.preset_frame,
            text=preset.name,
            style="Neutral.TButton",
            command=lambda selected=preset: self._activate_preset(selected)
        )
        button.bind(
            "<Button-3>",
            lambda event, preset_id=preset.id: self._show_preset_menu(
                event,
                preset_id
            )
        )

        self.preset_widgets[preset.id] = button
        self.preset_buttons.append(button)

    def _layout_preset_buttons(self, event=None):
        width = event.width if event is not None else self.preset_frame.winfo_width()
        if width <= 1 or not self.preset_buttons:
            return

        button_width = max(
            button.winfo_reqwidth() + 8
            for button in self.preset_buttons
        )
        columns = max(1, width // button_width)
        self.preset_frame.grid_anchor("center")

        for index, button in enumerate(self.preset_buttons):
            button.grid(
                row=index // columns,
                column=index % columns,
                padx=4,
                pady=2,
                sticky="w"
            )

    def _show_preset_menu(self, event, preset_id):
        if self._locked:
            return "break"

        menu = tk.Menu(self.root, tearoff=False)
        menu.add_command(
            label="Edit",
            command=lambda: self._edit_preset(preset_id)
        )
        menu.add_command(
            label="Delete",
            command=lambda: self._delete_preset(preset_id)
        )

        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

        return "break"

    def _add_preset(self):
        if self._locked:
            return

        dialog = PresetDialog(self.root)
        if dialog.result is None:
            return

        try:
            preset = self.scheduler.storage.create_preset(*dialog.result)
        except (StorageError, ValueError) as exc:
            messagebox.showerror(
                "Could Not Save Preset",
                str(exc),
                parent=self.root
            )
            return

        self.presets.append(preset)
        self._create_preset_button(preset)
        self.preset_frame.update_idletasks()
        self._layout_preset_buttons()

    def _edit_preset(self, preset_id):
        if self._locked:
            return

        index = next(
            (i for i, preset in enumerate(self.presets) if preset.id == preset_id),
            None
        )
        if index is None:
            return

        dialog = PresetDialog(self.root, self.presets[index])
        if dialog.result is None:
            return

        try:
            preset = self.scheduler.storage.update_preset(
                preset_id,
                *dialog.result
            )
        except (StorageError, ValueError) as exc:
            messagebox.showerror(
                "Could Not Update Preset",
                str(exc),
                parent=self.root
            )
            return

        self.presets[index] = preset
        button = self.preset_widgets[preset_id]
        button.configure(
            text=preset.name,
            command=lambda selected=preset: self._activate_preset(selected)
        )
        self.preset_frame.update_idletasks()
        self._layout_preset_buttons()

    def _delete_preset(self, preset_id):
        if self._locked:
            return

        preset = next(
            (item for item in self.presets if item.id == preset_id),
            None
        )
        if preset is None:
            return

        if not messagebox.askyesno(
            "Delete Preset",
            f"Delete the preset '{preset.name}'?",
            parent=self.root
        ):
            return

        try:
            self.scheduler.storage.delete_preset(preset_id)
        except StorageError as exc:
            messagebox.showerror(
                "Could Not Delete Preset",
                str(exc),
                parent=self.root
            )
            return

        self.presets.remove(preset)
        button = self.preset_widgets.pop(preset_id)
        self.preset_buttons.remove(button)
        button.destroy()
        self._layout_preset_buttons()

    def _activate_preset(self, preset: Preset):
        if self._locked:
            return

        if preset.kind == "duration":
            self._apply_preset(preset.value_seconds)
            return

        hour, remainder = divmod(preset.value_seconds, 3600)
        minute, second = divmod(remainder, 60)
        now = datetime.now()
        target = now.replace(
            hour=hour,
            minute=minute,
            second=second,
            microsecond=0
        )
        if target <= now:
            target += timedelta(days=1)

        self._apply_clock_preset(
            target,
            f"Target set for the next {preset.name}."
        )

    def _apply_preset(self, seconds):

        if self._locked:
            return

        self._set_duration_fields(seconds)
        self._duration_changed()

    def _apply_clock_preset(self, target, description):

        if self._locked:
            return

        self._time_input_mode = "exact"
        remaining = target.timestamp() - time.time()

        if remaining <= 0:
            self.status_var.set(
                "Could not calculate the next target time."
            )
            return

        if remaining > MAX_TIMEOUT_SECONDS:
            self.status_var.set(
                "Target exceeds Windows' maximum timeout."
            )
            return

        self._set_exact_fields(target)
        self._set_duration_fields(math.ceil(remaining))

        self.status_var.set(description)

    # =========================================================
    # ACTION SELECTION
    # =========================================================

    def _update_action_button(self):

        action = self.action_var.get()

        if action == Action.SHUTDOWN.value:

            self.schedule_button.configure(
                text="Schedule Shutdown",
                style="Shutdown.TButton"
            )

        else:

            self.schedule_button.configure(
                text="Schedule Restart",
                style="Restart.TButton"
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

        target = datetime.fromtimestamp(target_timestamp)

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

            try:
                active_schedule = self.scheduler.get_active_schedule()
            except Exception:
                self._load_startup_state()
            else:
                if active_schedule is None:
                    self._show_ready()
                else:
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

        # History and Cancel remain available.

        self.reset_button.configure(state=state)
        self.schedule_button.configure(state=state)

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
        self._update_countdown()

    # =========================================================
    # ACTIVE SCHEDULE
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

        self._set_exact_fields(target)

        self._update_action_button()

        self.reconcile_button.pack_forget()

        self._update_countdown()

    # =========================================================
    # UNKNOWN SCHEDULE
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

        self._update_countdown()

    # =========================================================
    # LIVE COUNTDOWN
    # =========================================================

    def _update_countdown(self):

        self._update_current_time()
        schedule = self._active_schedule

        if schedule is None:
            if not self._locked:
                self._update_time_preview()

            self._countdown_job = self.root.after(
                1000,
                self._update_countdown
            )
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

                self._locked = True
                self._set_inputs_enabled(False)

                self.status_var.set(
                    f"Unable to refresh scheduling state: {exc}"
                )

            return

        # Update the actual duration inputs.
        self._set_duration_fields(remaining)

        self._countdown_job = self.root.after(
            1000,
            self._update_countdown
        )

    def _update_current_time(self):
        self.current_time_var.set(
            f"{datetime.now():%a, %d %b %Y %H:%M:%S}"
        )

    def _update_time_preview(self):

        if self._time_input_mode == "duration":
            try:
                target_timestamp = self._duration_target_timestamp(
                    allow_zero=True
                )
            except ValueError:
                return

            self._set_exact_fields(
                datetime.fromtimestamp(target_timestamp)
            )
            return

        try:
            target = self._read_exact_datetime()
        except ValueError:
            return

        remaining = math.ceil(target.timestamp() - time.time())
        if remaining > MAX_TIMEOUT_SECONDS:
            return

        self._set_duration_fields(max(0, remaining))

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
        rebooted_count = len(
            result["rebooted_schedules"]
        )

        if rebooted_count:

            self.status_var.set(
                f"{rebooted_count} previous schedule(s) were cleared "
                "after Windows restarted. Whether the scheduled "
                "operation completed could not be verified."
            )

        elif expired_count:

            self.status_var.set(
                f"{expired_count} previous schedule(s) elapsed. "
                "Their outcomes remain unverified."
            )

        else:

            self.status_var.set(
                "Ready. Set a countdown or choose an exact date and time."
            )

    # =========================================================
    # RECONCILIATION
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

            self.scheduler.reconcile_unknown(schedule.id)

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
    # HISTORY
    # =========================================================

    def _show_history(self):

        show_history(
            self.root,
            self.scheduler
        )

    # =========================================================
    # CLOSE
    # =========================================================

    def _on_close(self):

        if self._active_schedule is not None:

            confirmed = messagebox.askyesno(
                "Close Schedule Shutdown",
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
