
# main.py

import sys
from pathlib import Path

import tkinter as tk
from tkinter import messagebox

from scheduler import Scheduler
from ui import ShutdownSchedulerApp


def resource_path(relative_path: str) -> Path:
    if getattr(sys, "frozen", False):
        base_path = Path(getattr(sys, "_MEIPASS"))
    else:
        base_path = Path(__file__).resolve().parent

    return base_path / relative_path


def main():

    root = tk.Tk()

    try:

        icon_path = resource_path("assets/app.ico")
        if not icon_path.is_file():
            raise FileNotFoundError(
                f"Application icon not found: {icon_path}"
            )

        root.iconbitmap(str(icon_path))
        root.iconbitmap(default=str(icon_path))

        scheduler = Scheduler()

        ShutdownSchedulerApp(
            root=root,
            scheduler=scheduler
        )

    except Exception as exc:

        messagebox.showerror(
            "Startup Error",
            f"Could not start Schedule Shutdown:\n\n{exc}",
            parent=root
        )

        root.destroy()
        return

    root.mainloop()


if __name__ == "__main__":
    main()
