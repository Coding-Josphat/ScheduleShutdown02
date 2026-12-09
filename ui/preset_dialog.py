import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from models import Preset


MAX_PRESET_SECONDS = 315_360_000
PRESET_KINDS = {
    "Countdown duration": "duration",
    "Time of day": "clock"
}


class PresetDialog(simpledialog.Dialog):

    def __init__(self, parent, preset: Preset | None = None):
        self.preset = preset
        self.result = None
        self._validated_result = None
        title = "Add Preset" if preset is None else "Edit Preset"
        super().__init__(parent, title)

    def body(self, master):
        preset = self.preset
        kind = preset.kind if preset is not None else "duration"
        value_seconds = preset.value_seconds if preset is not None else 0
        hours, remainder = divmod(value_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)

        self.name_var = tk.StringVar(
            master,
            value=preset.name if preset is not None else ""
        )
        self.kind_var = tk.StringVar(
            master,
            value=next(
                label for label, value in PRESET_KINDS.items()
                if value == kind
            )
        )
        self.hour_var = tk.StringVar(master, value=f"{hours:02d}")
        self.minute_var = tk.StringVar(master, value=f"{minutes:02d}")
        self.second_var = tk.StringVar(master, value=f"{seconds:02d}")

        ttk.Label(master, text="Name").grid(
            row=0, column=0, sticky="w", padx=(0, 10), pady=4
        )
        self.name_entry = ttk.Entry(
            master,
            textvariable=self.name_var,
            width=28
        )
        self.name_entry.grid(
            row=0, column=1, columnspan=3, sticky="ew", pady=4
        )

        ttk.Label(master, text="Preset type").grid(
            row=1, column=0, sticky="w", padx=(0, 10), pady=4
        )
        self.kind_combo = ttk.Combobox(
            master,
            textvariable=self.kind_var,
            values=tuple(PRESET_KINDS),
            state="readonly",
            width=24
        )
        self.kind_combo.grid(
            row=1, column=1, columnspan=3, sticky="ew", pady=4
        )
        self.kind_combo.bind(
            "<<ComboboxSelected>>",
            self._update_value_description
        )

        self.value_description = ttk.Label(master)
        self.value_description.grid(
            row=2, column=0, columnspan=4, sticky="w", pady=(8, 2)
        )
        self._update_value_description()

        values = (
            ("Hours", self.hour_var),
            ("Minutes", self.minute_var),
            ("Seconds", self.second_var)
        )

        for column, (label, variable) in enumerate(values, start=1):
            ttk.Label(master, text=label).grid(
                row=3, column=column, padx=3, pady=(2, 0)
            )
            ttk.Entry(
                master,
                textvariable=variable,
                width=6,
                justify="center"
            ).grid(
                row=4, column=column, padx=3, pady=4
            )

        master.columnconfigure(1, weight=1)
        return self.name_entry

    def _update_value_description(self, _event=None):
        if self.kind_var.get() == "Time of day":
            description = "Time of day (24-hour HH : MM : SS)"
        else:
            description = "Countdown duration (HH : MM : SS)"

        self.value_description.configure(text=description)

    def _show_validation_error(self, message):
        messagebox.showerror(
            "Invalid Preset",
            message,
            parent=self
        )
        return False

    def validate(self):
        name = self.name_var.get().strip()
        if not name:
            return self._show_validation_error(
                "Enter a name for the preset."
            )

        if len(name) > 40:
            return self._show_validation_error(
                "Preset names must be 40 characters or fewer."
            )

        try:
            hours = int(self.hour_var.get())
            minutes = int(self.minute_var.get())
            seconds = int(self.second_var.get())
        except ValueError:
            return self._show_validation_error(
                "Enter whole numbers for hours, minutes, and seconds."
            )

        kind = PRESET_KINDS.get(self.kind_var.get())
        if kind == "duration":
            if not 0 <= hours <= 87600:
                return self._show_validation_error(
                    "Duration hours must be between 0 and 87600."
                )
        elif kind == "clock":
            if not 0 <= hours <= 23:
                return self._show_validation_error(
                    "Clock hours must be between 0 and 23."
                )
        else:
            return self._show_validation_error(
                "Select a valid preset type."
            )

        if not 0 <= minutes <= 59 or not 0 <= seconds <= 59:
            return self._show_validation_error(
                "Minutes and seconds must be between 0 and 59."
            )

        value_seconds = hours * 3600 + minutes * 60 + seconds
        if kind == "duration" and not 1 <= value_seconds <= MAX_PRESET_SECONDS:
            return self._show_validation_error(
                "Countdown presets must be between 1 second and 10 years."
            )

        self._validated_result = (name, kind, value_seconds)
        return True

    def apply(self):
        self.result = self._validated_result
