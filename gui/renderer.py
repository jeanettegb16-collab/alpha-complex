"""
renderer.py
===========
Matplotlib canvas embedded inside a Qt widget for the alpha-complex visualisation.
"""

import numpy as np
import matplotlib
matplotlib.use("qtagg")
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

from PySide6.QtWidgets import QWidget, QVBoxLayout


class AlphaRenderer(QWidget):
    """
    Qt widget that shows the point cloud, edges, and filled triangles
    of an alpha complex.  It owns a matplotlib FigureCanvas internally.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.fig = Figure(figsize=(6, 6), dpi=100)
        self.canvas = FigureCanvas(self.fig)
        layout.addWidget(self.canvas)

        self.ax = self.fig.add_subplot(111)
        self.ax.set_aspect("equal")
        self.ax.set_xticks([])
        self.ax.set_yticks([])
        self.ax.autoscale(enable=False)

        # data caches (for limits computation)
        self._S = None
        self._simplices = None

    def set_data(self, S: np.ndarray, simplices: dict):
        self._S = S
        self._simplices = simplices

    def clear(self):
        self.ax.clear()
        self.ax.set_aspect("equal")
        self.ax.set_xticks([])
        self.ax.set_yticks([])
        self._S = None
        self._simplices = None
        self.canvas.draw_idle()

    def refresh(self):
        """Redraw from cached _S and _simplices."""
        if self._S is None:
            return
        S = self._S
        simplices = self._simplices or {}

        self.ax.clear()
        self.ax.set_aspect("equal")
        self.ax.set_xticks([])
        self.ax.set_yticks([])

        # draw triangles first
        for tri in simplices.get(2, []):
            i, j, k = tri
            self.ax.fill(
                [S[i, 0], S[j, 0], S[k, 0]],
                [S[i, 1], S[j, 1], S[k, 1]],
                color="#A8D5E5",
                alpha=0.7,
                zorder=1,
                edgecolor="none",
            )

        # draw edges
        for edge in simplices.get(1, []):
            i, j = edge
            self.ax.plot(
                [S[i, 0], S[j, 0]],
                [S[i, 1], S[j, 1]],
                color="#2B6CB0",
                lw=0.9,
                alpha=0.85,
                zorder=2,
            )

        # draw points
        self.ax.scatter(S[:, 0], S[:, 1], c="#1A202C", s=15, zorder=3, edgecolors="white", linewidths=0.4)

        # set limits with a little padding
        margin = 0.15
        x_min, x_max = S[:, 0].min(), S[:, 0].max()
        y_min, y_max = S[:, 1].min(), S[:, 1].max()
        dx = max(x_max - x_min, 0.1)
        dy = max(y_max - y_min, 0.1)
        self.ax.set_xlim(x_min - margin * dx, x_max + margin * dx)
        self.ax.set_ylim(y_min - margin * dy, y_max + margin * dy)

        self.canvas.draw_idle()
