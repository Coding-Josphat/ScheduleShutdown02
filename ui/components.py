
# ui/components.py

from tkinter import ttk


def create_time_segments(
    parent,
    variables,
    maximums,
    wrap_values
):
    """
    Build a segmented HH:MM:SS input.

    Returns:
        frame: Parent frame containing the time controls.
        widgets: List of Spinbox widgets.
    """

    row = ttk.Frame(parent)
    widgets = []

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
            font=("Segoe UI", 22, "bold"),
            style="Time.TSpinbox"
        )

        spinbox.pack()

        widgets.append(spinbox)

        if index < 2:

            ttk.Label(
                row,
                text=":",
                font=("Segoe UI", 22, "bold"),
                foreground="#555555"
            ).grid(
                row=0,
                column=index * 2 + 1,
                padx=2
            )

    return row, widgets
