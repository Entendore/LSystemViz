#!/usr/bin/env python3
"""
L-System Studio — 3D Visualization and Animation Tool

Run:  python lsystem_3d.py

Dependencies:
    pip install PySide6 numpy PyOpenGL imageio imageio-ffmpeg
"""

import sys
import time
import math
import random
import numpy as np

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QFileDialog, QMessageBox,
    QDockWidget, QWidget, QVBoxLayout, QFormLayout, QGroupBox,
    QLabel, QLineEdit, QTextEdit, QSpinBox, QDoubleSpinBox,
    QComboBox, QCheckBox, QPushButton, QScrollArea,
    QHBoxLayout, QProgressDialog, QDialog, QDialogButtonBox,
)
from PySide6.QtCore import Qt, QTimer, Signal, QElapsedTimer
from PySide6.QtGui import (
    QImage, QPainter, QPen, QColor, QFont,
)

try:
    import imageio
    HAS_IMAGEIO = True
except ImportError:
    HAS_IMAGEIO = False

try:
    from PySide6.QtOpenGLWidgets import QOpenGLWidget
    from OpenGL.GL import *
    from OpenGL.GLU import *
    HAS_OPENGL = True
except ImportError:
    HAS_OPENGL = False


# ═══════════════════════════ Color Utilities ═══════════════════════════════ #

COLOR_SCHEMES = [
    "Depth Gradient", "Rainbow", "Forest", "Ocean", "Fire", "Ice",
    "Monochrome", "Sunset", "Neon", "Pastel", "Thermal", "Aurora",
    "Synthwave", "Candy", "Earth Tones", "Cyberpunk",
]


def get_segment_color(index, total, depth, max_depth, scheme):
    """Return a QColor for a given segment based on its position and depth."""
    t = index / max(total - 1, 1)
    d = depth / max(max_depth, 1) if max_depth > 0 else 0

    if scheme == "Rainbow":
        return QColor.fromHsv(int(t * 359) % 360, 220, 240)
    elif scheme == "Depth Gradient":
        r = int(90 + 140 * (1 - d))
        g = int(60 + 195 * d)
        b = int(30 + 80 * d)
        return QColor(min(r, 255), min(g, 255), min(b, 255))
    elif scheme == "Forest":
        return QColor(int(20 + 80 * d), int(100 + 155 * (1 - d)), int(20 + 60 * d))
    elif scheme == "Ocean":
        return QColor(int(10 + 60 * t), int(60 + 140 * t), int(140 + 115 * t))
    elif scheme == "Fire":
        if t < 0.33:
            return QColor(180 + int(75 * t * 3), int(60 * t * 3), 0)
        elif t < 0.66:
            u = (t - 0.33) * 3
            return QColor(255, 60 + int(160 * u), 0)
        else:
            u = (t - 0.66) * 3
            return QColor(255, 220 + int(35 * u), int(80 * u))
    elif scheme == "Ice":
        return QColor(int(140 + 115 * t), int(180 + 75 * (1 - d)), 255)
    elif scheme == "Monochrome":
        v = int(140 + 115 * t)
        return QColor(v, v, v)
    elif scheme == "Sunset":
        r = int(200 + 55 * t)
        g = int(80 + 100 * (1 - d))
        b = int(50 + 120 * d)
        return QColor(min(r, 255), min(g, 255), min(b, 255))
    elif scheme == "Neon":
        hue = (int(t * 300) + 180) % 360
        return QColor.fromHsv(hue, 255, 255)
    elif scheme == "Pastel":
        hue = int(t * 359) % 360
        return QColor.fromHsv(hue, 120, 240)
    elif scheme == "Thermal":
        if t < 0.33:
            return QColor(int(255 * t * 3), 0, 0)
        elif t < 0.66:
            u = (t - 0.33) * 3
            return QColor(255, int(255 * u), 0)
        else:
            u = (t - 0.66) * 3
            return QColor(255, 255, int(255 * u))
    elif scheme == "Aurora":
        hue = int(120 + 100 * t + 40 * math.sin(t * 10)) % 360
        return QColor.fromHsv(hue, 200, 220)
    elif scheme == "Synthwave":
        return QColor.fromHsv(int(280 + 60 * t) % 360, 220, 240)
    elif scheme == "Candy":
        return QColor.fromHsv(int(330 + 60 * t) % 360, 180, 240)
    elif scheme == "Earth Tones":
        r = int(139 + 50 * t)
        g = int(90 + 60 * (1 - d))
        b = int(43 + 30 * d)
        return QColor(min(r, 255), min(g, 255), min(b, 255))
    elif scheme == "Cyberpunk":
        if t < 0.5:
            u = t * 2
            return QColor(int(255 * u), 0, int(255 * (1 - u)))
        else:
            u = (t - 0.5) * 2
            return QColor(0, int(255 * u), int(255 * u))
    return QColor(100, 220, 120)


def get_depth_width_factor(depth, max_depth, base_width, variable_width):
    """Compute line width based on depth."""
    if not variable_width or max_depth <= 0:
        return base_width
    depth_ratio = 1.0 - depth / max_depth
    return base_width * (0.2 + 0.8 * depth_ratio)


