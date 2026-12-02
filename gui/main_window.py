"""
main_window.py
==============
Main application window for the Alpha Complex GUI.
Layout: central renderer, left control panel, right results/persistence panel.
"""

import numpy as np
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal, Slot
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QLabel, QPushButton, QComboBox, QSlider, QFileDialog,
    QMessageBox, QGroupBox, QProgressBar, QSpinBox,
    QLineEdit, QDoubleSpinBox,
)

from gui.renderer import AlphaRenderer
from gui.persistence_panel import PersistencePanel
from gui.dataset_manager import DatasetManager
from gui.alpha_engine import AlphaEngine


# ── styles ──────────────────────────────────────────────────────────
STYLE_SHEET = """
QMainWindow {
    background-color: #F7FAFC;
}
QGroupBox {
    font-weight: bold;
    border: 1px solid #CBD5E0;
    border-radius: 6px;
    margin-top: 8px;
    padding-top: 8px;
    background-color: #FFFFFF;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 8px;
    padding: 0 4px;
    color: #2D3748;
}
QPushButton {
    background-color: #2B6CB0;
    color: white;
    border-radius: 4px;
    padding: 8px 16px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #2C5282;
}
QPushButton:pressed {
    background-color: #1A365D;
}
QPushButton:disabled {
    background-color: #A0AEC0;
}
QComboBox, QLineEdit {
    padding: 4px 8px;
    border: 1px solid #CBD5E0;
    border-radius: 4px;
    background-color: #FFFFFF;
}
QSlider::groove:horizontal {
    height: 6px;
    background: #E2E8F0;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    width: 16px;
    height: 16px;
    margin: -5px 0;
    border-radius: 8px;
    background: #2B6CB0;
}
QLabel {
    color: #2D3748;
}
"""

