
# ui/styles.py

import tkinter as tk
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

    "add_preset": "#3B82B8",
    "add_preset_hover": "#2F6F9F",

    "group_border": "#AEB7C2",
    "group_title": "#303945",
}


def _create_radio_indicator(root, ring_color, center_color=None):
    size = 22
    scale = 8
    background = COLORS["background"]
    inner_color = "#FFFFFF"
    outer_radius = 9.5
    inner_radius = 6.5
    center_radius = 3.3
    image = tk.PhotoImage(master=root, width=size, height=size)

    def to_rgb(color):
        return tuple(
            int(color[index:index + 2], 16)
            for index in (1, 3, 5)
        )

    background_rgb = to_rgb(background)
    inner_rgb = to_rgb(inner_color)
    ring_rgb = to_rgb(ring_color)
    center_rgb = to_rgb(center_color) if center_color else None
    rows = []

    for y in range(size):
        row = []

        for x in range(size):
            channels = [0, 0, 0]

            for sample_y in range(scale):
                offset_y = y + (sample_y + 0.5) / scale - size / 2

                for sample_x in range(scale):
                    offset_x = x + (sample_x + 0.5) / scale - size / 2
                    distance = (offset_x ** 2 + offset_y ** 2) ** 0.5

                    if center_rgb and distance <= center_radius:
                        color = center_rgb
                    elif distance <= inner_radius:
                        color = inner_rgb
                    elif distance <= outer_radius:
                        color = ring_rgb
                    else:
                        color = background_rgb

                    for channel in range(3):
                        channels[channel] += color[channel]

            sample_count = scale ** 2
            row.append(
                "#{:02X}{:02X}{:02X}".format(
                    *(round(channel / sample_count) for channel in channels)
                )
            )

        rows.append("{" + " ".join(row) + "}")

    image.put(" ".join(rows), to=(0, 0))
    return image


def configure_styles(root):

    style = ttk.Style(root)

    try:
        style.theme_use("clam")
    except tk.TclError:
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

    radio_images = getattr(root, "_action_radio_images", None)

    if radio_images is None:
        disabled_color = "#A7B0BB"
        radio_images = (
            _create_radio_indicator(root, "#718096"),
            _create_radio_indicator(root, "#0B74DE", "#0B74DE"),
            _create_radio_indicator(root, disabled_color),
            _create_radio_indicator(
                root,
                disabled_color,
                disabled_color
            )
        )
        root._action_radio_images = radio_images

    if "Action.indicator" not in style.element_names():
        style.element_create(
            "Action.indicator",
            "image",
            radio_images[0],
            ("disabled", "selected", radio_images[3]),
            ("disabled", radio_images[2]),
            ("selected", radio_images[1])
        )

    style.layout(
        "Action.TRadiobutton",
        [
            (
                "Radiobutton.padding",
                {
                    "sticky": "nswe",
                    "children": [
                        ("Action.indicator", {"side": "left", "sticky": ""}),
                        (
                            "Radiobutton.focus",
                            {
                                "side": "left",
                                "sticky": "",
                                "children": [
                                    ("Radiobutton.label", {"sticky": "nswe"})
                                ]
                            }
                        )
                    ]
                }
            )
        ]
    )

    style.configure(
        "Action.TRadiobutton",
        font=("Segoe UI", 10),
        background=COLORS["background"],
        foreground=COLORS["foreground"],
        padding=(8, 8)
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

    style.configure(
        "AddPreset.TButton",
        background=COLORS["add_preset"],
        foreground="#FFFFFF"
    )

    style.map(
        "AddPreset.TButton",
        background=[
            ("pressed", COLORS["add_preset_hover"]),
            ("active", "#4B91C7")
        ],
        foreground=[
            ("!disabled", "#FFFFFF")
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