def get_depth_alpha(depth, max_depth, depth_alpha_enabled):
    """Compute alpha based on depth."""
    if not depth_alpha_enabled or max_depth <= 0:
        return 255
    depth_ratio = depth / max_depth
    return int(60 + 195 * (1.0 - depth_ratio))


# ── Easing functions ── #

def ease_linear(t):
    return t


def ease_in_quad(t):
    return t * t


def ease_out_quad(t):
    return 1 - (1 - t) * (1 - t)


def ease_in_out_cubic(t):
    if t < 0.5:
        return 4 * t * t * t
    else:
        return 1 - (-2 * t + 2) ** 3 / 2


def ease_in_out_quad(t):
    if t < 0.5:
        return 2 * t * t
    else:
        return 1 - (-2 * t + 2) ** 2 / 2


EASING_FUNCTIONS = {
    "Linear": ease_linear,
    "Ease In": ease_in_quad,
    "Ease Out": ease_out_quad,
    "Ease In/Out": ease_in_out_cubic,
    "Smooth": ease_in_out_quad,
}


# ═══════════════════════════ L-System Engine (3D) ═════════════════════════ #

class LSystem:
    PRESETS = {
        "3D Tree": {"axiom": "FA", "rules": "A = [&FL!A]/////[&FL!A]///////[&FL!A]", "angle": 22.5, "iterations": 4},
        "3D Fractal Tree": {"axiom": "A", "rules": "A = F[+A][-A][/A][\\\\A]\nF = FF", "angle": 25.7, "iterations": 5},
        "3D Bush": {"axiom": "F", "rules": "F = FF+[+F-F-F]-[-F+F+F]//[+F-F-F]//-[-F+F+F]", "angle": 22.5, "iterations": 3},
        "3D Seaweed": {"axiom": "FA", "rules": "A = [&FA]/////[&FA]///////[&FA]", "angle": 26.0, "iterations": 5},
        "3D Hilbert": {"axiom": "A", "rules": "A = B-F+CFC+F-D&F^D-F+&&CFC+F+B//\nB = A+F+CFB^F^D^^-F-D^|F^B|FC^F^A//\nC = |D^|F^B-F+C^F^A|&&FA^F^C+F+B^F^D//\nD = |CFB-F+B|FA^F^A|&FB-F+B|FC//", "angle": 90.0, "iterations": 2},
        "3D Rose": {"axiom": "F", "rules": "F=F[+&F]F[-&F]/F", "angle": 25.0, "iterations": 5},
    }

    @staticmethod
    def parse_rules(rules_text):
        rules = {}
        for line in rules_text.strip().split("\n"):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            for sep in ["->", "=", ":"]:
                if sep in line:
                    parts = line.split(sep, 1)
                    if len(parts) == 2:
                        key, value = parts[0].strip(), parts[1].strip()
                        if key:
                            prob = 1.0
                            if value.endswith(")"):
                                idx = value.rfind("(")
                                if idx > 0:
                                    try:
                                        prob = float(value[idx + 1:-1].strip())
                                        value = value[:idx].strip()
                                    except ValueError:
                                        pass
                            if key not in rules:
                                rules[key] = []
                            rules[key].append((value, prob))
                    break
        return rules

    @staticmethod
    def generate(axiom, rules, iterations, stochastic=False):
        if not stochastic:
            det_rules = {k: v[0][0] for k, v in rules.items()}
            current = axiom
            for i in range(iterations):
                current = "".join(det_rules.get(c, c) for c in current)
                if len(current) > 5_000_000:
                    raise ValueError(f"String too long at iteration {i + 1} ({len(current):,} chars).")
            return current

        det_map, stoch_map = {}, {}
        for k, options in rules.items():
            if len(options) == 1:
                det_map[k] = options[0][0]
            else:
                successors = [opt[0] for opt in options]
                probs = np.array([opt[1] for opt in options], dtype=np.float64)
                probs /= probs.sum()
                stoch_map[k] = (successors, np.cumsum(probs))

        current = axiom
        _random = random.random
        for i in range(iterations):
            new_parts = []
            for c in current:
                if c in det_map:
                    new_parts.append(det_map[c])
                elif c in stoch_map:
                    s, cum = stoch_map[c]
                    idx = min(np.searchsorted(cum, _random()), len(s) - 1)
                    new_parts.append(s[idx])
                else:
                    new_parts.append(c)
            current = "".join(new_parts)
            if len(current) > 5_000_000:
                raise ValueError(f"String too long at iteration {i + 1} ({len(current):,} chars).")
        return current

    @staticmethod
    def interpret_3d(lstring, angle, step=1.0):
        segments, depths = [], []
        pos = np.array([0.0, 0.0, 0.0])
        H = np.array([0.0, 1.0, 0.0])
        L = np.array([-1.0, 0.0, 0.0])
        U = np.array([0.0, 0.0, 1.0])
        stack, depth = [], 0
        a = math.radians(angle)

        def rot(axis, angle):
            ax = axis / (np.linalg.norm(axis) + 1e-12)
            c, s = math.cos(angle), math.sin(angle)
            t = 1.0 - c
            x, y, z = ax
            return np.array([
                [t * x * x + c, t * x * y - s * z, t * x * z + s * y],
                [t * x * y + s * z, t * y * y + c, t * y * z - s * x],
                [t * x * z - s * y, t * y * z + s * x, t * z * z + c],
            ])

        for ch in lstring:
            if ch in ("F", "G", "L"):
                npos = pos + H * step
                segments.append((pos.copy(), npos.copy()))
                depths.append(depth)
                pos = npos
            elif ch == "f":
                pos = pos + H * step
            elif ch == "+":
                R = rot(U, a); H = R @ H; L = R @ L
            elif ch == "-":
                R = rot(U, -a); H = R @ H; L = R @ L
            elif ch == "&":
                R = rot(L, a); H = R @ H; U = R @ U
            elif ch == "^":
                R = rot(L, -a); H = R @ H; U = R @ U
            elif ch == "\\":
                R = rot(H, a); L = R @ L; U = R @ U
            elif ch == "/":
                R = rot(H, -a); L = R @ L; U = R @ U
            elif ch == "|":
                R = rot(U, math.pi); H = R @ H; L = R @ L
            elif ch == "[":
                stack.append((pos.copy(), H.copy(), L.copy(), U.copy(), depth))
                depth += 1
            elif ch == "]":
                if stack:
                    pos, H, L, U, depth = stack.pop()
        return segments, depths


