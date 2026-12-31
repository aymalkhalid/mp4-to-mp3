@echo off
REM Double-click to build the executable. All build settings are in build_exe.py.
cd /d "%~dp0"
python build_exe.py
echo.
pause