# ── main window ─────────────────────────────────────────────────────
class MainWindow(QMainWindow):
    # emitted when analysis starts/ends so the UI can show progress
    analysis_started = Signal()
    analysis_finished = Signal(dict)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Alpha Complex Explorer")
        self.setMinimumSize(1200, 750)
        self.setStyleSheet(STYLE_SHEET)

        self._S: np.ndarray | None = None
        self._engine: AlphaEngine | None = None
        self._current_result: dict | None = None

        # demo timer
        self._demo_timer = QTimer(self)
        self._demo_timer.setInterval(700)
        self._demo_timer.timeout.connect(self._demo_step)
        self._demo_values = []
        self._demo_idx = 0

        self._build_ui()

    # ------------------------------------------------------------------
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        hlayout = QHBoxLayout(central)
        hlayout.setContentsMargins(12, 12, 12, 12)
        hlayout.setSpacing(12)

        # ── left: controls ──
        self.left_panel = QWidget()
        self.left_panel.setFixedWidth(260)
        left_v = QVBoxLayout(self.left_panel)
        left_v.setAlignment(Qt.AlignTop)
        left_v.setSpacing(10)

        # Dataset selector
        grp_dataset = QGroupBox("Conjunto de datos")
        v_ds = QVBoxLayout(grp_dataset)
        self.combo_dataset = QComboBox()
        self.combo_dataset.addItems(["Seleccionar..."] + DatasetManager.names())
        self.combo_dataset.currentTextChanged.connect(self._on_dataset_changed)
        v_ds.addWidget(self.combo_dataset)

        self.btn_regenerate = QPushButton("Regenerar datos")
        self.btn_regenerate.setEnabled(False)
        self.btn_regenerate.clicked.connect(self._regenerate)
        v_ds.addWidget(self.btn_regenerate)

        self.btn_load_csv = QPushButton("Cargar CSV...")
        self.btn_load_csv.clicked.connect(self._load_csv)
        v_ds.addWidget(self.btn_load_csv)

        left_v.addWidget(grp_dataset)

        # Parameters
        grp_params = QGroupBox("Parámetros de análisis")
        v_par = QVBoxLayout(grp_params)

        row_rad = QWidget()
        row_rl = QHBoxLayout(row_rad)
        row_rl.setContentsMargins(0, 0, 0, 0)
        row_rl.addWidget(QLabel("Radio (α):"))
        self.spin_radius = QDoubleSpinBox()
        self.spin_radius.setRange(0.01, 2.0)
        self.spin_radius.setDecimals(2)
        self.spin_radius.setSingleStep(0.01)
        self.spin_radius.setValue(0.3)
        self.spin_radius.valueChanged.connect(self._on_radius_spin)
        row_rl.addWidget(self.spin_radius)
        v_par.addWidget(row_rad)

        self.slider_radius = QSlider(Qt.Horizontal)
        self.slider_radius.setRange(1, 200)
        self.slider_radius.setValue(30)
        self.slider_radius.valueChanged.connect(self._on_slider_changed)
        v_par.addWidget(self.slider_radius)

        self.cmb_preset = QComboBox()
        self.cmb_preset.addItems(["Radios sugeridos", "0.1", "0.2", "0.35", "0.6", "1.0"])
        self.cmb_preset.currentTextChanged.connect(self._on_preset)
        v_par.addWidget(self.cmb_preset)

        self.btn_run = QPushButton("Ejecutar análisis")
        self.btn_run.clicked.connect(self._run_analysis)
        v_par.addWidget(self.btn_run)

        self.btn_play = QPushButton("Reproducir evolución")
        self.btn_play.clicked.connect(self._toggle_demo)
        v_par.addWidget(self.btn_play)

        self.btn_stop = QPushButton("Detener")
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self._stop_demo)
        v_par.addWidget(self.btn_stop)

        left_v.addWidget(grp_params)

        # Guided explanation
        grp_guide = QGroupBox("Qué estamos viendo")
        v_guide = QVBoxLayout(grp_guide)
        self.label_guide = QLabel(
            "Seleccione un conjunto de datos y pulse <b>Ejecutar análisis</b> para comenzar."
        )
        self.label_guide.setWordWrap(True)
        self.label_guide.setTextFormat(Qt.RichText)
        v_guide.addWidget(self.label_guide)
        left_v.addWidget(grp_guide)

        left_v.addStretch()
        hlayout.addWidget(self.left_panel)

        # ── centre: renderer ──
        self.renderer = AlphaRenderer()
        hlayout.addWidget(self.renderer, stretch=1)

        # ── right: results + persistence ──
        self.right_panel = QWidget()
        self.right_panel.setFixedWidth(300)
        right_v = QVBoxLayout(self.right_panel)
        right_v.setAlignment(Qt.AlignTop)
        right_v.setSpacing(10)

        # Metrics
        grp_metrics = QGroupBox("Métricas")
        v_met = QVBoxLayout(grp_metrics)
        self.lbl_points = QLabel("Puntos: —")
        self.lbl_vertices = QLabel("Vértices: —")
        self.lbl_edges = QLabel("Aristas: —")
        self.lbl_triangles = QLabel("Triángulos: —")
        self.lbl_b0 = QLabel("Agrupaciones (b₀): —")
        self.lbl_b1 = QLabel("Ciclos (b₁): —")
        for lbl in (self.lbl_points, self.lbl_vertices, self.lbl_edges,
                    self.lbl_triangles, self.lbl_b0, self.lbl_b1):
            v_met.addWidget(lbl)
        right_v.addWidget(grp_metrics)

        # Insights / interpretation
        grp_interp = QGroupBox("Interpretación")
        v_interp = QVBoxLayout(grp_interp)
        self.label_interp = QLabel("Inicie un análisis para ver la interpretación.")
        self.label_interp.setWordWrap(True)
        v_interp.addWidget(self.label_interp)
        right_v.addWidget(grp_interp)

        # Persistence
        self.persistence = PersistencePanel()
        right_v.addWidget(self.persistence, stretch=1)

        hlayout.addWidget(self.right_panel)

    # ------------------------------------------------------------------
    # Dataset handling
    # ------------------------------------------------------------------
    def _on_dataset_changed(self, name: str):
        if name in ("Seleccionar...", ""):
            self._S = None
            self._engine = None
            self.btn_regenerate.setEnabled(False)
            self.renderer.clear()
            return
        try:
            self._S = DatasetManager.get(name)
            self._engine = AlphaEngine(self._S)
            self.btn_regenerate.setEnabled(True)
            self._reset_renderer()
            self._update_guide(f"Cargado conjunto <b>{name}</b>. Pulse <b>Ejecutar análisis</b>.")
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def _regenerate(self):
        name = self.combo_dataset.currentText()
        if name in DatasetManager.names():
            self._on_dataset_changed(name)

    def _load_csv(self):
        path, _ = QFileDialog.getOpenFileName(self, "Cargar CSV", "", "CSV (*.csv)")
        if not path:
            return
        try:
            self._S = DatasetManager.load_csv(path)
            self._engine = AlphaEngine(self._S)
            self.btn_regenerate.setEnabled(False)
            self.combo_dataset.setCurrentIndex(0)
            self._reset_renderer()
            self._update_guide(f"Cargado CSV con {len(self._S)} puntos.")
        except Exception as e:
            QMessageBox.critical(self, "Error al cargar CSV", str(e))

    def _reset_renderer(self):
        self.renderer.clear()
        if self._S is not None:
            self.renderer.set_data(self._S, {0: [(i,) for i in range(len(self._S))]})
            self.renderer.refresh()

    # ------------------------------------------------------------------
    # Radius controls
    # ------------------------------------------------------------------
    def _on_slider_changed(self, val: int):
        r = val / 100.0
        self.spin_radius.blockSignals(True)
        self.spin_radius.setValue(r)
        self.spin_radius.blockSignals(False)
        self._run_analysis()

    def _on_radius_spin(self, val: float):
        iv = int(round(val * 100))
        self.slider_radius.blockSignals(True)
        self.slider_radius.setValue(iv)
        self.slider_radius.blockSignals(False)
        self._run_analysis()

    def _on_preset(self, txt: str):
        try:
            r = float(txt)
        except ValueError:
            return
        self.spin_radius.blockSignals(True)
        self.spin_radius.setValue(r)
        self.spin_radius.blockSignals(False)
        self.slider_radius.blockSignals(True)
        self.slider_radius.setValue(int(round(r * 100)))
        self.slider_radius.blockSignals(False)
        self._run_analysis()

    # ------------------------------------------------------------------
    # Analysis
    # ------------------------------------------------------------------
    def _run_analysis(self):
        if self._engine is None:
            self._update_guide("Seleccione un dataset primero.")
            return

        r = self.spin_radius.value()
        try:
            result = self._engine.analyze(r, d=2)
        except Exception as e:
            QMessageBox.critical(self, "Error en análisis", str(e))
            return

        self._current_result = result
        self._update_ui(result)
        self._update_guide(result)
        self.renderer.set_data(self._S, result["simplices"])
        self.renderer.refresh()
        self._compute_persistence_if_needed()

    def _compute_persistence_if_needed(self):
        if self._engine is None or self._current_result is None:
            return
        try:
            # Use max radius = current radius + small buffer for the diagram
            max_r = max(self.spin_radius.value(), 0.6)
            # We can only show persistence up to the *current* max radius computed,
            # but for a nice demo we recompute at the largest radius the dataset supports
            simplices, weights, _ = self._engine.compute(max_r, d=2)
            intervals = self._engine.persistence(simplices, weights)
            self.persistence.draw(intervals, max_r)
        except Exception:
            pass

    def _update_ui(self, result: dict):
        self.lbl_points.setText(f"Puntos: {self._engine.num_points}")
        self.lbl_vertices.setText(f"Vértices: {result['num_vertices']}")
        self.lbl_edges.setText(f"Aristas: {result['num_edges']}")
        self.lbl_triangles.setText(f"Triángulos: {result['num_triangles']}")
        self.lbl_b0.setText(f"Agrupaciones (b₀): {result['b0']}")
        self.lbl_b1.setText(f"Ciclos (b₁): {result['b1']}")

        v = result["num_vertices"]
        e = result["num_edges"]
        t = result["num_triangles"]
        b0 = result["b0"]
        b1 = result["b1"]

        interp = []
        if b0 == 1 and b1 == 1:
            interp.append("Detectamos <b>una sola agrupación conectada</b> con <b>un ciclo</b>. "
                          "Esto indica una <span style='color:#C53030'>forma circular robusta</span>.")
        elif b0 == 1 and b1 == 0:
            interp.append("Hay <b>una agrupación conectada</b> y <b>sin ciclos</b>. "
                          "La estructura se ha cerrado y rellenado completamente.")
        elif b0 > 1:
            interp.append(f"Identificamos <b>{b0} agrupaciones separadas</b>. "
                          "A medida que aumenta el radio, se irán conectando.")
        if b1 > 1:
            interp.append(f"Detectamos <b>{b1} ciclos</b>, lo que sugiere múltiples estructuras circulares.")
        if e > 0 and b1 == 0 and b0 == 1:
            interp.append("Todas las aristas forman una región conexa sin huecos.")
        if result["num_triangles"] > result["num_edges"] // 3:
            interp.append("Muchos triángulos rellenos indican una región densa y sólida.")

        self.label_interp.setText("<br><br>".join(interp) if interp else "Estructura sin patrones claros.")

    def _update_guide(self, obj):
        if isinstance(obj, str):
            self.label_guide.setText(obj)
        elif isinstance(obj, dict):
            r = self.spin_radius.value()
            b0 = obj["b0"]
            b1 = obj["b1"]
            if r < 0.15:
                txt = (f"Radio pequeño ({r}): los puntos están casi aislados. "
                       "Solo vemos vecinos muy cercanos.")
            elif b0 > 1:
                txt = (f"Radio {r}: vemos {b0} grupos separados. "
                       "Aumente el radio para ver cómo se conectan.")
            elif b1 == 1:
                txt = (f"Radio {r}: ¡<b>Círculo detectado!</b> "
                       "Una agrupación conexa con un ciclo persistente.")
            else:
                txt = (f"Radio {r}: la región está completamente rellena. "
                       "No quedan huecos ni ciclos visibles.")
            self.label_guide.setText(txt)

    # ------------------------------------------------------------------
    # Demo / evolution playback
    # ------------------------------------------------------------------
    def _toggle_demo(self):
        if self._engine is None:
            QMessageBox.information(self, "Demo", "Seleccione un dataset primero.")
            return
        if self._demo_timer.isActive():
            self._stop_demo()
            return

        name = self.combo_dataset.currentText()
        if name == "random_cloud":
            self._demo_values = [round(x * 0.01, 2) for x in range(5, 101, 4)]
        elif name == "two_circles":
            self._demo_values = [round(x * 0.01, 2) for x in range(5, 121, 5)]
        else:
            self._demo_values = [0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.50, 0.60, 0.80]
        self._demo_idx = 0
        self.btn_play.setText("Pausar evolución")
        self.btn_stop.setEnabled(True)
        self._demo_timer.start()
        self._demo_step()

    def _demo_step(self):
        if self._demo_idx >= len(self._demo_values):
            self._stop_demo()
            return
        val = self._demo_values[self._demo_idx]
        self.spin_radius.blockSignals(True)
        self.spin_radius.setValue(val)
        self.spin_radius.blockSignals(False)
        self.slider_radius.blockSignals(True)
        self.slider_radius.setValue(int(round(val * 100)))
        self.slider_radius.blockSignals(False)
        self._run_analysis()
        self._demo_idx += 1

    def _stop_demo(self):
        self._demo_timer.stop()
        self.btn_play.setText("Reproducir evolución")
        self.btn_stop.setEnabled(False)

    def closeEvent(self, event):
        self._stop_demo()
        event.accept()