# ═══════════════════════════ 3D View Widget ════════════════════════════════ #

if HAS_OPENGL:

    class LSystem3DWidget(QOpenGLWidget):
        def __init__(self, parent=None):
            super().__init__(parent)
            self.segments, self.depths, self.max_depth = [], [], 0
            self.color_scheme = "Depth Gradient"
            self.bg_color = (0.06, 0.06, 0.10, 1.0)
            self.line_width = 1.5
            self.variable_width = False
            self.depth_alpha = False
            self.rot_x, self.rot_y, self.camera_dist = 25.0, -45.0, 5.0
            self.center, self.radius = np.zeros(3), 1.0
            self._last_pos = None
            self.visible_count = -1
            self.auto_rotate = False
            self.show_axes = True
            self.show_grid = True
            self._display_list_id = None
            self._display_list_dirty = True
            self._rotate_timer = QTimer(self)
            self._rotate_timer.timeout.connect(
                lambda: (setattr(self, "rot_y", self.rot_y + 0.3), self.update())
            )
            self.setMinimumSize(300, 300)
            self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            self.setFocusPolicy(Qt.StrongFocus)

        def set_data(self, segments, depths, max_depth):
            self.segments, self.depths, self.max_depth = segments, depths, max_depth
            self.visible_count = -1
            self._display_list_dirty = True
            self._compute_bounds()
            self.update()

        def clear(self):
            self.segments, self.depths, self.max_depth = [], [], 0
            self.visible_count = -1
            self._display_list_dirty = True
            self.update()

        def _compute_bounds(self):
            if not self.segments:
                self.center, self.radius = np.zeros(3), 1.0
                return
            pts = np.array([p for seg in self.segments for p in seg])
            self.center = pts.mean(axis=0)
            diffs = pts - self.center
            self.radius = max(np.max(np.linalg.norm(diffs, axis=1)), 1e-6)

        def initializeGL(self):
            glClearColor(*self.bg_color)
            glEnable(GL_LINE_SMOOTH)
            glEnable(GL_BLEND)
            glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
            glEnable(GL_DEPTH_TEST)
            glHint(GL_LINE_SMOOTH_HINT, GL_NICEST)

        def resizeGL(self, w, h):
            glViewport(0, 0, w, h)
            glMatrixMode(GL_PROJECTION)
            glLoadIdentity()
            gluPerspective(45, w / max(h, 1), 0.01, 500.0)
            glMatrixMode(GL_MODELVIEW)

        def paintGL(self):
            glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
            glLoadIdentity()
            glTranslatef(0, 0, -self.camera_dist)
            glRotatef(self.rot_x, 1, 0, 0)
            glRotatef(self.rot_y, 0, 1, 0)
            if self.auto_rotate and not self._rotate_timer.isActive():
                self._rotate_timer.start(16)
            elif not self.auto_rotate and self._rotate_timer.isActive():
                self._rotate_timer.stop()
            s = 2.0 / self.radius if self.radius > 0 else 1.0
            glScalef(s, s, s)
            glTranslatef(-self.center[0], -self.center[1], -self.center[2])
            if self.show_grid:
                self._draw_grid()
            if self.show_axes:
                self._draw_axes()
            if self.segments:
                if self._display_list_dirty or self._display_list_id is None:
                    self._compile_display_list()
                    self._display_list_dirty = False
                glCallList(self._display_list_id)

        def _compile_display_list(self):
            if self._display_list_id is not None:
                glDeleteLists(self._display_list_id, 1)
            self._display_list_id = glGenLists(1)
            glNewList(self._display_list_id, GL_COMPILE)
            n = len(self.segments) if self.visible_count < 0 else min(self.visible_count, len(self.segments))
            total = max(n, 1)
            glLineWidth(self.line_width)
            glBegin(GL_LINES)
            for i in range(n):
                p1, p2 = self.segments[i]
                d = self.depths[i] if i < len(self.depths) else 0
                c = get_segment_color(i, total, d, self.max_depth, self.color_scheme)
                a = get_depth_alpha(d, self.max_depth, self.depth_alpha) / 255.0
                glColor4f(c.redF(), c.greenF(), c.blueF(), a)
                glVertex3f(*p1)
                glVertex3f(*p2)
            glEnd()
            glEndList()

        def _draw_grid(self):
            glLineWidth(0.5)
            glBegin(GL_LINES)
            ext = self.radius * 1.5
            st = ext / 5
            y = self.center[1] - self.radius
            for i in range(11):
                t = -ext + i * st
                glColor4f(0.3, 0.3, 0.35, 0.3)
                glVertex3f(t, y, -ext)
                glVertex3f(t, y, ext)
                glVertex3f(-ext, y, t)
                glVertex3f(ext, y, t)
            glEnd()

        def _draw_axes(self):
            glLineWidth(2.0)
            l = self.radius * 0.4
            o = self.center - np.array([0, self.radius, 0])
            glBegin(GL_LINES)
            glColor3f(0.9, 0.2, 0.2)
            glVertex3f(*o)
            glVertex3f(o[0] + l, o[1], o[2])
            glColor3f(0.2, 0.9, 0.2)
            glVertex3f(*o)
            glVertex3f(o[0], o[1] + l, o[2])
            glColor3f(0.2, 0.2, 0.9)
            glVertex3f(*o)
            glVertex3f(o[0], o[1], o[2] + l)
            glEnd()

        def mousePressEvent(self, event):
            self._last_pos = event.position()
            self.setFocus()

        def mouseMoveEvent(self, event):
            if not self._last_pos:
                return
            pos = event.position()
            dx, dy = pos.x() - self._last_pos.x(), pos.y() - self._last_pos.y()
            if event.buttons() & Qt.LeftButton:
                self.rot_y += dx * 0.5
                self.rot_x = max(-90, min(90, self.rot_x + dy * 0.5))
            elif event.buttons() & Qt.RightButton:
                self.camera_dist = max(1.0, min(50.0, self.camera_dist + dy * 0.03))
            self._last_pos = pos
            self.update()

        def mouseReleaseEvent(self, event):
            self._last_pos = None

        def wheelEvent(self, event):
            d = event.angleDelta().y()
            self.camera_dist = max(1.0, min(50.0, self.camera_dist * (0.92 if d > 0 else 1.08)))
            self.update()

        def keyPressEvent(self, event):
            if event.key() == Qt.Key_R:
                self.rot_x, self.rot_y, self.camera_dist = 25.0, -45.0, 5.0
                self._compute_bounds()
                self.update()
            else:
                super().keyPressEvent(event)

        def cleanup(self):
            self._rotate_timer.stop()
            if self._display_list_id is not None:
                self.makeCurrent()
                glDeleteLists(self._display_list_id, 1)
                self._display_list_id = None

