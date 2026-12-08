
# main.py

import tkinter as tk
from tkinter import messagebox

from scheduler import Scheduler
from ui import ShutdownSchedulerApp


def main():

    root = tk.Tk()

    try:
        scheduler = Scheduler()

        app = ShutdownSchedulerApp(
            root=root,
            scheduler=scheduler
        )

    except Exception as exc:

        messagebox.showerror(
            "Startup Error",
            f"Could not start Shutdown Scheduler:\n\n{exc}",
            parent=root
        )

        root.destroy()
        return

    root.mainloop()


if __name__ == "__main__":
    main()
