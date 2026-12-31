#!/usr/bin/env python3
"""
Build script for MP4 to MP3 Converter
This script creates an executable from the Tkinter GUI application

It installs the requirements in its own "venv" folder, so that unrelated
packages on this computer do not end up in the executable.
"""

import subprocess
import sys
import venv
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
VENV_DIR = PROJECT_DIR / "venv"
VENV_PYTHON = VENV_DIR / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")


def run_command(command, description):
    """Run a command (a list of arguments) and handle errors"""
    print(f"\n{description}...")
    print(f"Running: {subprocess.list2cmdline(command)}", flush=True)

    result = subprocess.run(command, cwd=PROJECT_DIR)
    if result.returncode != 0:
        print(f"[FAIL] {description} failed")
        sys.exit(1)
    print(f"[OK] {description} completed successfully")


def main():
    print("MP4 to MP3 Converter - Build Script")
    print("=" * 40)

    if not VENV_PYTHON.exists():
        print("\nCreating virtual environment...")
        venv.create(VENV_DIR, with_pip=True)

    python = str(VENV_PYTHON)
    run_command([python, "-m", "pip", "install", "-r", "requirements_gui.txt"], "Installing requirements")

    # Paths are absolute because PyInstaller resolves them from --specpath
    icon = PROJECT_DIR / "icon.ico"
    run_command([
        python, "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name", "MP4_to_MP3_Converter",
        "--distpath", str(PROJECT_DIR / "dist"),
        "--workpath", str(PROJECT_DIR / "build"),
        "--specpath", str(PROJECT_DIR / "build"),
        "--icon", str(icon),
        "--version-file", str(PROJECT_DIR / "version_info.txt"),
        "--add-data", f"{icon}:.",
        "--collect-all", "moviepy",
        "--collect-all", "imageio",
        "--collect-all", "imageio_ffmpeg",
        "--copy-metadata", "moviepy",
        "--copy-metadata", "imageio",
        "--copy-metadata", "imageio-ffmpeg",
        "--exclude-module", "cv2",
        str(PROJECT_DIR / "mp4_to_mp3_gui.py"),
    ], "Building executable with PyInstaller")

    # Check if executable was created
    exe_name = "MP4_to_MP3_Converter.exe" if sys.platform == "win32" else "MP4_to_MP3_Converter"
    exe_path = PROJECT_DIR / "dist" / exe_name
    if not exe_path.exists():
        print("\n[FAIL] Build failed - executable not found")
        sys.exit(1)

    exe_size = exe_path.stat().st_size / (1024 * 1024)  # MB
    print("\n[OK] Build completed successfully!")
    print(f"Executable location: {exe_path}")
    print(f"Executable size: {exe_size:.1f} MB")
    print("\nPublish it on the GitHub Releases page. Do not commit it: GitHub blocks files over 100 MB.")


if __name__ == "__main__":
    main()
