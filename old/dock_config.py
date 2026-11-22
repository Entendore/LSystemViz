"""
Configuration dock — presets, axiom, rules, angle, iterations, etc.
"""

from PySide6.QtWidgets import (
    QDockWidget, QWidget, QVBoxLayout, QFormLayout, QGroupBox,
    QLabel, QLineEdit, QTextEdit, QSpinBox, QDoubleSpinBox,
    QComboBox, QCheckBox, QPushButton, QScrollArea,
)
from PySide6.QtCore import Qt, Signal

from lsystem_engine import LSystem


class ConfigDock(QDockWidget):
    generate_requested = Signal()

    def __init__(self, parent=None):
        super().__init__("L-System Configuration", parent)
        self.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setSpacing(8)

        # Presets
        grp = QGroupBox("Presets")
        gl = QVBoxLayout(grp)
        self.preset_combo = QComboBox()
        names = ["(Custom)"] + list(LSystem.PRESETS.keys())
        self.preset_combo.addItems(names)
        self.preset_combo.currentTextChanged.connect(self._on_preset)
        gl.addWidget(self.preset_combo)
        layout.addWidget(grp)

        # Parameters
        grp = QGroupBox("Parameters")
        fl = QFormLayout(grp)
        self.axiom_edit = QLineEdit("F")
        fl.addRow("Axiom:", self.axiom_edit)

        self.rules_edit = QTextEdit("F = F+F-F-F+F")
        self.rules_edit.setMaximumHeight(100)
        self.rules_edit.setPlaceholderText(
            "F = F+F-F-F+F\n\nStochastic:\nF = F+F (0.6)\nF = F-F (0.4)"
        )
        fl.addRow("Rules:", self.rules_edit)

        self.angle_spin = QDoubleSpinBox()
        self.angle_spin.setRange(0.1, 360.0)
        self.angle_spin.setValue(90.0)
        self.angle_spin.setSingleStep(1.0)
        fl.addRow("Angle:", self.angle_spin)

        self.iter_spin = QSpinBox()
        self.iter_spin.setRange(0, 15)
        self.iter_spin.setValue(4)
        fl.addRow("Iterations:", self.iter_spin)

        self.step_spin = QDoubleSpinBox()
        self.step_spin.setRange(0.1, 100.0)
        self.step_spin.setValue(1.0)
        self.step_spin.setSingleStep(0.5)
        fl.addRow("Step:", self.step_spin)

        self.stochastic_cb = QCheckBox("Stochastic Rules")
        fl.addRow(self.stochastic_cb)
        layout.addWidget(grp)

        # Generate button
        self.gen_btn = QPushButton("⚡ Generate L-System")
        self.gen_btn.setStyleSheet(
            "QPushButton{background:#2a7a3a;color:white;font-weight:bold;"
            "padding:10px;border-radius:4px}"
            "QPushButton:hover{background:#35914a}"
        )
        self.gen_btn.clicked.connect(self.generate_requested)
        layout.addWidget(self.gen_btn)

        layout.addStretch()
        scroll.setWidget(container)
        self.setWidget(scroll)

    def _on_preset(self, name):
        if name == "(Custom)" or name not in LSystem.PRESETS:
            return
        p = LSystem.PRESETS[name]
        self.axiom_edit.setText(p["axiom"])
        self.rules_edit.setText(p["rules"])
        self.angle_spin.setValue(p["angle"])
        self.iter_spin.setValue(p["iterations"])
        self.step_spin.setValue(1.0)
        self.stochastic_cb.setChecked("Stochastic" in name)

    def get_params(self):
        return {
            "axiom": self.axiom_edit.text().strip(),
            "rules": LSystem.parse_rules(self.rules_edit.toPlainText()),
            "angle": self.angle_spin.value(),
            "iterations": self.iter_spin.value(),
            "step_length": self.step_spin.value(),
            "stochastic": self.stochastic_cb.isChecked(),
        }