#!/usr/bin/env python3
"""
capture_screenshots.py
======================
Helper script to generate screenshots of the GUI for documentation.
Requires the GUI to render; uses PySide6 for automatic capture.
"""

import sys
import os

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from gui.main_window import MainWindow


def main():
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName("Alpha Complex Explorer")

    window = MainWindow()
    window.show()

    def take_screenshots():
        os.makedirs("screenshots", exist_ok=True)

        # 1. Main view with default dataset selected
        window.combo_dataset.setCurrentText("circle_noise")
        window.spin_radius.setValue(0.3)
        window._run_analysis()
        app.processEvents()
        pixmap = window.grab()
        pixmap.save("screenshots/alpha_main.png")
        print("Saved screenshots/alpha_main.png")

        # 2. Demo mode capturing
        window.spin_radius.setValue(0.15)
        window._run_analysis()
        app.processEvents()
        pixmap = window.grab()
        pixmap.save("screenshots/alpha_demo_mode.png")
        print("Saved screenshots/alpha_demo_mode.png")

        # 3. Persistence close-up (just grab the right panel)
        pixmap2 = window.right_panel.grab()
        pixmap2.save("screenshots/alpha_persistence.png")
        print("Saved screenshots/alpha_persistence.png")

        window.close()
        app.quit()

    QTimer.singleShot(2000, take_screenshots)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
