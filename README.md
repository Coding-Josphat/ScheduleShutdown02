# Shutdown Scheduler

A lightweight Windows desktop utility for scheduling a computer shutdown or restart.

The application is built with Python's standard-library `tkinter` GUI toolkit and SQLite for local history storage. The UI is organised as a Python package so the main window, reusable controls, styling and history view remain separate.

## Features

- Schedule a Windows shutdown or restart.
- Set an operation using a countdown or an exact local date and time.
- Synchronise the duration and target date/time inputs.
- Built-in quick presets: **30 min**, **1 hour**, **2 hours**, **Midnight**, and **12:30 AM**.
- Display the remaining time for an active schedule.
- Abort a pending operation from the application.
- View recent schedule history.
- Restore the application's recorded schedule state when it is reopened.
- Store history locally in SQLite, outside the source folder.

> **Important:** Windows timed shutdown/restart commands can force-close running applications. Save your work before scheduling an operation. Closing Shutdown Scheduler does not cancel a command already submitted to Windows.

## Requirements

- Windows 10 or Windows 11.
- Python 3.10 or later for running from source.
- [uv](https://docs.astral.sh/uv/) for environment and dependency management.

The application itself uses Python's standard library. PyInstaller is used only when building the distributable application folder.

## Project structure

```text
ShutdownScheduler/
├── main.py
├── engine.py
├── scheduler.py
├── storage.py
├── models.py
├── pyproject.toml
├── ShutdownScheduler.spec
├── build_windows.bat
├── README.md
├── assets/
│   └── app.ico
├── ui/
│   ├── __init__.py
│   ├── app.py
│   ├── styles.py
│   ├── components.py
│   └── history.py
└── tests/
    ├── test_engine.py
    ├── test_storage.py
    └── test_scheduler.py
```

Your project may contain additional files. Keep the existing modules and tests; the files in this packaging setup are additions or integration points.

## Install uv

On Windows, one option is to install uv using PowerShell:

```powershell
winget install --id=astral-sh.uv -e
```

Alternatively, follow the official [uv installation instructions](https://docs.astral.sh/uv/getting-started/installation/).

Open a terminal in the project root (the directory containing `main.py` and `pyproject.toml`).

## Run the application with uv

Create/update the virtual environment and install the development tools:

```powershell
uv sync --dev
```

Run the application:

```powershell
uv run python main.py
```

Run the tests:

```powershell
uv run python -m unittest discover -s tests -v
```

You can also run the application with the environment's Python interpreter after syncing:

```powershell
.venv\Scripts\python.exe main.py
```

## Local application data

The SQLite database is stored under the current Windows user's local application-data directory, not in the project folder:

```text
%LOCALAPPDATA%\ShutdownScheduler\scheduler.db
```

This keeps schedule history separate from source code and from the packaged application directory. Rebuilding or replacing the executable folder should not delete this database.

Do not delete this database when updating the application if you want to retain schedule history.

## Application icon

The Windows icon is supplied at:

```text
assets\app.ico
```

The icon must be used in two places:

1. PyInstaller embeds it as the executable's file icon.
2. `main.py` loads it into the Tkinter window and taskbar icon.

Add the following imports and helper to the top of `main.py`:

```python
import sys
from pathlib import Path


def resource_path(relative_path: str) -> Path:
    """Resolve a resource in development and in a PyInstaller build."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base_path = Path(sys._MEIPASS)
    else:
        base_path = Path(__file__).resolve().parent

    return base_path / relative_path
```

Immediately after creating the Tk root in `main()`:

```python
root = tk.Tk()

icon_path = resource_path("assets/app.ico")
if icon_path.is_file():
    try:
        root.iconbitmap(default=str(icon_path))
    except tk.TclError:
        # The application can still run if Windows rejects the window icon.
        pass
```

Keep your existing scheduler and `ShutdownSchedulerApp` initialization after this code. The icon is added to the PyInstaller bundle by `ShutdownScheduler.spec` below.

## Build a Windows application folder (PyInstaller onedir)

The project is configured for **directory mode**, not a one-file executable. This produces an application folder containing the `.exe`, Python runtime files, Tcl/Tk resources and dependencies.

First install the build dependency:

```powershell
uv sync --dev
```

Build from the project root:

```powershell
uv run pyinstaller --clean --noconfirm ShutdownScheduler.spec
```

Or run:

```powershell
.\build_windows.bat
```

The output will be:

```text
dist/
└── ShutdownScheduler/
    ├── ShutdownScheduler.exe
    └── _internal/
        ├── ... Python and library files ...
        └── assets/
            └── app.ico
```

Run the application by double-clicking:

```text
dist\ShutdownScheduler\ShutdownScheduler.exe
```

**Distribute the entire `dist\ShutdownScheduler` folder.** Do not copy only the `.exe`; the `_internal` directory contains files required by the application. You can zip the whole `ShutdownScheduler` folder when sharing it with another Windows PC.

Build the Windows executable on Windows. PyInstaller is not a cross-compiler, so a build made on another operating system will not produce a native Windows executable.

## Rebuild cleanly

If a previous build is stale, remove the generated folders and rebuild:

```powershell
Remove-Item -Recurse -Force build, dist -ErrorAction SilentlyContinue
uv run pyinstaller --clean --noconfirm ShutdownScheduler.spec
```

This removes build output only. It does **not** remove the SQLite database in `%LOCALAPPDATA%`.

## Git notes

Commit the following files so other development machines can reproduce the build:

- `pyproject.toml` (or merge the PyInstaller development dependency into your existing file).
- `ShutdownScheduler.spec`.
- `build_windows.bat`.
- `assets/app.ico`.
- `README.md`.

Do not commit generated `build/` or `dist/` directories, `.venv/`, or the user's SQLite database.

## Troubleshooting

### `uv sync --dev` does not install PyInstaller

Check that `pyproject.toml` contains the `dev` dependency group shown in this repository's template, then run `uv sync --dev` again.

### The executable starts but has no application window icon

Check that `main.py` uses `resource_path("assets/app.ico")` and that `ShutdownScheduler.spec` includes the icon in its `datas` list. Rebuild after changing either file.

### The executable does not start when moved

Move or copy the entire `dist\ShutdownScheduler` folder, including `_internal`. The executable is not intended to be copied on its own.

### Schedule history appears missing

The database is stored in `%LOCALAPPDATA%\ShutdownScheduler\scheduler.db`, not beside the executable. Check that location under the Windows account used to run the application.

## Safety note

The application submits power commands to Windows. The Windows timed shutdown/restart behaviour may close running applications and risk unsaved work. Confirm the target carefully and save open documents before scheduling.
