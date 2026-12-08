
# ui/history.py

import tkinter as tk

from datetime import datetime
from tkinter import ttk, messagebox


def show_history(parent, scheduler):

    window = tk.Toplevel(parent)

    window.title("Schedule History")
    window.geometry("790x420")
    window.minsize(620, 320)
    window.transient(parent)

    container = ttk.Frame(
        window,
        padding=15
    )

    container.pack(
        fill="both",
        expand=True
    )

    container.columnconfigure(0, weight=1)
    container.rowconfigure(1, weight=1)

    ttk.Label(
        container,
        text="Schedule History",
        font=("Segoe UI", 15, "bold")
    ).grid(
        row=0,
        column=0,
        sticky="w",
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

    tree.grid(
        row=1,
        column=0,
        sticky="nsew"
    )

    scrollbar.grid(
        row=1,
        column=1,
        sticky="ns"
    )

    try:

        records = scheduler.get_history(100)

        for record in records:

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

        if not records:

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

    return window