else:

    class LSystem3DWidget(QWidget):
        def __init__(self, parent=None):
            super().__init__(parent)
            self.setMinimumSize(300, 300)
            self.auto_rotate = False
            self.show_axes = True
            self.show_grid = True
            self.rot_x = 25.0
            self.rot_y = -45.0
            self.visible_count = -1
            self._display_list_dirty = True

        def set_data(self, *a):
            pass

        def clear(self):
            self.update()

        def cleanup(self):
            pass

        def paintEvent(self, event):
            p = QPainter(self)
            try:
                p.fillRect(self.rect(), QColor(30, 30, 40))
                p.setPen(QColor(200, 100, 100))
                p.setFont(QFont("Sans", 11))
                p.drawText(
                    self.rect(),
                    Qt.AlignCenter,
                    "3D view requires PyOpenGL\npip install PyOpenGL PyOpenGL_accelerate",
                )
            finally:
                p.end()


# ═══════════════════════════ Docks ═════════════════════════════════════════ #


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
        self.axiom_edit = QLineEdit("FA")
        fl.addRow("Axiom:", self.axiom_edit)

        self.rules_edit = QTextEdit("A = [&FL!A]/////[&FL!A]///////[&FL!A]")
        self.rules_edit.setMaximumHeight(100)
        self.rules_edit.setPlaceholderText(
            "A = [&FL!A]/////[&FL!A]///////[&FL!A]\n\nStochastic:\nF = F+F (0.6)\nF = F-F (0.4)"
        )
        fl.addRow("Rules:", self.rules_edit)

        self.angle_spin = QDoubleSpinBox()
        self.angle_spin.setRange(0.1, 360.0)
        self.angle_spin.setValue(22.5)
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
        self.gen_btn = QPushButton("Generate L-System")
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

        self.auto_rotate_cb = QCheckBox("Auto-Rotate")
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
        from PySide6.QtGui import QColorDialog
        c = QColorDialog.getColor(self._bg_color, self, "Background Color")
        if c.isValid():
            self._bg_color = c
            self.bg_btn.setStyleSheet(
                f"background-color: {c.name()}; border: 1px solid #555"
            )
            self.appearance_changed.emit()

    def get_bg_color(self):
        return self._bg_color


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
        self.anim_type_combo.addItems([
            "Progressive Draw", "Growth (Iterations)",
            "Rotate 3D", "Growth + Rotate 3D",
        ])
        self.anim_type_combo.currentTextChanged.connect(self.animation_type_changed)
        al.addWidget(self.anim_type_combo)

        self.play_btn = QPushButton("Play")
        self.play_btn.setCheckable(True)
        self.play_btn.setStyleSheet(
            "QPushButton{padding:6px 12px}"
            "QPushButton:checked{background:#7a2a2a;color:white}"
        )
        self.play_btn.toggled.connect(self.animation_toggled)
        al.addWidget(self.play_btn)

        self.reset_btn = QPushButton("Reset")
        self.reset_btn.setMaximumWidth(50)
        self.reset_btn.clicked.connect(self.animation_reset)
        al.addWidget(self.reset_btn)

        self.step_btn = QPushButton("Step")
        self.step_btn.setMaximumWidth(50)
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

        self.export_btn = QPushButton("Export Image / Video")
        self.export_btn.clicked.connect(self.export_requested)
        el.addWidget(self.export_btn)

        layout.addWidget(exp_box)

        self.setWidget(container)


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
            "PNG Image", "JPEG Image", "BMP Image",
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


