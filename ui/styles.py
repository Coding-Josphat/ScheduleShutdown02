
# ui/styles.py

from tkinter import ttk


COLORS = {
    "background": "#F0F2F5",
    "foreground": "#252525",
    "muted": "#707782",

    "shutdown": "#DF5555",
    "shutdown_hover": "#CA4141",
    "shutdown_disabled_bg": "#F2DCDC",
    "shutdown_disabled_fg": "#895454",

    "restart": "#E69A3A",
    "restart_hover": "#CC8128",
    "restart_disabled_bg": "#F4E8D5",
    "restart_disabled_fg": "#886B42",

    "abort": "#269866",
    "abort_hover": "#18794E",
    "abort_disabled_bg": "#DFEEE5",
    "abort_disabled_fg": "#496B57",

    "neutral": "#E4E8ED",
    "neutral_hover": "#D7DDE5",

    "group_border": "#AEB7C2",
    "group_title": "#303945",
}


def configure_styles(root):

    style = ttk.Style(root)

    try:
        style.theme_use("clam")
    except ttk.TclError:
        pass

    # ---------------------------------------------------------
    # GENERAL
    # ---------------------------------------------------------

    style.configure(
        "TFrame",
        background=COLORS["background"]
    )

    style.configure(
        "TLabel",
        background=COLORS["background"],
        foreground=COLORS["foreground"],
        font=("Segoe UI", 9)
    )

    style.configure(
        "Header.TLabel",
        font=("Segoe UI", 20, "bold"),
        foreground="#202020"
    )

    # ---------------------------------------------------------
    # GROUP BOXES
    # ---------------------------------------------------------

    style.configure(
        "Group.TLabelframe",
        background=COLORS["background"],
        borderwidth=2,
        bordercolor=COLORS["group_border"],
        relief="groove"
    )

    style.configure(
        "Group.TLabelframe.Label",
        background=COLORS["background"],
        foreground=COLORS["group_title"],
        font=("Segoe UI", 10, "bold")
    )

    # ---------------------------------------------------------
    # TIME INPUTS
    # ---------------------------------------------------------

    style.configure(
        "Time.TSpinbox",
        font=("Segoe UI", 16, "bold"),
        padding=(3, 5),
        arrowsize=23
    )

    style.configure(
        "Date.TEntry",
        font=("Segoe UI", 10),
        padding=4
    )

    # ---------------------------------------------------------
    # RADIO BUTTONS
    # ---------------------------------------------------------

    style.configure(
        "Action.TRadiobutton",
        font=("Segoe UI", 10),
        background=COLORS["background"]
    )

    # ---------------------------------------------------------
    # COMMON BUTTON FOUNDATION
    # ---------------------------------------------------------

    style.configure(
        "TButton",
        font=("Segoe UI", 9, "bold"),
        padding=(9, 8),
        borderwidth=1,
        relief="raised"
    )

    style.configure(
        "Neutral.TButton",
        background=COLORS["neutral"],
        foreground="#263247"
    )

    style.map(
        "Neutral.TButton",
        background=[
            ("pressed", "#CBD2DB"),
            ("active", COLORS["neutral_hover"])
        ],
        foreground=[
            ("disabled", "#777F8B")
        ]
    )

    # ---------------------------------------------------------
    # ABORT BUTTON
    # ---------------------------------------------------------

    style.configure(
        "Abort.TButton",
        background=COLORS["abort"],
        foreground="#FFFFFF"
    )

    style.map(
        "Abort.TButton",
        background=[
            ("disabled", COLORS["abort_disabled_bg"]),
            ("pressed", COLORS["abort_hover"]),
            ("active", "#35A877")
        ],
        foreground=[
            ("disabled", COLORS["abort_disabled_fg"]),
            ("!disabled", "#FFFFFF")
        ]
    )

    # ---------------------------------------------------------
    # SHUTDOWN BUTTON
    # ---------------------------------------------------------

    style.configure(
        "Shutdown.TButton",
        background=COLORS["shutdown"],
        foreground="#FFFFFF"
    )

    style.map(
        "Shutdown.TButton",
        background=[
            ("disabled", COLORS["shutdown_disabled_bg"]),
            ("pressed", COLORS["shutdown_hover"]),
            ("active", "#EA6A6A")
        ],
        foreground=[
            ("disabled", COLORS["shutdown_disabled_fg"]),
            ("!disabled", "#FFFFFF")
        ]
    )

    # ---------------------------------------------------------
    # RESTART BUTTON
    # ---------------------------------------------------------

    style.configure(
        "Restart.TButton",
        background=COLORS["restart"],
        foreground="#FFFFFF"
    )

    style.map(
        "Restart.TButton",
        background=[
            ("disabled", COLORS["restart_disabled_bg"]),
            ("pressed", COLORS["restart_hover"]),
            ("active", "#EFAE58")
        ],
        foreground=[
            ("disabled", COLORS["restart_disabled_fg"]),
            ("!disabled", "#FFFFFF")
        ]
    )

    return style
