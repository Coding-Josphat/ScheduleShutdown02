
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


def center_window(root: tk.Tk, vertical_offset: int = 24) -> None:
    """Center the window, with a small upward offset from screen center."""

    root.update_idletasks()

    width = root.winfo_width()
    height = root.winfo_height()
    screen_width = root.winfo_screenwidth()
    screen_height = root.winfo_screenheight()

    x = max(0, (screen_width - width) // 2)
    y = max(0, (screen_height - height) // 2 - vertical_offset)

    root.geometry(f"{width}x{height}+{x}+{y}")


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
        center_window(root)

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