# ═══════════════════════════ Video Recorder (3D) ═══════════════════════════ #


def qimage_to_numpy(qimage):
    """Convert QImage to numpy RGB array (even dimensions)."""
    qimage = qimage.convertToFormat(QImage.Format_RGB888)
    w = qimage.width() - qimage.width() % 2
    h = qimage.height() - qimage.height() % 2
    if w == 0 or h == 0:
        return None
    qimage = qimage.copy(0, 0, w, h)
    ptr = qimage.bits()
    ptr.setsize(h * w * 3)
    return np.ascontiguousarray(np.frombuffer(ptr, dtype=np.uint8).reshape((h, w, 3)))


class VideoRecorder:
    """Offline video renderer for multi-minute 3D L-System animations."""

    def __init__(self, parent=None):
        self.parent = parent
        self._cancelled = False

    def record(self, params: dict) -> bool:
        if not HAS_IMAGEIO:
            return False

        self._cancelled = False
        fps = params["fps"]
        duration = params["duration_seconds"]
        total_frames = int(fps * duration)
        if total_frames <= 0:
            return False

        hold_start = int(fps * params.get("hold_start_seconds", 0))
        hold_end = int(fps * params.get("hold_end_seconds", 0))
        anim_frames = max(total_frames - hold_start - hold_end, 1)

        try:
            if params["format"] == "mp4":
                writer = imageio.get_writer(
                    params["path"], fps=fps, codec="libx264",
                    output_params=["-pix_fmt", "yuv420p", "-crf", str(params.get("crf", 20))],
                )
            else:
                writer = imageio.get_writer(
                    params["path"], mode="I", duration=int(1000 / fps),
                )
        except Exception as e:
            print(f"Writer error: {e}")
            return False

        progress = QProgressDialog("Recording video...", "Cancel", 0, total_frames, self.parent)
        progress.setWindowTitle("Video Recording")
        progress.setWindowModality(Qt.WindowModal)
        progress.setMinimumDuration(0)
        progress.show()

        elapsed = QElapsedTimer()
        elapsed.start()
        frame_idx = 0

        try:
            first_frame = self._render_frame(params, 0.0)
            for _ in range(hold_start):
                if self._check_cancel(progress, frame_idx, total_frames, elapsed):
                    writer.close()
                    return False
                if first_frame is not None:
                    writer.append_data(first_frame)
                frame_idx += 1

            fade_frames = min(int(fps * 0.5), anim_frames // 4) if params.get("fade_in_out") else 0
            for i in range(anim_frames):
                if self._check_cancel(progress, frame_idx, total_frames, elapsed):
                    writer.close()
                    return False

                t = i / max(anim_frames - 1, 1)
                frame = self._render_frame(params, t)

                if fade_frames > 0:
                    if i < fade_frames:
                        alpha = i / fade_frames
                        frame = self._render_frame(params, t, fade_alpha=alpha)
                    elif i >= anim_frames - fade_frames:
                        alpha = (anim_frames - 1 - i) / fade_frames
                        frame = self._render_frame(params, t, fade_alpha=alpha)

                if frame is not None:
                    writer.append_data(frame)
                frame_idx += 1

            last_frame = self._render_frame(params, 1.0)
            for _ in range(hold_end):
                if self._check_cancel(progress, frame_idx, total_frames, elapsed):
                    writer.close()
                    return False
                if last_frame is not None:
                    writer.append_data(last_frame)
                frame_idx += 1

        except Exception as e:
            print(f"Recording error: {e}")
            writer.close()
            return False

        writer.close()
        progress.close()
        return True

    def _check_cancel(self, progress, frame_idx, total_frames, elapsed):
        if self._cancelled:
            return True
        progress.setValue(frame_idx)
        if progress.wasCanceled():
            self._cancelled = True
            return True
        if frame_idx % 10 == 0:
            QApplication.processEvents()
            if frame_idx > 0:
                avg_ms = elapsed.elapsed() / frame_idx
                remaining = avg_ms * (total_frames - frame_idx)
                mins = int(remaining // 60000)
                secs = int(remaining % 60000 // 1000)
                progress.setLabelText(
                    f"Frame {frame_idx}/{total_frames}  -  ETA {mins}m {secs}s"
                )
        return False

    def _render_frame(self, params, t, fade_alpha=1.0):
        easing_name = params.get("easing", "Ease In/Out")
        easing_fn = EASING_FUNCTIONS.get(easing_name, EASING_FUNCTIONS["Ease In/Out"])
        et = easing_fn(t)

        anim_type = params.get("animation_type", "Progressive Draw")

        if "Growth" in anim_type and "Rotate" in anim_type:
            return self._render_growth_rotate(params, et, fade_alpha)
        elif anim_type == "Growth (Iterations)":
            return self._render_growth(params, et, fade_alpha)
        elif anim_type == "Rotate 3D":
            return self._render_rotate(params, et, fade_alpha)
        else:
            return self._render_progressive(params, et, fade_alpha)

    def _render_progressive(self, params, t, fade_alpha=1.0):
        segments = params["segments"]
        total_segs = len(segments)
        visible = max(1, int(t * total_segs))
        return self._grab_3d_frame(params, visible, t)

    def _render_growth(self, params, t, fade_alpha=1.0):
        growth_cache = params.get("growth_cache", {})
        max_iter = params.get("max_iterations", 0)
        view_3d = params.get("view_3d")
        if view_3d is None:
            return None

        current_iter = min(int(t * max_iter), max_iter)
        if current_iter not in growth_cache:
            return None
        seg, dep, md = growth_cache[current_iter]

        view_3d.set_data(seg, dep, md)
        view_3d.update()
        QApplication.processEvents()
        return self._grab_3d_raw(params)

    def _render_rotate(self, params, t, fade_alpha=1.0):
        view_3d = params.get("view_3d")
        if view_3d is None:
            return None
        view_3d.visible_count = -1
        view_3d._display_list_dirty = True
        view_3d.rot_y = -45 + t * 360
        view_3d.update()
        QApplication.processEvents()
        return self._grab_3d_raw(params)

    def _render_growth_rotate(self, params, t, fade_alpha=1.0):
        growth_cache = params.get("growth_cache", {})
        max_iter = params.get("max_iterations", 0)
        view_3d = params.get("view_3d")
        if view_3d is None:
            return None

        if t < 0.5:
            gt = t * 2
            current_iter = min(int(gt * max_iter), max_iter)
            if current_iter in growth_cache:
                _, _, _, seg, dep, md = growth_cache[current_iter]
                view_3d.set_data(seg, dep, md)
        else:
            rt = (t - 0.5) * 2
            view_3d.rot_y = -45 + rt * 360

        view_3d._display_list_dirty = True
        view_3d.update()
        QApplication.processEvents()
        return self._grab_3d_raw(params)

    def _grab_3d_frame(self, params, visible, t):
        view_3d = params.get("view_3d")
        if view_3d is None:
            return None
        view_3d.visible_count = visible
        view_3d._display_list_dirty = True
        view_3d.update()
        QApplication.processEvents()
        return self._grab_3d_raw(params)

    def _grab_3d_raw(self, params):
        view_3d = params.get("view_3d")
        if view_3d is None:
            return None
        try:
            if hasattr(view_3d, "grabFramebuffer"):
                qimg = view_3d.grabFramebuffer()
            else:
                qimg = view_3d.grab().toImage()
            return qimage_to_numpy(qimg)
        except Exception as e:
            print(f"3D grab error: {e}")
            return None


# ═══════════════════════════ Main Window (3D) ═══════════════════════════════ #

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("L-System Studio - 3D")
        self.resize(1440, 900)

        # State
        self.lstring = ""
        self.current_max_iter = 0
        self.segments, self.depths, self.max_depth = [], [], 0
        self.current_params = {}
        self._growth_cache = {}

        # Animation
        self.anim_timer = QTimer()
        self.anim_timer.timeout.connect(self._anim_tick)
        self.anim_visible = 0
        self.anim_growth_iter = 0
        self._rotate_angle = -45.0

        # Live recording
        self.video_writer = None
        self.video_path = ""
        self.gif_writer = None
        self.gif_path = ""

        # Offline recorder
        self._recorder = VideoRecorder(self)

        # View
        self.view = LSystem3DWidget()
        self.setCentralWidget(self.view)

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
        self.statusBar().showMessage("Ready - Select a preset and Generate")

    # ── Menu ── #

    def _build_menu(self):
        mb = self.menuBar()
        file_menu = mb.addMenu("&File")
        file_menu.addAction("Export...", self._open_export_dialog, "Ctrl+E")
        file_menu.addSeparator()
        file_menu.addAction("Exit", self.close, "Ctrl+Q")

        view_menu = mb.addMenu("&View")
        view_menu.addAction(
            "Reset 3D View",
            lambda: (
                setattr(self.view, "rot_x", 25.0),
                setattr(self.view, "rot_y", -45.0),
                self.view.update(),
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
        self.statusBar().showMessage("Generating...")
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

        self.segments, self.depths = LSystem.interpret_3d(
            self.lstring, params["angle"], params["step_length"]
        )
        self.max_depth = max(self.depths) if self.depths else 0

        self._pregenerate_growth_data(params)
        self._update_appearance()
        self._reset_animation()

        self.statusBar().showMessage(
            f"Generated {len(self.lstring):,} chars -> "
            f"{len(self.segments):,} segments in {gen_time:.3f}s"
        )

    def _pregenerate_growth_data(self, params):
        self._growth_cache = {}
        current = params["axiom"]
        det_rules = {k: v[0][0] for k, v in params["rules"].items()}
        try:
            for i in range(params["iterations"] + 1):
                seg, dep = LSystem.interpret_3d(current, params["angle"], params["step_length"])
                md = max(dep) if dep else 0
                # Store as (seg2d, dep2d, md2, seg3d, dep3d, md3) for VideoRecorder compatibility
                self._growth_cache[i] = (seg, dep, md, seg, dep, md)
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

        self.view.color_scheme = scheme
        self.view.line_width = lw
        self.view.variable_width = var_w
        self.view.depth_alpha = d_alpha
        self.view.show_axes = ad.show_axes_cb.isChecked()
        self.view.show_grid = ad.show_axes_cb.isChecked()
        self.view.auto_rotate = ad.auto_rotate_cb.isChecked()
        self.view.bg_color = (bg.redF(), bg.greenF(), bg.blueF(), 1.0)
        self.view._display_list_dirty = True
        if HAS_OPENGL:
            self.view.makeCurrent()
            glClearColor(*self.view.bg_color)
        self.view.set_data(self.segments, self.depths, self.max_depth)

    # ── Animation ── #

    def _toggle_animation(self, playing):
        if playing:
            self.timeline_dock.play_btn.setText("Pause")
            if self.video_writer or self.gif_writer:
                self.timeline_dock.recording_label.setText("REC")
            self.anim_timer.start(max(5, 200 - self.timeline_dock.speed_slider.value() * 2))
        else:
            self.timeline_dock.play_btn.setText("Play")
            self.anim_timer.stop()
            if self.video_writer or self.gif_writer:
                self._stop_live_recording()

    def _reset_animation(self):
        self.anim_visible = 0
        self.anim_growth_iter = 0
        self._rotate_angle = -45.0
        self.view.visible_count = -1
        self.view._display_list_dirty = True
        self._update_appearance()
        self.timeline_dock.progress_bar.setValue(0)
        self.timeline_dock.play_btn.setChecked(False)

    def _update_anim_speed(self, val):
        if self.anim_timer.isActive():
            self.anim_timer.setInterval(max(5, 200 - val * 2))

    def _anim_tick(self):
        anim_type = self.timeline_dock.anim_type_combo.currentText()

        if "Rotate 3D" == anim_type:
            self._rotate_angle += 1.0
            self.view.rot_y = self._rotate_angle
            self.view._display_list_dirty = True
            self.view.update()
            progress = int(((self._rotate_angle + 45) % 360) / 360 * 100)
            self.timeline_dock.progress_bar.setValue(progress)

        elif "Growth + Rotate" in anim_type:
            if self.anim_growth_iter <= self.current_max_iter:
                if self.anim_growth_iter in self._growth_cache:
                    _, _, _, seg, dep, md = self._growth_cache[self.anim_growth_iter]
                    self.view.set_data(seg, dep, md)
                progress = int(self.anim_growth_iter / max(self.current_max_iter, 1) * 50)
                self.anim_growth_iter += 1
            else:
                self._rotate_angle += 1.0
                self.view.rot_y = self._rotate_angle
                self.view._display_list_dirty = True
                self.view.update()
                progress = 50 + int(((self._rotate_angle + 45) % 360) / 360 * 50)
            self.timeline_dock.progress_bar.setValue(progress)

        elif "Progressive" in anim_type:
            total = len(self.segments)
            step = max(1, total // 300)
            self.anim_visible = min(self.anim_visible + step, total)

            self.view.visible_count = self.anim_visible
            self.view._display_list_dirty = True
            self.view.update()

            progress = int(self.anim_visible / max(total, 1) * 100)
            self.timeline_dock.progress_bar.setValue(progress)

            if self.anim_visible >= total:
                if not (self.video_writer or self.gif_writer):
                    self.timeline_dock.play_btn.setChecked(False)

        else:  # Growth
            if self.anim_growth_iter in self._growth_cache:
                _, _, _, seg, dep, md = self._growth_cache[self.anim_growth_iter]
                self.view.set_data(seg, dep, md)

            progress = int(self.anim_growth_iter / max(self.current_max_iter, 1) * 100)
            self.timeline_dock.progress_bar.setValue(progress)

            self.anim_growth_iter += 1
            if self.anim_growth_iter > self.current_max_iter:
                if not (self.video_writer or self.gif_writer):
                    self.timeline_dock.play_btn.setChecked(False)

        self._capture_live_frame()

    # ── Live recording ── #

    def _capture_live_frame(self):
        if self.video_writer is None and self.gif_writer is None:
            return
        try:
            if HAS_OPENGL:
                qimg = self.view.grabFramebuffer()
            else:
                qimg = self.view.grab().toImage()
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

        if "MP4" in fmt or "GIF" in fmt:
            self._export_offline_video(dlg)
        else:
            self._export_image(fmt, dlg.width_spin.value(), dlg.height_spin.value())

    # ── Image export ── #

    def _export_image(self, fmt, w, h):
        ext = ".png" if "PNG" in fmt else ".jpg" if "JPEG" in fmt else ".bmp"
        path, _ = QFileDialog.getSaveFileName(self, "Export Image", f"lsystem_3d{ext}", f"{fmt} (*{ext})")
        if not path:
            return
        if HAS_OPENGL:
            self.view.grabFramebuffer().save(path)
        else:
            self.view.grab().save(path)
        self.statusBar().showMessage(f"Exported to {path}")

    # ── Offline video export ── #

    def _export_offline_video(self, dlg):
        if not HAS_IMAGEIO:
            QMessageBox.warning(self, "Error", "Video export requires imageio.\npip install imageio imageio-ffmpeg")
            return

        fmt = dlg.type_combo.currentText()
        is_mp4 = "MP4" in fmt
        ext = ".mp4" if is_mp4 else ".gif"
        default_name = f"lsystem_3d_animation{ext}"
        filter_str = "MP4 (*.mp4)" if is_mp4 else "GIF (*.gif)"
        path, _ = QFileDialog.getSaveFileName(self, "Save Video", default_name, filter_str)
        if not path:
            return

        if not self.segments:
            QMessageBox.warning(self, "Error", "Generate an L-System first.")
            return

        fps = dlg.fps_spin.value()
        duration = dlg.get_duration_seconds()
        if duration <= 0:
            QMessageBox.warning(self, "Error", "Duration must be > 0.")
            return

        anim_type = dlg.anim_type_combo.currentText()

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
            "segments": self.segments,
            "depths": self.depths,
            "max_depth": self.max_depth,
            "growth_cache": self._growth_cache,
            "max_iterations": self.current_max_iter,
            "color_scheme": ad.color_combo.currentText(),
            "line_width": ad.width_spin.value(),
            "bg_color_qcolor": bg,
            "variable_width": ad.variable_width_cb.isChecked(),
            "depth_alpha": ad.depth_alpha_cb.isChecked(),
            "is_3d": True,
            "view_3d": self.view,
        }

        self.statusBar().showMessage(f"Recording video to {path}...")
        success = self._recorder.record(params)

        if success:
            self.statusBar().showMessage(f"Video saved: {path}")
        else:
            self.statusBar().showMessage("Video recording cancelled or failed.")

        self._update_appearance()

    # ── Help ── #

    def _show_help(self):
        help_text = (
            "<h2>L-System Symbols (3D)</h2>"
            "<p><b>F, G, L</b> - Move forward and draw a line<br>"
            "<b>f</b> - Move forward without drawing<br>"
            "<b>+</b> - Turn left by angle (yaw)<br>"
            "<b>-</b> - Turn right by angle (yaw)<br>"
            "<b>|</b> - Turn 180 degrees<br>"
            "<b>[</b> - Push state onto stack (start branch)<br>"
            "<b>]</b> - Pop state from stack (end branch)</p>"
            "<h3>3D-Only Symbols</h3>"
            "<p><b>&amp;</b> - Pitch down<br>"
            "<b>^</b> - Pitch up<br>"
            "<b>\\</b> - Roll left<br>"
            "<b>/</b> - Roll right</p>"
            "<h3>Stochastic Rules</h3>"
            "<p>Assign probabilities in parentheses:<br>"
            "<code>F = F+F (0.5)<br>F = F-F (0.5)</code></p>"
        )
        QMessageBox.information(self, "L-System Symbols", help_text)

    # ── Cleanup ── #

    def closeEvent(self, event):
        self.anim_timer.stop()
        self._stop_live_recording()
        self.view.cleanup()
        event.accept()


# ═══════════════════════════════ Entry Point ═══════════════════════════════ #

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("L-System Studio 3D")

    window = MainWindow()
    window.show()

    sys.exit(app.exec())