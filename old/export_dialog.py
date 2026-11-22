"""
Export settings dialog for images, SVG, MP4 video, and GIF animation.
Supports multi-minute video configuration.
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QGroupBox, QComboBox,
    QSpinBox, QDoubleSpinBox, QCheckBox, QDialogButtonBox,
)
from PySide6.QtCore import Qt

try:
    import imageio
    HAS_IMAGEIO = True
except ImportError:
    HAS_IMAGEIO = False

from color_utils import EASING_FUNCTIONS


class ExportDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Export Settings")
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)

        # ── Format ── #
        fmt_grp = QGroupBox("Format")
        fl = QFormLayout(fmt_grp)
        self.type_combo = QComboBox()
        self.type_combo.addItems([
            "PNG Image", "JPEG Image", "BMP Image", "SVG Vector",
            "MP4 Video", "GIF Animation",
        ])
        self.type_combo.currentTextChanged.connect(self._toggle_options)
        fl.addRow("Format:", self.type_combo)
        layout.addWidget(fmt_grp)

        # ── Resolution ── #
        res_grp = QGroupBox("Resolution")
        rl = QFormLayout(res_grp)
        self.width_spin = QSpinBox()
        self.width_spin.setRange(100, 7680)
        self.width_spin.setValue(1920)
        self.width_spin.setSuffix(" px")
        self.height_spin = QSpinBox()
        self.height_spin.setRange(100, 4320)
        self.height_spin.setValue(1080)
        self.height_spin.setSuffix(" px")
        rl.addRow("Width:", self.width_spin)
        rl.addRow("Height:", self.height_spin)
        layout.addWidget(res_grp)

        # ── Video Settings ── #
        vid_grp = QGroupBox("Video / Animation")
        vl = QFormLayout(vid_grp)
        self.fps_spin = QSpinBox()
        self.fps_spin.setRange(5, 120)
        self.fps_spin.setValue(30)
        self.fps_spin.setSuffix(" fps")
        vl.addRow("Frame Rate:", self.fps_spin)

        self.duration_min_spin = QSpinBox()
        self.duration_min_spin.setRange(0, 30)
        self.duration_min_spin.setValue(1)
        self.duration_min_spin.setSuffix(" min")
        vl.addRow("Duration:", self.duration_min_spin)

        self.duration_sec_spin = QSpinBox()
        self.duration_sec_spin.setRange(0, 59)
        self.duration_sec_spin.setValue(0)
        self.duration_sec_spin.setSuffix(" sec")
        vl.addRow("", self.duration_sec_spin)

        self.anim_type_combo = QComboBox()
        self.anim_type_combo.addItems([
            "Progressive Draw", "Growth (Iterations)", "Rotate 3D",
            "Growth + Rotate 3D",
        ])
        vl.addRow("Animation:", self.anim_type_combo)

        self.easing_combo = QComboBox()
        self.easing_combo.addItems(list(EASING_FUNCTIONS.keys()))
        vl.addRow("Easing:", self.easing_combo)

        self.quality_spin = QSpinBox()
        self.quality_spin.setRange(1, 51)
        self.quality_spin.setValue(20)
        self.quality_spin.setPrefix("CRF ")
        vl.addRow("MP4 Quality:", self.quality_spin)

        self.hold_start_spin = QDoubleSpinBox()
        self.hold_start_spin.setRange(0, 60)
        self.hold_start_spin.setValue(0.5)
        self.hold_start_spin.setSuffix(" s")
        vl.addRow("Hold Start:", self.hold_start_spin)

        self.hold_end_spin = QDoubleSpinBox()
        self.hold_end_spin.setRange(0, 60)
        self.hold_end_spin.setValue(1.0)
        self.hold_end_spin.setSuffix(" s")
        vl.addRow("Hold End:", self.hold_end_spin)

        self.fade_cb = QCheckBox("Fade In / Out")
        vl.addRow(self.fade_cb)
        layout.addWidget(vid_grp)

        # ── Buttons ── #
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

        self._toggle_options(self.type_combo.currentText())

    def _toggle_options(self, text):
        is_video = "MP4" in text or "GIF" in text
        is_img = not is_video
        self.width_spin.setEnabled(is_img or is_video)
        self.height_spin.setEnabled(is_img or is_video)
        self.fps_spin.setEnabled(is_video)
        self.duration_min_spin.setEnabled(is_video)
        self.duration_sec_spin.setEnabled(is_video)
        self.anim_type_combo.setEnabled(is_video)
        self.easing_combo.setEnabled(is_video)
        self.quality_spin.setEnabled("MP4" in text)
        self.hold_start_spin.setEnabled(is_video)
        self.hold_end_spin.setEnabled(is_video)
        self.fade_cb.setEnabled(is_video)

    def get_duration_seconds(self):
        return self.duration_min_spin.value() * 60 + self.duration_sec_spin.value()