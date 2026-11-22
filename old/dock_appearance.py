"""
Appearance dock — color scheme, line width, background, display options.
"""

from PySide6.QtWidgets import (
    QDockWidget, QWidget, QVBoxLayout, QFormLayout, QGroupBox,
    QComboBox, QDoubleSpinBox, QCheckBox, QPushButton, QColorDialog,
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor

from color_utils import COLOR_SCHEMES


class AppearanceDock(QDockWidget):
    appearance_changed = Signal()

    def __init__(self, parent=None):
        super().__init__("Appearance", parent)
        self.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setSpacing(8)

        grp = QGroupBox("Colors & Lines")
        fl = QFormLayout(grp)

        self.color_combo = QComboBox()
        self.color_combo.addItems(COLOR_SCHEMES)
        fl.addRow("Scheme:", self.color_combo)

        self.width_spin = QDoubleSpinBox()
        self.width_spin.setRange(0.3, 10.0)
        self.width_spin.setValue(1.5)
        self.width_spin.setSingleStep(0.5)
        fl.addRow("Width:", self.width_spin)

        self.variable_width_cb = QCheckBox("Variable Width")
        fl.addRow(self.variable_width_cb)

        self.depth_alpha_cb = QCheckBox("Depth Transparency")
        fl.addRow(self.depth_alpha_cb)

        self._bg_color = QColor(18, 18, 28)
        self.bg_btn = QPushButton("  ")
        self.bg_btn.setFixedSize(60, 26)
        self.bg_btn.setStyleSheet(
            f"background-color: {self._bg_color.name()}; border: 1px solid #555"
        )
        self.bg_btn.clicked.connect(self._pick_bg_color)
        fl.addRow("Background:", self.bg_btn)

        self.show_axes_cb = QCheckBox("Show Axes / Grid")
        self.show_axes_cb.setChecked(True)
        fl.addRow(self.show_axes_cb)

        self.auto_rotate_cb = QCheckBox("Auto-Rotate (3D)")
        fl.addRow(self.auto_rotate_cb)

        layout.addWidget(grp)
        layout.addStretch()
        self.setWidget(container)

        # Connect signals
        for w in [
            self.color_combo, self.width_spin, self.variable_width_cb,
            self.depth_alpha_cb, self.show_axes_cb, self.auto_rotate_cb,
        ]:
            if isinstance(w, QComboBox):
                w.currentTextChanged.connect(self.appearance_changed)
            elif isinstance(w, QCheckBox):
                w.stateChanged.connect(self.appearance_changed)
            else:
                w.valueChanged.connect(self.appearance_changed)

    def _pick_bg_color(self):
        c = QColorDialog.getColor(self._bg_color, self, "Background Color")
        if c.isValid():
            self._bg_color = c
            self.bg_btn.setStyleSheet(
                f"background-color: {c.name()}; border: 1px solid #555"
            )
            self.appearance_changed.emit()

    def get_bg_color(self):
        return self._bg_color