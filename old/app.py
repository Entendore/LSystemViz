#!/usr/bin/env python3
"""
L-System Studio — 2D & 3D Visualization and Animation Tool

Run:  python main.py

Dependencies:
    pip install PySide6 numpy PyOpenGL imageio imageio-ffmpeg
"""

import sys
import time
import numpy as np

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QTabWidget, QFileDialog, QMessageBox,
)
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QImage, QPainter, QPen

try:
    from PySide6.QtSvg import QSvgGenerator
    HAS_SVG = True
except ImportError:
    HAS_SVG = False

try:
    import imageio
    HAS_IMAGEIO = True
except ImportError:
    HAS_IMAGEIO = False

from lsystem_engine import LSystem
from view_2d import LSystem2DWidget
from view_3d import LSystem3DWidget, HAS_OPENGL
from dock_config import ConfigDock
from dock_appearance import AppearanceDock
from dock_timeline import TimelineDock
from export_dialog import ExportDialog
from video_recorder import VideoRecorder, qimage_to_numpy, HAS_IMAGEIO as VR_HAS_IMAGEIO
from color_utils import get_segment_color, get_depth_width_factor, get_depth_alpha


# ═══════════════════════════ Main Window ═══════════════════════════════════ #

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("L-System Studio — 2D & 3D")
        self.resize(1440, 900)

        # State
        self.lstring = ""
        self.current_max_iter = 0
        self.segments_2d, self.depths_2d, self.max_depth_2d = [], [], 0
        self.segments_3d, self.depths_3d, self.max_depth_3d = [], [], 0
        self.current_params = {}
        self._growth_cache = {}

        # Animation
        self.anim_timer = QTimer()
        self.anim_timer.timeout.connect(self._anim_tick)
        self.anim_visible = 0
        self.anim_growth_iter = 0

        # Live recording (short clips synced to playback)
        self.video_writer = None
        self.video_path = ""
        self.gif_writer = None
        self.gif_path = ""

        # Offline recorder (multi-minute videos)
        self._recorder = VideoRecorder(self)

        # Views
        self.view_2d = LSystem2DWidget()
        self.view_3d = LSystem3DWidget()
        self.tabs = QTabWidget()
        self.tabs.addTab(self.view_2d, "2D Canvas")
        self.tabs.addTab(self.view_3d, "3D Viewport")
        self.setCentralWidget(self.tabs)

        # Docks
        self.config_dock = ConfigDock()
        self.appearance_dock = AppearanceDock()
        self.timeline_dock = TimelineDock()
        self.addDockWidget(Qt.LeftDockWidgetArea, self.config_dock)
        self.addDockWidget(Qt.RightDockWidgetArea, self.appearance_dock)
        self.addDockWidget(Qt.BottomDockWidgetArea, self.timeline_dock)

        # Signals
        self.config_dock.generate_requested.connect(self._generate)
        self.appearance_dock.appearance_changed.connect(self._update_appearance)
        self.timeline_dock.animation_toggled.connect(self._toggle_animation)
        self.timeline_dock.animation_reset.connect(self._reset_animation)
        self.timeline_dock.animation_speed_changed.connect(self._update_anim_speed)
        self.timeline_dock.animation_type_changed.connect(lambda: self._reset_animation())
        self.timeline_dock.step_forward.connect(self._anim_tick)
        self.timeline_dock.export_requested.connect(self._open_export_dialog)

        self._build_menu()
        self._apply_style()
        self.statusBar().showMessage("Ready — Select a preset and Generate")

    # ── Menu ── #

    def _build_menu(self):
        mb = self.menuBar()
        file_menu = mb.addMenu("&File")
        file_menu.addAction("Export…", self._open_export_dialog, "Ctrl+E")
        file_menu.addSeparator()
        file_menu.addAction("Exit", self.close, "Ctrl+Q")

        view_menu = mb.addMenu("&View")
        view_menu.addAction(
            "Reset 2D View",
            lambda: (
                setattr(self.view_2d, "auto_fit", True),
                setattr(self.view_2d, "_cache_dirty", True),
                self.view_2d.update(),
            ),
        )
        view_menu.addAction(
            "Reset 3D View",
            lambda: (
                setattr(self.view_3d, "rot_x", 25.0),
                setattr(self.view_3d, "rot_y", -45.0),
                self.view_3d.update(),
            ),
        )
        view_menu.addSeparator()
        view_menu.addAction(
            "Toggle Fullscreen",
            self.showNormal if self.isFullScreen() else self.showFullScreen,
            "F11",
        )

        help_menu = mb.addMenu("&Help")
        help_menu.addAction("L-System Symbols", self._show_help)

    # ── Style ── #

    def _apply_style(self):
        self.setStyleSheet(
            """
            QMainWindow { background: #1e1e2e; }
            QDockWidget { color: #cdd6f4; font-weight: bold; }
            QDockWidget::title { background: #181825; padding: 6px; border: 1px solid #313244; }
            QGroupBox { font-weight: bold; color: #cdd6f4; border: 1px solid #45475a;
                        border-radius: 6px; margin-top: 10px; padding-top: 14px; }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
            QLabel { color: #bac2de; }
            QLineEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox
                { background: #313244; color: #cdd6f4; border: 1px solid #45475a;
                  border-radius: 4px; padding: 4px; }
            QPushButton { background: #45475a; color: #cdd6f4; border: none;
                          border-radius: 4px; padding: 6px 12px; }
            QPushButton:hover { background: #585b70; }
            QProgressBar { border: 1px solid #45475a; border-radius: 4px;
                           text-align: center; color: #cdd6f4; background: #313244; }
            QProgressBar::chunk { background: #89b4fa; }
            QTabWidget::pane { border: 1px solid #45475a; }
            QTabBar::tab { background: #313244; color: #bac2de; padding: 8px 20px;
                           border-top-left-radius: 4px; border-top-right-radius: 4px; }
            QTabBar::tab:selected { background: #45475a; color: #cdd6f4; }
            QStatusBar { color: #a6adc8; background: #181825; }
            QMenuBar { background: #181825; color: #cdd6f4; }
            QMenuBar::item:selected { background: #45475a; }
            QMenu { background: #313244; color: #cdd6f4; border: 1px solid #45475a; }
            QMenu::item:selected { background: #45475a; }
            """
        )

    # ── Generate ── #

    def _generate(self):
        params = self.config_dock.get_params()
        if not params["axiom"] or not params["rules"]:
            QMessageBox.warning(self, "Error", "Axiom and Rules cannot be empty.")
            return
        self.statusBar().showMessage("Generating…")
        QApplication.processEvents()

        try:
            t0 = time.perf_counter()
            self.lstring = LSystem.generate(
                params["axiom"], params["rules"],
                params["iterations"], params["stochastic"],
            )
            gen_time = time.perf_counter() - t0
        except ValueError as e:
            QMessageBox.warning(self, "Error", str(e))
            self.statusBar().showMessage("Failed")
            return

        self.current_max_iter = params["iterations"]
        self.current_params = params

        self.segments_2d, self.depths_2d = LSystem.interpret_2d(
            self.lstring, params["angle"], params["step_length"]
        )
        self.max_depth_2d = max(self.depths_2d) if self.depths_2d else 0

        self.segments_3d, self.depths_3d = LSystem.interpret_3d(
            self.lstring, params["angle"], params["step_length"]
        )
        self.max_depth_3d = max(self.depths_3d) if self.depths_3d else 0

        self._pregenerate_growth_data(params)
        self._update_appearance()
        self._reset_animation()

        preset = self.config_dock.preset_combo.currentText()
        if preset in LSystem.PRESETS and LSystem.PRESETS[preset].get("dim") == 3:
            self.tabs.setCurrentIndex(1)

        self.statusBar().showMessage(
            f"Generated {len(self.lstring):,} chars → "
            f"2D: {len(self.segments_2d):,}, 3D: {len(self.segments_3d):,} segs "
            f"in {gen_time:.3f}s"
        )

    def _pregenerate_growth_data(self, params):
        self._growth_cache = {}
        current = params["axiom"]
        det_rules = {k: v[0][0] for k, v in params["rules"].items()}
        try:
            for i in range(params["iterations"] + 1):
                seg2d, dep2d = LSystem.interpret_2d(current, params["angle"], params["step_length"])
                seg3d, dep3d = LSystem.interpret_3d(current, params["angle"], params["step_length"])
                md2 = max(dep2d) if dep2d else 0
                md3 = max(dep3d) if dep3d else 0
                self._growth_cache[i] = (seg2d, dep2d, md2, seg3d, dep3d, md3)
                if i < params["iterations"]:
                    current = "".join(det_rules.get(c, c) for c in current)
                    if len(current) > 5_000_000:
                        break
        except Exception:
            pass

    # ── Appearance ── #

    def _update_appearance(self):
        ad = self.appearance_dock
        scheme = ad.color_combo.currentText()
        lw = ad.width_spin.value()
        bg = ad.get_bg_color()
        var_w = ad.variable_width_cb.isChecked()
        d_alpha = ad.depth_alpha_cb.isChecked()

        self.view_2d.color_scheme = scheme
        self.view_2d.line_width = lw
        self.view_2d.bg_color = bg
        self.view_2d.variable_width = var_w
        self.view_2d.depth_alpha = d_alpha
        self.view_2d._cache_dirty = True
        self.view_2d.set_data(self.segments_2d, self.depths_2d, self.max_depth_2d)

        self.view_3d.color_scheme = scheme
        self.view_3d.line_width = lw
        self.view_3d.variable_width = var_w
        self.view_3d.depth_alpha = d_alpha
        self.view_3d.show_axes = ad.show_axes_cb.isChecked()
        self.view_3d.show_grid = ad.show_axes_cb.isChecked()
        self.view_3d.auto_rotate = ad.auto_rotate_cb.isChecked()
        self.view_3d.bg_color = (bg.redF(), bg.greenF(), bg.blueF(), 1.0)
        self.view_3d._display_list_dirty = True
        if HAS_OPENGL:
            self.view_3d.makeCurrent()
            from OpenGL.GL import glClearColor
            glClearColor(*self.view_3d.bg_color)
        self.view_3d.set_data(self.segments_3d, self.depths_3d, self.max_depth_3d)

    # ── Animation ── #

    def _toggle_animation(self, playing):
        if playing:
            self.timeline_dock.play_btn.setText("⏸ Pause")
            if self.video_writer or self.gif_writer:
                self.timeline_dock.recording_label.setText("⏺ REC")
            self.anim_timer.start(max(5, 200 - self.timeline_dock.speed_slider.value() * 2))
        else:
            self.timeline_dock.play_btn.setText("▶ Play")
            self.anim_timer.stop()
            if self.video_writer or self.gif_writer:
                self._stop_live_recording()

    def _reset_animation(self):
        self.anim_visible = 0
        self.anim_growth_iter = 0
        self.view_2d.visible_count = -1
        self.view_3d.visible_count = -1
        self.view_2d._cache_dirty = True
        self.view_3d._display_list_dirty = True
        self.view_2d.auto_fit = True
        self._update_appearance()
        self.timeline_dock.progress_bar.setValue(0)
        self.timeline_dock.play_btn.setChecked(False)

    def _update_anim_speed(self, val):
        if self.anim_timer.isActive():
            self.anim_timer.setInterval(max(5, 200 - val * 2))

    def _anim_tick(self):
        anim_type = self.timeline_dock.anim_type_combo.currentText()

        if "Progressive" in anim_type:
            total_2d = len(self.segments_2d)
            step = max(1, total_2d // 300)
            self.anim_visible = min(self.anim_visible + step, total_2d)

            self.view_2d.visible_count = self.anim_visible
            self.view_2d._cache_dirty = True
            self.view_2d.update()

            total_3d = len(self.segments_3d)
            ratio = self.anim_visible / max(total_2d, 1)
            vis_3d = min(int(ratio * total_3d), total_3d)
            self.view_3d.visible_count = vis_3d
            self.view_3d._display_list_dirty = True
            self.view_3d.update()

            progress = int(self.anim_visible / max(total_2d, 1) * 100)
            self.timeline_dock.progress_bar.setValue(progress)

            if self.anim_visible >= total_2d:
                if not (self.video_writer or self.gif_writer):
                    self.timeline_dock.play_btn.setChecked(False)

        else:  # Growth
            if self.anim_growth_iter in self._growth_cache:
                seg2d, dep2d, md2, seg3d, dep3d, md3 = self._growth_cache[self.anim_growth_iter]
                self.view_2d.set_data(seg2d, dep2d, md2)
                self.view_3d.set_data(seg3d, dep3d, md3)
                if self.timeline_dock.autofit_cb.isChecked():
                    self.view_2d.auto_fit = True
                    self.view_2d._cache_dirty = True

            progress = int(self.anim_growth_iter / max(self.current_max_iter, 1) * 100)
            self.timeline_dock.progress_bar.setValue(progress)

            self.anim_growth_iter += 1
            if self.anim_growth_iter > self.current_max_iter:
                if not (self.video_writer or self.gif_writer):
                    self.timeline_dock.play_btn.setChecked(False)

        self._capture_live_frame()

    # ── Live recording (synced to playback timer) ── #

    def _capture_live_frame(self):
        if self.video_writer is None and self.gif_writer is None:
            return
        try:
            if self.tabs.currentIndex() == 0:
                qimg = self.view_2d.grab().toImage()
            else:
                if HAS_OPENGL:
                    qimg = self.view_3d.grabFramebuffer()
                else:
                    qimg = self.view_3d.grab().toImage()
            frame = qimage_to_numpy(qimg)
            if frame is not None:
                if self.video_writer:
                    self.video_writer.append_data(frame)
                if self.gif_writer:
                    self.gif_writer.append_data(frame)
        except Exception as e:
            print(f"Frame capture error: {e}")

    def _stop_live_recording(self):
        if self.video_writer:
            try:
                self.video_writer.close()
                self.statusBar().showMessage(f"Saved MP4: {self.video_path}")
            except Exception:
                pass
            self.video_writer = None
        if self.gif_writer:
            try:
                self.gif_writer.close()
                self.statusBar().showMessage(f"Saved GIF: {self.gif_path}")
            except Exception:
                pass
            self.gif_writer = None
        self.timeline_dock.recording_label.setText("")
        self.timeline_dock.record_mp4_cb.setChecked(False)
        self.timeline_dock.record_gif_cb.setChecked(False)

    # ── Export dialog ── #

    def _open_export_dialog(self):
        dlg = ExportDialog(self)
        if dlg.exec() != dlg.Accepted:
            return

        fmt = dlg.type_combo.currentText()

        if "SVG" in fmt:
            self._export_svg()
        elif "MP4" in fmt or "GIF" in fmt:
            self._export_offline_video(dlg)
        else:
            self._export_image(fmt, dlg.width_spin.value(), dlg.height_spin.value())

    # ── Image export ── #

    def _export_image(self, fmt, w, h):
        ext = ".png" if "PNG" in fmt else ".jpg" if "JPEG" in fmt else ".bmp"
        path, _ = QFileDialog.getSaveFileName(self, "Export Image", f"lsystem{ext}", f"{fmt} (*{ext})")
        if not path:
            return
        if self.tabs.currentIndex() == 0:
            self.view_2d.render_to_image(w, h).save(path)
        else:
            if HAS_OPENGL:
                self.view_3d.grabFramebuffer().save(path)
            else:
                self.view_3d.grab().save(path)
        self.statusBar().showMessage(f"Exported to {path}")

    # ── SVG export ── #

    def _export_svg(self):
        if not HAS_SVG:
            QMessageBox.warning(self, "Error", "SVG export requires PySide6 QtSvg.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export SVG", "lsystem.svg", "SVG (*.svg)")
        if not path or not self.segments_2d:
            return

        xs = [s[0][0] for s in self.segments_2d] + [s[1][0] for s in self.segments_2d]
        ys = [s[0][1] for s in self.segments_2d] + [s[1][1] for s in self.segments_2d]
        min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
        w, h = (max_x - min_x or 1.0) + 40, (max_y - min_y or 1.0) + 40

        gen = QSvgGenerator()
        gen.setFileName(path)
        gen.setSize(int(w), int(h))
        gen.setViewBox(f"-20 -20 {w:.0f} {h:.0f}")

        p = QPainter(gen)
        try:
            p.setRenderHint(QPainter.Antialiasing)
            p.fillRect(int(-20), int(-20), int(w), int(h), self.appearance_dock.get_bg_color())

            ad = self.appearance_dock
            total = max(len(self.segments_2d), 1)
            for i, ((x1, y1), (x2, y2)) in enumerate(self.segments_2d):
                d = self.depths_2d[i]
                c = get_segment_color(i, total, d, self.max_depth_2d, ad.color_combo.currentText())
                c.setAlpha(get_depth_alpha(d, self.max_depth_2d, ad.depth_alpha_cb.isChecked()))
                lw = get_depth_width_factor(
                    d, self.max_depth_2d, ad.width_spin.value(), ad.variable_width_cb.isChecked()
                )
                # FIX: Pass Qt.RoundCap positionally
                p.setPen(QPen(c, lw, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(
                    int(x1 - min_x + 20), int(max_y - y1 + 20),
                    int(x2 - min_x + 20), int(max_y - y2 + 20),
                )
        finally:
            p.end()
            
        self.statusBar().showMessage(f"SVG exported to {path}")

    # ── Offline video export (multi-minute MP4 / GIF) ── #

    def _export_offline_video(self, dlg):
        if not VR_HAS_IMAGEIO:
            QMessageBox.warning(self, "Error", "Video export requires imageio.\npip install imageio imageio-ffmpeg")
            return

        fmt = dlg.type_combo.currentText()
        is_mp4 = "MP4" in fmt
        ext = ".mp4" if is_mp4 else ".gif"
        default_name = f"lsystem_animation{ext}"
        filter_str = "MP4 (*.mp4)" if is_mp4 else "GIF (*.gif)"
        path, _ = QFileDialog.getSaveFileName(self, "Save Video", default_name, filter_str)
        if not path:
            return

        if not self.segments_2d and not self.segments_3d:
            QMessageBox.warning(self, "Error", "Generate an L-System first.")
            return

        fps = dlg.fps_spin.value()
        duration = dlg.get_duration_seconds()
        if duration <= 0:
            QMessageBox.warning(self, "Error", "Duration must be > 0.")
            return

        is_3d = self.tabs.currentIndex() == 1
        anim_type = dlg.anim_type_combo.currentText()

        if is_3d or "3D" in anim_type:
            self.tabs.setCurrentIndex(1)
            is_3d = True

        ad = self.appearance_dock
        bg = ad.get_bg_color()

        params = {
            "path": path,
            "format": "mp4" if is_mp4 else "gif",
            "fps": fps,
            "duration_seconds": duration,
            "width": dlg.width_spin.value(),
            "height": dlg.height_spin.value(),
            "animation_type": anim_type,
            "easing": dlg.easing_combo.currentText(),
            "hold_start_seconds": dlg.hold_start_spin.value(),
            "hold_end_seconds": dlg.hold_end_spin.value(),
            "fade_in_out": dlg.fade_cb.isChecked(),
            "crf": dlg.quality_spin.value(),
            "segments_2d": self.segments_2d,
            "depths_2d": self.depths_2d,
            "max_depth_2d": self.max_depth_2d,
            "segments_3d": self.segments_3d,
            "depths_3d": self.depths_3d,
            "max_depth_3d": self.max_depth_3d,
            "growth_cache": self._growth_cache,
            "max_iterations": self.current_max_iter,
            "color_scheme": ad.color_combo.currentText(),
            "line_width": ad.width_spin.value(),
            "bg_color_qcolor": bg,
            "variable_width": ad.variable_width_cb.isChecked(),
            "depth_alpha": ad.depth_alpha_cb.isChecked(),
            "is_3d": is_3d,
            "view_3d": self.view_3d if is_3d else None,
        }

        self.statusBar().showMessage(f"Recording video to {path}…")
        success = self._recorder.record(params)

        if success:
            self.statusBar().showMessage(f"Video saved: {path}")
        else:
            self.statusBar().showMessage("Video recording cancelled or failed.")

        self._update_appearance()

    # ── Help ── #

    def _show_help(self):
        help_text = (
            "<h2>L-System Symbols</h2>"
            "<p><b>F, G, L</b> — Move forward and draw a line<br>"
            "<b>f</b> — Move forward without drawing<br>"
            "<b>+</b> — Turn left by angle<br>"
            "<b>-</b> — Turn right by angle<br>"
            "<b>|</b> — Turn 180 degrees<br>"
            "<b>[</b> — Push state onto stack (start branch)<br>"
            "<b>]</b> — Pop state from stack (end branch)</p>"
            "<h3>3D-Only Symbols</h3>"
            "<p><b>&amp;</b> — Pitch down<br>"
            "<b>^</b> — Pitch up<br>"
            "<b>\\</b> — Roll left<br>"
            "<b>/</b> — Roll right</p>"
            "<h3>Stochastic Rules</h3>"
            "<p>Assign probabilities in parentheses:<br>"
            "<code>F = F+F (0.5)<br>F = F-F (0.5)</code></p>"
        )
        QMessageBox.information(self, "L-System Symbols", help_text)

    # ── Cleanup ── #

    def closeEvent(self, event):
        self.anim_timer.stop()
        self._stop_live_recording()
        self.view_3d.cleanup()
        event.accept()


# ═══════════════════════════════ Entry Point ═══════════════════════════════ #

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("L-System Studio")

    window = MainWindow()
    window.show()

    sys.exit(app.exec())