"""
Timeline dock — animation playback controls and export button.
"""

from PySide6.QtWidgets import (
    QDockWidget, QWidget, QHBoxLayout, QGroupBox, QLabel,
    QComboBox, QPushButton, QCheckBox, QSlider, QProgressBar,
)
from PySide6.QtCore import Qt, Signal

try:
    import imageio
    HAS_IMAGEIO = True
except ImportError:
    HAS_IMAGEIO = False


class TimelineDock(QDockWidget):
    animation_toggled = Signal(bool)
    animation_reset = Signal()
    animation_speed_changed = Signal(int)
    animation_type_changed = Signal(str)
    step_forward = Signal()
    export_requested = Signal()

    def __init__(self, parent=None):
        super().__init__("Timeline & Export", parent)
        self.setAllowedAreas(Qt.BottomDockWidgetArea | Qt.TopDockWidgetArea)

        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setSpacing(12)

        # ── Animation ── #
        anim_box = QGroupBox("Animation")
        al = QHBoxLayout(anim_box)

        self.anim_type_combo = QComboBox()
        self.anim_type_combo.addItems(["Progressive Draw", "Growth (Iterations)"])
        self.anim_type_combo.currentTextChanged.connect(self.animation_type_changed)
        al.addWidget(self.anim_type_combo)

        self.play_btn = QPushButton("▶ Play")
        self.play_btn.setCheckable(True)
        self.play_btn.setStyleSheet(
            "QPushButton{padding:6px 12px}"
            "QPushButton:checked{background:#7a2a2a;color:white}"
        )
        self.play_btn.toggled.connect(self.animation_toggled)
        al.addWidget(self.play_btn)

        self.reset_btn = QPushButton("⟲")
        self.reset_btn.setMaximumWidth(40)
        self.reset_btn.clicked.connect(self.animation_reset)
        al.addWidget(self.reset_btn)

        self.step_btn = QPushButton("⏭")
        self.step_btn.setMaximumWidth(40)
        self.step_btn.clicked.connect(self.step_forward)
        al.addWidget(self.step_btn)

        al.addWidget(QLabel("Speed:"))
        self.speed_slider = QSlider(Qt.Horizontal)
        self.speed_slider.setRange(1, 100)
        self.speed_slider.setValue(50)
        self.speed_slider.valueChanged.connect(self.animation_speed_changed)
        al.addWidget(self.speed_slider)

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFixedWidth(200)
        al.addWidget(self.progress_bar)

        self.autofit_cb = QCheckBox("Auto-Fit")
        self.autofit_cb.setChecked(True)
        al.addWidget(self.autofit_cb)

        layout.addWidget(anim_box)

        # ── Export ── #
        exp_box = QGroupBox("Recording & Export")
        el = QHBoxLayout(exp_box)

        self.record_mp4_cb = QCheckBox("MP4")
        self.record_mp4_cb.setEnabled(HAS_IMAGEIO)
        el.addWidget(self.record_mp4_cb)

        self.record_gif_cb = QCheckBox("GIF")
        self.record_gif_cb.setEnabled(HAS_IMAGEIO)
        el.addWidget(self.record_gif_cb)

        self.recording_label = QLabel("")
        self.recording_label.setStyleSheet("color: #ff5555; font-weight: bold;")
        el.addWidget(self.recording_label)

        self.export_btn = QPushButton("📷 Export Image / Video")
        self.export_btn.clicked.connect(self.export_requested)
        el.addWidget(self.export_btn)

        layout.addWidget(exp_box)

        self.setWidget(container)