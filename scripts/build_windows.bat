@echo off
setlocal
cd /d "%~dp0.."

echo [1/2] Syncing project environment and build tools...
uv sync --dev
if errorlevel 1 goto :failed

echo.
echo [2/2] Building Shutdown Scheduler (onedir)...
uv run pyinstaller --clean --noconfirm ShutdownScheduler.spec
if errorlevel 1 goto :failed

echo.
echo Build completed successfully.
echo Output: dist\ShutdownScheduler\ShutdownScheduler.exe
echo Copy or distribute the entire dist\ShutdownScheduler folder.
pause
exit /b 0

:failed
echo.
echo Build failed. Review the error messages above.
pause
exit /b 1
