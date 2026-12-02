"""
persistence_panel.py
====================
Widget that displays the persistence diagram with accessible explanations.
"""

import numpy as np
import matplotlib
matplotlib.use("qtagg")
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel


class PersistencePanel(QWidget):
    """
    Qt widget that shows the persistence diagram and a brief
    non-technical explanation.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)

        self.label = QLabel(
            "<b>Diagrama de persistencia</b><br>"
            "<span style='font-size:11px;'>"
            "• Azul = agrupaciones de puntos (H₀)<br>"
            "• Rojo = ciclos o huecos (H₁)<br>"
            "• Cerca de la diagonal → ruido o características fugaces<br>"
            "• Lejos de la diagonal → patrones robustos y reales"
            "</span>"
        )
        self.label.setWordWrap(True)
        layout.addWidget(self.label)

        self.fig = Figure(figsize=(4.2, 4.2), dpi=100)
        self.canvas = FigureCanvas(self.fig)
        layout.addWidget(self.canvas)

        self.ax = self.fig.add_subplot(111)
        self.ax.set_aspect("equal")
        self.ax.set_xlabel("Nacimiento", fontsize=9)
        self.ax.set_ylabel("Muerte", fontsize=9)
        self._setup_empty()
        self.canvas.draw_idle()

    def _setup_empty(self):
        self.ax.clear()
        self.ax.set_aspect("equal")
        self.ax.set_xlabel("Nacimiento", fontsize=9)
        self.ax.set_ylabel("Muerte", fontsize=9)
        self.ax.set_title("Persistencia topológica", fontsize=10)
        self.ax.plot([0, 1], [0, 1], "k--", lw=1, alpha=0.4)
        self.ax.text(0.5, 0.5, "Ejecute un análisis", ha="center", va="center",
                     transform=self.ax.transAxes, color="gray", fontsize=11)

    def draw(self, intervals: dict, max_radius: float):
        """
        intervals : dict {0: [(birth, death), ...], 1: [...]}
        """
        self.ax.clear()
        self.ax.set_aspect("equal")
        self.ax.set_title("Persistencia topológica", fontsize=10)
        self.ax.set_xlabel("Nacimiento", fontsize=9)
        self.ax.set_ylabel("Muerte", fontsize=9)

        # diagonal
        self.ax.plot([0, max_radius * 1.05], [0, max_radius * 1.05],
                     "k--", lw=1, alpha=0.4, label="Diagonal (ruido)")

        colors = {0: "#2B6CB0", 1: "#C53030"}
        labels = {0: "Agrupaciones (H₀)", 1: "Ciclos (H₁)"}
        markers = {0: "o", 1: "s"}
        zorders = {0: 2, 1: 4}

        for dim in [0, 1]:
            births, deaths = [], []
            for b, d in intervals.get(dim, []):
                births.append(b)
                deaths.append(d if d != float("inf") else max_radius * 1.05)
            if births:
                self.ax.scatter(
                    births, deaths,
                    c=colors[dim], marker=markers[dim],
                    s=45 + dim * 55,  # H_1 slightly larger for visibility
                    alpha=0.8,
                    edgecolors="black", linewidths=0.4,
                    label=labels[dim],
                    zorder=zorders[dim],
                )

        self.ax.set_xlim(-0.02, max_radius * 1.1)
        self.ax.set_ylim(-0.02, max_radius * 1.1)
        self.ax.legend(loc="lower right", fontsize=8)
        self.canvas.draw_idle()
