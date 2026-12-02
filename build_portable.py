#!/usr/bin/env python3
"""
build_portable.py
=================
One-click rebuild of the standalone Windows executable.

Usage:
    python build_portable.py

Output:
    dist/AlphaComplexExplorer/        ← portable folder
    dist/AlphaComplexExplorer.exe     ← single-file version (if --onefile is added)
"""

import subprocess
import sys
import shutil
import os


def main():
    # Clean previous builds
    for folder in ("build", "dist"):
        if os.path.isdir(folder):
            print(f"Removing {folder}/ ...")
            shutil.rmtree(folder)

    # PyInstaller command (directory mode for faster startup and smaller total)
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--windowed",
        "--name", "AlphaComplexExplorer",
        "--add-data", "datasets;datasets",
        "--add-data", "alpha_complex.py;.",
        "--add-data", "gui;gui",
        "--hidden-import", "daqp",
        "--hidden-import", "PySide6.QtCore",
        "--hidden-import", "PySide6.QtWidgets",
        "--hidden-import", "PySide6.QtGui",
        "--hidden-import", "matplotlib.backends.backend_qtagg",
        "app.py",
    ]

    print("Running PyInstaller...")
    print(" ".join(cmd))
    subprocess.run(cmd, check=True)

    print("\n[OK] Build complete.")
    print("   Portable folder: dist/AlphaComplexExplorer/")
    print("   Run: dist/AlphaComplexExplorer/AlphaComplexExplorer.exe")


if __name__ == "__main__":
    main()
