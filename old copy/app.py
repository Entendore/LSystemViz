#!/usr/bin/env python3
"""
L-System 2D/3D Visualization and Animation Tool

Dependencies:
    pip install PySide6 numpy PyOpenGL imageio imageio-ffmpeg
"""

import sys
import math
import time
import random
import numpy as np

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QFormLayout, QGroupBox, QLabel, QLineEdit, QTextEdit, QSpinBox,
    QDoubleSpinBox, QComboBox, QPushButton, QCheckBox, QSlider,
    QTabWidget, QDockWidget, QFileDialog, QMessageBox, QSplitter,
    QSizePolicy, QScrollArea, QColorDialog, QProgressBar, QDialogButtonBox, QDialog
)
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import (
    QPainter, QPen, QColor, QFont, QAction, QPalette, QPainterPath, QImage, QPixmap
)

try:
    from PySide6.QtSvg import QSvgGenerator
    HAS_SVG = True
except ImportError:
    HAS_SVG = False

try:
    from PySide6.QtOpenGLWidgets import QOpenGLWidget
    from OpenGL.GL import *
    from OpenGL.GLU import *
    HAS_OPENGL = True
except ImportError:
    HAS_OPENGL = False

try:
    import imageio
    HAS_IMAGEIO = True
except ImportError:
    HAS_IMAGEIO = False


# ──────────────────────────── Color Utilities ────────────────────────────── #

COLOR_SCHEMES = [
    "Depth Gradient", "Rainbow", "Forest", "Ocean", "Fire", "Ice",
    "Monochrome", "Sunset", "Neon", "Pastel", "Thermal", "Aurora", 
    "Synthwave", "Candy", "Earth Tones", "Cyberpunk"
]

def get_segment_color(index, total, depth, max_depth, scheme):
    t = index / max(total - 1, 1)
    d = depth / max(max_depth, 1)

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
        if t < 0.33: return QColor(180 + int(75 * t * 3), int(60 * t * 3), 0)
        elif t < 0.66: u = (t - 0.33) * 3; return QColor(255, 60 + int(160 * u), 0)
        else: u = (t - 0.66) * 3; return QColor(255, 220 + int(35 * u), int(80 * u))
    elif scheme == "Ice":
        return QColor(int(140 + 115 * t), int(180 + 75 * (1 - d)), 255)
    elif scheme == "Monochrome":
        v = int(140 + 115 * t); return QColor(v, v, v)
    elif scheme == "Sunset":
        r = int(200 + 55 * t); g = int(80 + 100 * (1 - d)); b = int(50 + 120 * d)
        return QColor(min(r, 255), min(g, 255), min(b, 255))
    elif scheme == "Neon":
        hue = (int(t * 300) + 180) % 360; return QColor.fromHsv(hue, 255, 255)
    elif scheme == "Pastel":
        hue = int(t * 359) % 360; return QColor.fromHsv(hue, 120, 240)
    elif scheme == "Thermal":
        if t < 0.33: return QColor(int(255*t*3), 0, 0)
        elif t < 0.66: u=(t-0.33)*3; return QColor(255, int(255*u), 0)
        else: u=(t-0.66)*3; return QColor(255, 255, int(255*u))
    elif scheme == "Aurora":
        hue = int(120 + 100*t + 40*math.sin(t*10)) % 360; return QColor.fromHsv(hue, 200, 220)
    elif scheme == "Synthwave":
        return QColor.fromHsv(int(280 + 60*t) % 360, 220, 240)
    elif scheme == "Candy":
        return QColor.fromHsv(int(330 + 60*t) % 360, 180, 240)
    elif scheme == "Earth Tones":
        r = int(139 + 50*t); g = int(90 + 60*(1-d)); b = int(43 + 30*d)
        return QColor(min(r,255), min(g,255), min(b,255))
    elif scheme == "Cyberpunk":
        if t < 0.5: u = t*2; return QColor(int(255*u), 0, int(255*(1-u)))
        else: u = (t-0.5)*2; return QColor(0, int(255*u), int(255*u))
    return QColor(100, 220, 120)

def get_depth_width_factor(depth, max_depth, base_width, variable_width):
    if not variable_width or max_depth <= 0: return base_width
    depth_ratio = 1.0 - depth / max_depth
    return base_width * (0.2 + 0.8 * depth_ratio)

def get_depth_alpha(depth, max_depth, depth_alpha_enabled):
    if not depth_alpha_enabled or max_depth <= 0: return 255
    depth_ratio = depth / max_depth
    return int(60 + 195 * (1.0 - depth_ratio))


# ─────────────────────────── L-System Engine ─────────────────────────────── #

class LSystem:
    PRESETS = {
        "Koch Curve": {"axiom": "F", "rules": "F = F+F-F-F+F", "angle": 90.0, "iterations": 4, "dim": 2},
        "Koch Snowflake": {"axiom": "F++F++F", "rules": "F = F-F++F-F", "angle": 60.0, "iterations": 4, "dim": 2},
        "Sierpinski Triangle": {"axiom": "F-G-G", "rules": "F = F-G+F+G-F\nG = GG", "angle": 120.0, "iterations": 6, "dim": 2},
        "Dragon Curve": {"axiom": "FX", "rules": "X = X+YF+\nY = -FX-Y", "angle": 90.0, "iterations": 10, "dim": 2},
        "Fractal Plant": {"axiom": "X", "rules": "X = F+[[X]-X]-F[-FX]+X\nF = FF", "angle": 25.0, "iterations": 6, "dim": 2},
        "Hilbert Curve": {"axiom": "A", "rules": "A = -BF+AFA+FB-\nB = +AF-BFB-FA+", "angle": 90.0, "iterations": 5, "dim": 2},
        "Gosper Curve": {"axiom": "A", "rules": "A = A-B--B+A++AA+B-\nB = +A-BB--B-A++A+B", "angle": 60.0, "iterations": 4, "dim": 2},
        "Lévy C Curve": {"axiom": "F", "rules": "F = +F--F+", "angle": 45.0, "iterations": 12, "dim": 2},
        "Pentigree": {"axiom": "F-F-F-F-F", "rules": "F = F-F++F+F-F-F", "angle": 72.0, "iterations": 3, "dim": 2},
        "Barnsley Fern": {"axiom": "X", "rules": "X = F+[[X]-X]-F[-FX]+X\nF = FF", "angle": 25.0, "iterations": 5, "dim": 2},
        "Quadratic Koch Island": {"axiom": "F+F+F+F", "rules": "F = F+F-F-FF+F+F-F", "angle": 90.0, "iterations": 3, "dim": 2},
        "Peano Curve": {"axiom": "X", "rules": "X=XFYFX+F+YFXFY-F-XFYFX\nY=YFXFY-F-XFYFX+F+YFXFY", "angle": 90.0, "iterations": 3, "dim": 2},
        "Sierpinski Carpet": {"axiom": "YF", "rules": "X=YFYFX+F+YFYFX-F-YFY\nY=XFYFX-F-XFYFX+F+XFY", "angle": 90.0, "iterations": 3, "dim": 2},
        "Binary Tree": {"axiom": "0", "rules": "1=11\n0=1[+0]-0", "angle": 45.0, "iterations": 8, "dim": 2},
        "Fractal Weed": {"axiom": "F", "rules": "F=FF+[+F-F-F]-[-F+F+F]", "angle": 22.5, "iterations": 4, "dim": 2},
        "Stochastic Tree": {"axiom": "F", "rules": "F = F[+F]F[-F]F (0.5)\nF = F[+F]F (0.25)\nF = F[-F]F (0.25)", "angle": 25.7, "iterations": 5, "dim": 2},
        "3D Tree": {"axiom": "FA", "rules": "A = [&FL!A]/////[&FL!A]///////[&FL!A]", "angle": 22.5, "iterations": 4, "dim": 3},
        "3D Fractal Tree": {"axiom": "A", "rules": "A = F[+A][-A][/A][\\\\A]\nF = FF", "angle": 25.7, "iterations": 5, "dim": 3},
        "3D Bush": {"axiom": "F", "rules": "F = FF+[+F-F-F]-[-F+F+F]//[+F-F-F]//-[-F+F+F]", "angle": 22.5, "iterations": 3, "dim": 3},
        "3D Seaweed": {"axiom": "FA", "rules": "A = [&FA]/////[&FA]///////[&FA]", "angle": 26.0, "iterations": 5, "dim": 3},
        "3D Hilbert": {"axiom": "A", "rules": "A = B-F+CFC+F-D&F^D-F+&&CFC+F+B//\nB = A+F+CFB^F^D^^-F-D^|F^B|FC^F^A//\nC = |D^|F^B-F+C^F^A|&&FA^F^C+F+B^F^D//\nD = |CFB-F+B|FA^F^A|&FB-F+B|FC//", "angle": 90.0, "iterations": 2, "dim": 3},
        "3D Rose": {"axiom": "F", "rules": "F=F[+&F]F[-&F]/F", "angle": 25.0, "iterations": 5, "dim": 3},
    }

    @staticmethod
    def parse_rules(rules_text):
        rules = {}
        for line in rules_text.strip().split("\n"):
            line = line.strip()
            if not line or line.startswith("#"): continue
            for sep in ["→", "=", ":"]:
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
                                        prob = float(value[idx+1:-1].strip())
                                        value = value[:idx].strip()
                                    except ValueError: pass
                            if key not in rules: rules[key] = []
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
                    raise ValueError(f"String too long at iteration {i+1} ({len(current):,} chars).")
            return current

        det_map, stoch_map = {}, {}
        for k, options in rules.items():
            if len(options) == 1: det_map[k] = options[0][0]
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
                if c in det_map: new_parts.append(det_map[c])
                elif c in stoch_map:
                    s, cum = stoch_map[c]
                    idx = min(np.searchsorted(cum, _random()), len(s) - 1)
                    new_parts.append(s[idx])
                else: new_parts.append(c)
            current = "".join(new_parts)
            if len(current) > 5_000_000:
                raise ValueError(f"String too long at iteration {i+1} ({len(current):,} chars).")
        return current

    @staticmethod
    def interpret_2d(lstring, angle, step=1.0):
        segments, depths = [], []
        x, y, heading, depth = 0.0, 0.0, 90.0, 0
        stack = []
        for ch in lstring:
            if ch in ("F", "G", "L"):
                rad = math.radians(heading)
                nx, ny = x + step * math.cos(rad), y + step * math.sin(rad)
                segments.append(((x, y), (nx, ny))); depths.append(depth)
                x, y = nx, ny
            elif ch == "f":
                rad = math.radians(heading); x += step * math.cos(rad); y += step * math.sin(rad)
            elif ch == "+": heading += angle
            elif ch == "-": heading -= angle
            elif ch == "|": heading += 180
            elif ch == "[": stack.append((x, y, heading, depth)); depth += 1
            elif ch == "]":
                if stack: x, y, heading, depth = stack.pop()
        return segments, depths

    @staticmethod
    def interpret_3d(lstring, angle, step=1.0):
        segments, depths = [], []
        pos, H, L, U = np.array([0.,0.,0.]), np.array([0.,1.,0.]), np.array([-1.,0.,0.]), np.array([0.,0.,1.])
        stack, depth = [], 0
        a = math.radians(angle)
        def rot(axis, angle):
            ax = axis / (np.linalg.norm(axis) + 1e-12); c, s = math.cos(angle), math.sin(angle); t = 1.0 - c; x, y, z = ax
            return np.array([[t*x*x+c, t*x*y-s*z, t*x*z+s*y], [t*x*y+s*z, t*y*y+c, t*y*z-s*x], [t*x*z-s*y, t*y*z+s*x, t*z*z+c]])
        for ch in lstring:
            if ch in ("F", "G", "L"):
                npos = pos + H * step; segments.append((pos.copy(), npos.copy())); depths.append(depth); pos = npos
            elif ch == "f": pos = pos + H * step
            elif ch == "+": R=rot(U,a); H=R@H; L=R@L
            elif ch == "-": R=rot(U,-a); H=R@H; L=R@L
            elif ch == "&": R=rot(L,a); H=R@H; U=R@U
            elif ch == "^": R=rot(L,-a); H=R@H; U=R@U
            elif ch == "\\": R=rot(H,a); L=R@L; U=R@U
            elif ch == "/": R=rot(H,-a); L=R@L; U=R@U
            elif ch == "|": R=rot(U,math.pi); H=R@H; L=R@L
            elif ch == "[": stack.append((pos.copy(), H.copy(), L.copy(), U.copy(), depth)); depth += 1
            elif ch == "]":
                if stack: pos, H, L, U, depth = stack.pop()
        return segments, depths


# ─────────────────────────── 2D View Widget ──────────────────────────────── #

class LSystem2DWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.segments, self.depths, self.max_depth = [], [], 0
        self.color_scheme, self.bg_color, self.line_width = "Depth Gradient", QColor(18, 18, 28), 1.5
        self.variable_width, self.depth_alpha = False, False
        self.scale, self.offset_x, self.offset_y = 1.0, 0.0, 0.0
        self.auto_fit = True; self._last_pos = None; self.visible_count = -1
        self._full_bounds = None; self._pixmap_cache = None; self._cache_dirty = True
        self.setMinimumSize(300, 300); self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setFocusPolicy(Qt.StrongFocus)

    def set_data(self, segments, depths, max_depth):
        self.segments, self.depths, self.max_depth = segments, depths, max_depth
        self.visible_count = -1; self.auto_fit = True; self._precompute_bounds(); self._cache_dirty = True; self.update()

    def clear(self):
        self.segments, self.depths, self.max_depth = [], [], 0; self.visible_count = -1
        self._full_bounds = None; self._pixmap_cache = None; self._cache_dirty = True; self.update()

    def _precompute_bounds(self):
        if not self.segments: self._full_bounds = None; return
        xs = [s[0][0] for s in self.segments] + [s[1][0] for s in self.segments]
        ys = [s[0][1] for s in self.segments] + [s[1][1] for s in self.segments]
        if xs: self._full_bounds = (min(xs), max(xs), min(ys), max(ys))
        else: self._full_bounds = None

    def _compute_transform(self, w=None, h=None):
        if not self.segments: return
        width = w or self.width(); height = h or self.height()
        if self._full_bounds: min_x, max_x, min_y, max_y = self._full_bounds
        else:
            n = len(self.segments) if self.visible_count < 0 else min(self.visible_count, len(self.segments))
            xs = [s[0][0] for s in self.segments[:n]] + [s[1][0] for s in self.segments[:n]]
            ys = [s[0][1] for s in self.segments[:n]] + [s[1][1] for s in self.segments[:n]]
            if not xs: return
            min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
        dw, dh = max_x - min_x or 1.0, max_y - min_y or 1.0
        pad = 50; sx = (width - 2 * pad) / dw; sy = (height - 2 * pad) / dh
        self.scale = min(sx, sy); self.offset_x = width / 2 - (min_x + max_x) / 2 * self.scale
        self.offset_y = height / 2 + (min_y + max_y) / 2 * self.scale
        self.auto_fit = False

    def _to_screen(self, x, y): return x * self.scale + self.offset_x, -y * self.scale + self.offset_y

    def render_to_image(self, width, height):
        """High-res export helper"""
        img = QImage(width, height, QImage.Format_ARGB32); img.fill(self.bg_color)
        p = QPainter(img); p.setRenderHint(QPainter.Antialiasing, True)
        self._compute_transform(width, height); self._draw_segments(p, width, height)
        p.end(); self.auto_fit = True; self._cache_dirty = True; return img

    def _draw_segments(self, p, width, height):
        n = len(self.segments) if self.visible_count < 0 else min(self.visible_count, len(self.segments))
        total = max(n, 1)
        depth_based = {"Depth Gradient", "Forest", "Ice", "Sunset", "Earth Tones"}
        if self.color_scheme in depth_based and not self.depth_alpha and not self.variable_width:
            paths_by_depth = {}
            for i in range(n):
                d = self.depths[i] if i < len(self.depths) else 0
                if d not in paths_by_depth: paths_by_depth[d] = QPainterPath()
                (x1, y1), (x2, y2) = self.segments[i]
                sx1, sy1 = self._to_screen(x1, y1); sx2, sy2 = self._to_screen(x2, y2)
                path = paths_by_depth[d]; path.moveTo(sx1, sy1); path.lineTo(sx2, sy2)
            for d, path in paths_by_depth.items():
                color = get_segment_color(0, total, d, self.max_depth, self.color_scheme)
                p.setPen(QPen(color, self.line_width, cap=Qt.RoundCap)); p.drawPath(path)
        else:
            for i in range(n):
                (x1, y1), (x2, y2) = self.segments[i]
                sx1, sy1 = self._to_screen(x1, y1); sx2, sy2 = self._to_screen(x2, y2)
                d = self.depths[i] if i < len(self.depths) else 0
                color = get_segment_color(i, total, d, self.max_depth, self.color_scheme)
                color.setAlpha(get_depth_alpha(d, self.max_depth, self.depth_alpha))
                lw = get_depth_width_factor(d, self.max_depth, self.line_width, self.variable_width)
                p.setPen(QPen(color, lw, cap=Qt.RoundCap)); p.drawLine(int(sx1), int(sy1), int(sx2), int(sy2))

    def paintEvent(self, event):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing, True); p.fillRect(self.rect(), self.bg_color)
        if not self.segments:
            p.setPen(QColor(120, 120, 140)); p.setFont(QFont("Sans", 12))
            p.drawText(self.rect(), Qt.AlignCenter, "Generate an L-System to visualize"); p.end(); return
        if self.auto_fit: self._compute_transform()
        if self._cache_dirty or self._pixmap_cache is None or self._pixmap_cache.size() != self.size() * self.devicePixelRatio():
            self._pixmap_cache = QPixmap(self.size() * self.devicePixelRatio())
            self._pixmap_cache.setDevicePixelRatio(self.devicePixelRatio()); self._pixmap_cache.fill(self.bg_color)
            pp = QPainter(self._pixmap_cache); pp.setRenderHint(QPainter.Antialiasing, True); self._draw_segments(pp, self.width(), self.height())
            n = len(self.segments) if self.visible_count < 0 else min(self.visible_count, len(self.segments))
            pp.setPen(QColor(160, 160, 180, 200)); pp.setFont(QFont("Sans", 9)); pp.drawText(10, self.height() - 10, f"Segments: {n:,}")
            pp.end(); self._cache_dirty = False
        p.drawPixmap(0, 0, self._pixmap_cache); p.end()

    def mousePressEvent(self, event): self._last_pos = event.position(); self.setFocus()
    def mouseMoveEvent(self, event):
        if not self._last_pos: return
        pos = event.position(); dx = pos.x() - self._last_pos.x(); dy = pos.y() - self._last_pos.y()
        if event.buttons() & Qt.LeftButton: self.auto_fit = False; self.offset_x += dx; self.offset_y += dy; self._cache_dirty = True
        elif event.buttons() & Qt.RightButton: self.auto_fit = False; self.scale *= 1.005 ** dx; self._cache_dirty = True
        self._last_pos = pos; self.update()
    def mouseReleaseEvent(self, event): self._last_pos = None
    def wheelEvent(self, event):
        self.auto_fit = False; delta = event.angleDelta().y(); factor = 1.15 if delta > 0 else 1.0 / 1.15
        pos = event.position(); self.offset_x = pos.x() - (pos.x() - self.offset_x) * factor
        self.offset_y = pos.y() - (pos.y() - self.offset_y) * factor; self.scale *= factor; self._cache_dirty = True; self.update()
    def resizeEvent(self, event): self._cache_dirty = True; super().resizeEvent(event)
    def keyPressEvent(self, event):
        if event.key() == Qt.Key_R: self.auto_fit = True; self._cache_dirty = True; self.update()
        elif event.key() in (Qt.Key_Plus, Qt.Key_Equal):
            self.auto_fit = False; f = 1.2; cx, cy = self.width()/2, self.height()/2
            self.offset_x = cx - (cx - self.offset_x)*f; self.offset_y = cy - (cy - self.offset_y)*f; self.scale *= f; self._cache_dirty = True; self.update()
        elif event.key() == Qt.Key_Minus:
            self.auto_fit = False; f = 1/1.2; cx, cy = self.width()/2, self.height()/2
            self.offset_x = cx - (cx - self.offset_x)*f; self.offset_y = cy - (cy - self.offset_y)*f; self.scale *= f; self._cache_dirty = True; self.update()
        else: super().keyPressEvent(event)


# ─────────────────────────── 3D View Widget ──────────────────────────────── #

if HAS_OPENGL:
    class LSystem3DWidget(QOpenGLWidget):
        def __init__(self, parent=None):
            super().__init__(parent)
            self.segments, self.depths, self.max_depth = [], [], 0
            self.color_scheme, self.bg_color, self.line_width = "Depth Gradient", (0.06, 0.06, 0.10, 1.0), 1.5
            self.variable_width, self.depth_alpha = False, False
            self.rot_x, self.rot_y, self.camera_dist = 25.0, -45.0, 5.0
            self.center, self.radius = np.zeros(3), 1.0
            self._last_pos, self.visible_count = None, -1
            self.auto_rotate, self.show_axes, self.show_grid = False, True, True
            self._display_list_id, self._display_list_dirty = None, True
            self._rotate_timer = QTimer(self); self._rotate_timer.timeout.connect(lambda: (setattr(self, 'rot_y', self.rot_y + 0.3), self.update()))
            self.setMinimumSize(300, 300); self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding); self.setFocusPolicy(Qt.StrongFocus)

        def set_data(self, segments, depths, max_depth):
            self.segments, self.depths, self.max_depth = segments, depths, max_depth
            self.visible_count = -1; self._display_list_dirty = True; self._compute_bounds(); self.update()
        def clear(self): self.segments, self.depths, self.max_depth = [], [], 0; self.visible_count = -1; self._display_list_dirty = True; self.update()
        def _compute_bounds(self):
            if not self.segments: self.center, self.radius = np.zeros(3), 1.0; return
            pts = np.array([p for seg in self.segments for p in seg]); self.center = pts.mean(axis=0)
            diffs = pts - self.center; self.radius = max(np.max(np.linalg.norm(diffs, axis=1)), 1e-6)
        def initializeGL(self):
            glClearColor(*self.bg_color); glEnable(GL_LINE_SMOOTH); glEnable(GL_BLEND)
            glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA); glEnable(GL_DEPTH_TEST); glHint(GL_LINE_SMOOTH_HINT, GL_NICEST)
        def resizeGL(self, w, h):
            glViewport(0, 0, w, h); glMatrixMode(GL_PROJECTION); glLoadIdentity(); gluPerspective(45, w/max(h,1), 0.01, 500.0); glMatrixMode(GL_MODELVIEW)
        def paintGL(self):
            glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT); glLoadIdentity(); glTranslatef(0, 0, -self.camera_dist)
            glRotatef(self.rot_x, 1, 0, 0); glRotatef(self.rot_y, 0, 1, 0)
            if self.auto_rotate and not self._rotate_timer.isActive(): self._rotate_timer.start(16)
            elif not self.auto_rotate and self._rotate_timer.isActive(): self._rotate_timer.stop()
            s = 2.0 / self.radius if self.radius > 0 else 1.0; glScalef(s, s, s); glTranslatef(-self.center[0], -self.center[1], -self.center[2])
            if self.show_grid: self._draw_grid()
            if self.show_axes: self._draw_axes()
            if self.segments:
                if self._display_list_dirty or self._display_list_id is None: self._compile_display_list(); self._display_list_dirty = False
                glCallList(self._display_list_id)
        def _compile_display_list(self):
            if self._display_list_id is not None: glDeleteLists(self._display_list_id, 1)
            self._display_list_id = glGenLists(1); glNewList(self._display_list_id, GL_COMPILE)
            n = len(self.segments) if self.visible_count < 0 else min(self.visible_count, len(self.segments))
            total = max(n, 1); glLineWidth(self.line_width); glBegin(GL_LINES)
            for i in range(n):
                p1, p2 = self.segments[i]; d = self.depths[i] if i < len(self.depths) else 0
                c = get_segment_color(i, total, d, self.max_depth, self.color_scheme)
                a = get_depth_alpha(d, self.max_depth, self.depth_alpha) / 255.0
                glColor4f(c.redF(), c.greenF(), c.blueF(), a); glVertex3f(*p1); glVertex3f(*p2)
            glEnd(); glEndList()
        def _draw_grid(self):
            glLineWidth(0.5); glBegin(GL_LINES); ext = self.radius * 1.5; st = ext / 5; y = self.center[1] - self.radius
            for i in range(11):
                t = -ext + i * st; glColor4f(0.3, 0.3, 0.35, 0.3); glVertex3f(t, y, -ext); glVertex3f(t, y, ext); glVertex3f(-ext, y, t); glVertex3f(ext, y, t)
            glEnd()
        def _draw_axes(self):
            glLineWidth(2.0); l = self.radius * 0.4; o = self.center - np.array([0, self.radius, 0]); glBegin(GL_LINES)
            glColor3f(0.9, 0.2, 0.2); glVertex3f(*o); glVertex3f(o[0]+l, o[1], o[2])
            glColor3f(0.2, 0.9, 0.2); glVertex3f(*o); glVertex3f(o[0], o[1]+l, o[2])
            glColor3f(0.2, 0.2, 0.9); glVertex3f(*o); glVertex3f(o[0], o[1], o[2]+l); glEnd()
        def mousePressEvent(self, event): self._last_pos = event.position(); self.setFocus()
        def mouseMoveEvent(self, event):
            if not self._last_pos: return; pos = event.position(); dx, dy = pos.x() - self._last_pos.x(), pos.y() - self._last_pos.y()
            if event.buttons() & Qt.LeftButton: self.rot_y += dx * 0.5; self.rot_x = max(-90, min(90, self.rot_x + dy * 0.5))
            elif event.buttons() & Qt.RightButton: self.camera_dist = max(1.0, min(50.0, self.camera_dist + dy * 0.03))
            self._last_pos = pos; self.update()
        def mouseReleaseEvent(self, event): self._last_pos = None
        def wheelEvent(self, event): d = event.angleDelta().y(); self.camera_dist = max(1.0, min(50.0, self.camera_dist * (0.92 if d > 0 else 1.08))); self.update()
        def keyPressEvent(self, event):
            if event.key() == Qt.Key_R: self.rot_x, self.rot_y, self.camera_dist = 25.0, -45.0, 5.0; self._compute_bounds(); self.update()
            else: super().keyPressEvent(event)
        def cleanup(self):
            self._rotate_timer.stop()
            if self._display_list_id is not None: self.makeCurrent(); glDeleteLists(self._display_list_id, 1); self._display_list_id = None
else:
    class LSystem3DWidget(QWidget):
        def __init__(self, parent=None):
            super().__init__(parent)
            self.setMinimumSize(300, 300)

        def set_data(self, *a):
            pass

        def clear(self):
            self.update()

        def cleanup(self):
            pass

        def paintEvent(self, event):
            p = QPainter(self)
            p.fillRect(self.rect(), QColor(30, 30, 40))
            p.setPen(QColor(200, 100, 100))
            p.setFont(QFont("Sans", 11))
            p.drawText(self.rect(), Qt.AlignCenter, "3D view requires PyOpenGL\npip install PyOpenGL PyOpenGL_accelerate")
            p.end()


# ──────────────────────── Export Dialog ──────────────────────────── #

class ExportDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent); self.setWindowTitle("Export Settings"); self.setMinimumWidth(350)
        layout = QVBoxLayout(self); form = QFormLayout()
        self.type_combo = QComboBox()
        self.type_combo.addItems(["PNG Image", "JPEG Image", "BMP Image", "SVG Vector", "MP4 Video", "GIF Animation"])
        self.type_combo.currentTextChanged.connect(self._toggle_options)
        form.addRow("Format:", self.type_combo)
        self.width_spin = QSpinBox(); self.width_spin.setRange(100, 8000); self.width_spin.setValue(1920); self.width_spin.setSuffix(" px")
        self.height_spin = QSpinBox(); self.height_spin.setRange(100, 8000); self.height_spin.setValue(1080); self.height_spin.setSuffix(" px")
        form.addRow("Width:", self.width_spin); form.addRow("Height:", self.height_spin)
        self.fps_spin = QSpinBox(); self.fps_spin.setRange(5, 60); self.fps_spin.setValue(30); self.fps_spin.setSuffix(" fps")
        form.addRow("Frame Rate:", self.fps_spin)
        self.quality_spin = QSpinBox(); self.quality_spin.setRange(1, 100); self.quality_spin.setValue(20); self.quality_spin.setPrefix("CRF ")
        form.addRow("MP4 Quality:", self.quality_spin)
        layout.addLayout(form)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttons.accepted.connect(self.accept); self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons); self._toggle_options(self.type_combo.currentText())

    def _toggle_options(self, text):
        is_video = "MP4" in text or "GIF" in text; is_img = not is_video
        self.width_spin.setEnabled(is_img); self.height_spin.setEnabled(is_img)
        self.fps_spin.setEnabled(is_video); self.quality_spin.setEnabled("MP4" in text)


# ──────────────────────── Dock Panels ──────────────────────────── #

class ConfigDock(QDockWidget):
    generate_requested = Signal()
    def __init__(self, parent=None):
        super().__init__("L-System Configuration", parent); self.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)
        scroll = QScrollArea(); scroll.setWidgetResizable(True); container = QWidget(); layout = QVBoxLayout(container); layout.setSpacing(8)
        
        grp = QGroupBox("Presets"); gl = QVBoxLayout(grp)
        self.preset_combo = QComboBox(); names = ["(Custom)"] + list(LSystem.PRESETS.keys()); self.preset_combo.addItems(names)
        self.preset_combo.currentTextChanged.connect(self._on_preset); gl.addWidget(self.preset_combo); layout.addWidget(grp)

        grp = QGroupBox("Parameters"); fl = QFormLayout(grp)
        self.axiom_edit = QLineEdit("F"); fl.addRow("Axiom:", self.axiom_edit)
        self.rules_edit = QTextEdit("F = F+F-F-F+F"); self.rules_edit.setMaximumHeight(100)
        self.rules_edit.setPlaceholderText("F = F+F-F-F+F\n\nStochastic:\nF = F+F (0.6)\nF = F-F (0.4)"); fl.addRow("Rules:", self.rules_edit)
        self.angle_spin = QDoubleSpinBox(); self.angle_spin.setRange(0.1, 360.0); self.angle_spin.setValue(90.0); self.angle_spin.setSingleStep(1.0); fl.addRow("Angle:", self.angle_spin)
        self.iter_spin = QSpinBox(); self.iter_spin.setRange(0, 15); self.iter_spin.setValue(4); fl.addRow("Iterations:", self.iter_spin)
        self.step_spin = QDoubleSpinBox(); self.step_spin.setRange(0.1, 100.0); self.step_spin.setValue(1.0); self.step_spin.setSingleStep(0.5); fl.addRow("Step:", self.step_spin)
        self.stochastic_cb = QCheckBox("Stochastic Rules"); fl.addRow(self.stochastic_cb)
        layout.addWidget(grp)

        self.gen_btn = QPushButton("⚡ Generate L-System")
        self.gen_btn.setStyleSheet("QPushButton{background:#2a7a3a;color:white;font-weight:bold;padding:10px;border-radius:4px} QPushButton:hover{background:#35914a}")
        self.gen_btn.clicked.connect(self.generate_requested); layout.addWidget(self.gen_btn)
        layout.addStretch(); scroll.setWidget(container); self.setWidget(scroll)

    def _on_preset(self, name):
        if name == "(Custom)" or name not in LSystem.PRESETS: return
        p = LSystem.PRESETS[name]
        self.axiom_edit.setText(p["axiom"]); self.rules_edit.setText(p["rules"])
        self.angle_spin.setValue(p["angle"]); self.iter_spin.setValue(p["iterations"]); self.step_spin.setValue(1.0)
        self.stochastic_cb.setChecked("Stochastic" in name)

    def get_params(self):
        return {"axiom": self.axiom_edit.text().strip(), "rules": LSystem.parse_rules(self.rules_edit.toPlainText()),
                "angle": self.angle_spin.value(), "iterations": self.iter_spin.value(), "step_length": self.step_spin.value(),
                "stochastic": self.stochastic_cb.isChecked()}


class AppearanceDock(QDockWidget):
    appearance_changed = Signal()
    def __init__(self, parent=None):
        super().__init__("Appearance", parent); self.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)
        container = QWidget(); layout = QVBoxLayout(container); layout.setSpacing(8)
        grp = QGroupBox("Colors & Lines"); fl = QFormLayout(grp)
        self.color_combo = QComboBox(); self.color_combo.addItems(COLOR_SCHEMES); fl.addRow("Scheme:", self.color_combo)
        self.width_spin = QDoubleSpinBox(); self.width_spin.setRange(0.3, 10.0); self.width_spin.setValue(1.5); self.width_spin.setSingleStep(0.5); fl.addRow("Width:", self.width_spin)
        self.variable_width_cb = QCheckBox("Variable Width"); fl.addRow(self.variable_width_cb)
        self.depth_alpha_cb = QCheckBox("Depth Transparency"); fl.addRow(self.depth_alpha_cb)
        self.bg_btn = QPushButton("  "); self.bg_btn.setFixedSize(60, 26); self._bg_color = QColor(18, 18, 28)
        self.bg_btn.setStyleSheet(f"background-color: {self._bg_color.name()}; border: 1px solid #555"); self.bg_btn.clicked.connect(self._pick_bg_color); fl.addRow("Background:", self.bg_btn)
        self.show_axes_cb = QCheckBox("Show Axes / Grid"); self.show_axes_cb.setChecked(True); fl.addRow(self.show_axes_cb)
        self.auto_rotate_cb = QCheckBox("Auto-Rotate (3D)"); fl.addRow(self.auto_rotate_cb)
        layout.addWidget(grp); layout.addStretch(); self.setWidget(container)
        for w in [self.color_combo, self.width_spin, self.variable_width_cb, self.depth_alpha_cb, self.show_axes_cb, self.auto_rotate_cb]:
            if isinstance(w, QComboBox): w.currentTextChanged.connect(self.appearance_changed)
            else: w.stateChanged.connect(self.appearance_changed) if isinstance(w, QCheckBox) else w.valueChanged.connect(self.appearance_changed)

    def _pick_bg_color(self):
        c = QColorDialog.getColor(self._bg_color, self, "Background Color")
        if c.isValid(): self._bg_color = c; self.bg_btn.setStyleSheet(f"background-color: {c.name()}; border: 1px solid #555"); self.appearance_changed.emit()
    def get_bg_color(self): return self._bg_color


class TimelineDock(QDockWidget):
    animation_toggled = Signal(bool); animation_reset = Signal(); animation_speed_changed = Signal(int)
    animation_type_changed = Signal(str); step_forward = Signal(); export_requested = Signal()
    def __init__(self, parent=None):
        super().__init__("Timeline & Export", parent); self.setAllowedAreas(Qt.BottomDockWidgetArea | Qt.TopDockWidgetArea)
        container = QWidget(); layout = QHBoxLayout(container); layout.setSpacing(12)

        # Animation Controls
        anim_box = QGroupBox("Animation"); al = QHBoxLayout(anim_box)
        self.anim_type_combo = QComboBox(); self.anim_type_combo.addItems(["Progressive Draw", "Growth (Iterations)"])
        self.anim_type_combo.currentTextChanged.connect(self.animation_type_changed); al.addWidget(self.anim_type_combo)
        self.play_btn = QPushButton("▶ Play"); self.play_btn.setCheckable(True); self.play_btn.setStyleSheet("QPushButton{padding:6px 12px} QPushButton:checked{background:#7a2a2a;color:white}")
        self.play_btn.toggled.connect(self.animation_toggled); al.addWidget(self.play_btn)
        self.reset_btn = QPushButton("⟲"); self.reset_btn.setMaximumWidth(40); self.reset_btn.clicked.connect(self.animation_reset); al.addWidget(self.reset_btn)
        self.step_btn = QPushButton("⏭"); self.step_btn.setMaximumWidth(40); self.step_btn.clicked.connect(self.step_forward); al.addWidget(self.step_btn)
        al.addWidget(QLabel("Speed:")); self.speed_slider = QSlider(Qt.Horizontal); self.speed_slider.setRange(1, 100); self.speed_slider.setValue(50)
        self.speed_slider.valueChanged.connect(self.animation_speed_changed); al.addWidget(self.speed_slider)
        self.progress_bar = QProgressBar(); self.progress_bar.setValue(0); self.progress_bar.setTextVisible(True); self.progress_bar.setFixedWidth(200); al.addWidget(self.progress_bar)
        self.autofit_cb = QCheckBox("Auto-Fit"); self.autofit_cb.setChecked(True); al.addWidget(self.autofit_cb)
        layout.addWidget(anim_box)

        # Export Controls
        exp_box = QGroupBox("Recording & Export"); el = QHBoxLayout(exp_box)
        self.record_mp4_cb = QCheckBox("MP4"); self.record_mp4_cb.setEnabled(HAS_IMAGEIO); el.addWidget(self.record_mp4_cb)
        self.record_gif_cb = QCheckBox("GIF"); self.record_gif_cb.setEnabled(HAS_IMAGEIO); el.addWidget(self.record_gif_cb)
        self.recording_label = QLabel(""); self.recording_label.setStyleSheet("color: #ff5555; font-weight: bold;"); el.addWidget(self.recording_label)
        self.export_btn = QPushButton("📷 Export Image / SVG"); self.export_btn.clicked.connect(self.export_requested); el.addWidget(self.export_btn)
        layout.addWidget(exp_box)

        self.setWidget(container)


# ─────────────────────────── Main Window ─────────────────────────────────── #

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("L-System Studio — 2D & 3D"); self.resize(1440, 900)

        self.lstring, self.current_max_iter = "", 0
        self.segments_2d, self.depths_2d, self.max_depth_2d = [], [], 0
        self.segments_3d, self.depths_3d, self.max_depth_3d = [], [], 0
        self.current_params = {}; self._growth_cache = {}
        
        self.anim_timer = QTimer(); self.anim_timer.timeout.connect(self._anim_tick)
        self.anim_visible, self.anim_growth_iter = 0, 0
        self.video_writer, self.video_path = None, ""
        self.gif_writer, self.gif_path = None, ""

        self.view_2d = LSystem2DWidget(); self.view_3d = LSystem3DWidget()
        self.tabs = QTabWidget(); self.tabs.addTab(self.view_2d, "2D Canvas"); self.tabs.addTab(self.view_3d, "3D Viewport")
        self.setCentralWidget(self.tabs)

        # Docks
        self.config_dock = ConfigDock(); self.appearance_dock = AppearanceDock(); self.timeline_dock = TimelineDock()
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

        self._build_menu(); self._apply_style()
        self.statusBar().showMessage("Ready — Select a preset and Generate")

    def _build_menu(self):
        mb = self.menuBar()
        file_menu = mb.addMenu("&File")
        file_menu.addAction("Export…", self._open_export_dialog, "Ctrl+E")
        file_menu.addSeparator(); file_menu.addAction("Exit", self.close, "Ctrl+Q")
        view_menu = mb.addMenu("&View")
        view_menu.addAction("Reset 2D View", lambda: (setattr(self.view_2d, 'auto_fit', True), setattr(self.view_2d, '_cache_dirty', True), self.view_2d.update()))
        view_menu.addAction("Reset 3D View", lambda: (setattr(self.view_3d, 'rot_x', 25.0), setattr(self.view_3d, 'rot_y', -45.0), self.view_3d.update()))
        view_menu.addSeparator(); view_menu.addAction("Toggle Fullscreen", self.showNormal if self.isFullScreen() else self.showFullScreen, "F11")
        help_menu = mb.addMenu("&Help")
        help_menu.addAction("L-System Symbols", self._show_help)

    def _apply_style(self):
        self.setStyleSheet("""
            QMainWindow { background: #1e1e2e; }
            QDockWidget { color: #cdd6f4; font-weight: bold; }
            QDockWidget::title { background: #181825; padding: 6px; border: 1px solid #313244; }
            QGroupBox { font-weight: bold; color: #cdd6f4; border: 1px solid #45475a; border-radius: 6px; margin-top: 10px; padding-top: 14px; }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
            QLabel { color: #bac2de; }
            QLineEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox { background: #313244; color: #cdd6f4; border: 1px solid #45475a; border-radius: 4px; padding: 4px; }
            QPushButton { background: #45475a; color: #cdd6f4; border: none; border-radius: 4px; padding: 6px 12px; }
            QPushButton:hover { background: #585b70; }
            QProgressBar { border: 1px solid #45475a; border-radius: 4px; text-align: center; color: #cdd6f4; background: #313244; }
            QProgressBar::chunk { background: #89b4fa; }
            QTabWidget::pane { border: 1px solid #45475a; }
            QTabBar::tab { background: #313244; color: #bac2de; padding: 8px 20px; border-top-left-radius: 4px; border-top-right-radius: 4px; }
            QTabBar::tab:selected { background: #45475a; color: #cdd6f4; }
            QStatusBar { color: #a6adc8; background: #181825; }
            QMenuBar { background: #181825; color: #cdd6f4; } QMenuBar::item:selected { background: #45475a; }
            QMenu { background: #313244; color: #cdd6f4; border: 1px solid #45475a; } QMenu::item:selected { background: #45475a; }
        """)

    def _generate(self):
        params = self.config_dock.get_params()
        if not params["axiom"] or not params["rules"]:
            QMessageBox.warning(self, "Error", "Axiom and Rules cannot be empty."); return
        self.statusBar().showMessage("Generating…"); QApplication.processEvents()
        try:
            t0 = time.perf_counter()
            self.lstring = LSystem.generate(params["axiom"], params["rules"], params["iterations"], params["stochastic"])
            gen_time = time.perf_counter() - t0
        except ValueError as e:
            QMessageBox.warning(self, "Error", str(e)); self.statusBar().showMessage("Failed"); return

        self.current_max_iter = params["iterations"]; self.current_params = params
        self.segments_2d, self.depths_2d = LSystem.interpret_2d(self.lstring, params["angle"], params["step_length"])
        self.max_depth_2d = max(self.depths_2d) if self.depths_2d else 0
        self.segments_3d, self.depths_3d = LSystem.interpret_3d(self.lstring, params["angle"], params["step_length"])
        self.max_depth_3d = max(self.depths_3d) if self.depths_3d else 0
        self._pregenerate_growth_data(params); self._update_appearance(); self._reset_animation()

        preset = self.config_dock.preset_combo.currentText()
        if preset in LSystem.PRESETS and LSystem.PRESETS[preset].get("dim") == 3: self.tabs.setCurrentIndex(1)
        self.statusBar().showMessage(f"Generated {len(self.lstring):,} chars → 2D: {len(self.segments_2d):,}, 3D: {len(self.segments_3d):,} segs in {gen_time:.3f}s")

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
                    if len(current) > 5_000_000: break
        except Exception: pass

    def _update_appearance(self):
        ad = self.appearance_dock; scheme = ad.color_combo.currentText(); lw = ad.width_spin.value(); bg = ad.get_bg_color()
        var_w, d_alpha = ad.variable_width_cb.isChecked(), ad.depth_alpha_cb.isChecked()
        
        self.view_2d.color_scheme, self.view_2d.line_width, self.view_2d.bg_color = scheme, lw, bg
        self.view_2d.variable_width, self.view_2d.depth_alpha = var_w, d_alpha
        self.view_2d._cache_dirty = True; self.view_2d.set_data(self.segments_2d, self.depths_2d, self.max_depth_2d)

        self.view_3d.color_scheme, self.view_3d.line_width = scheme, lw
        self.view_3d.variable_width, self.view_3d.depth_alpha = var_w, d_alpha
        self.view_3d.show_axes, self.view_3d.show_grid = ad.show_axes_cb.isChecked(), ad.show_axes_cb.isChecked()
        self.view_3d.auto_rotate = ad.auto_rotate_cb.isChecked()
        self.view_3d.bg_color = (bg.redF(), bg.greenF(), bg.blueF(), 1.0)
        self.view_3d._display_list_dirty = True
        if HAS_OPENGL: self.view_3d.makeCurrent(); glClearColor(*self.view_3d.bg_color)
        self.view_3d.set_data(self.segments_3d, self.depths_3d, self.max_depth_3d)

    def _open_export_dialog(self):
        dlg = ExportDialog(self)
        if dlg.exec() == QDialog.Accepted:
            fmt = dlg.type_combo.currentText()
            if "SVG" in fmt: self._export_svg()
            elif "Video" in fmt or "GIF" in fmt: self._export_video_setup(fmt, dlg.fps_spin.value(), dlg.quality_spin.value())
            else: self._export_image(fmt, dlg.width_spin.value(), dlg.height_spin.value())

    def _export_image(self, fmt, w, h):
        ext = ".png" if "PNG" in fmt else ".jpg" if "JPEG" in fmt else ".bmp"
        path, _ = QFileDialog.getSaveFileName(self, "Export Image", f"lsystem{ext}", f"{fmt} (*{ext})")
        if path:
            if self.tabs.currentIndex() == 0: self.view_2d.render_to_image(w, h).save(path)
            else:
                if HAS_OPENGL: self.view_3d.grabFramebuffer().save(path)
                else: self.view_3d.grab().save(path)
            self.statusBar().showMessage(f"Exported to {path}")

    def _export_svg(self):
        if not HAS_SVG: QMessageBox.warning(self, "Error", "SVG requires QtSvg."); return
        path, _ = QFileDialog.getSaveFileName(self, "Export SVG", "lsystem.svg", "SVG (*.svg)")
        if not path or not self.segments_2d: return
        xs = [s[0][0] for s in self.segments_2d] + [s[1][0] for s in self.segments_2d]
        ys = [s[0][1] for s in self.segments_2d] + [s[1][1] for s in self.segments_2d]
        min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
        w, h = (max_x - min_x or 1.0) + 40, (max_y - min_y or 1.0) + 40
        gen = QSvgGenerator(); gen.setFileName(path); gen.setSize(int(w), int(h)); gen.setViewBox(f"-20 -20 {w:.0f} {h:.0f}")
        p = QPainter(gen); p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(int(-20), int(-20), int(w), int(h), self.appearance_dock.get_bg_color())
        for i, ((x1,y1),(x2,y2)) in enumerate(self.segments_2d):
            d = self.depths_2d[i]; c = get_segment_color(i, len(self.segments_2d), d, self.max_depth_2d, self.appearance_dock.color_combo.currentText())
            c.setAlpha(get_depth_alpha(d, self.max_depth_2d, self.appearance_dock.depth_alpha_cb.isChecked()))
            p.setPen(QPen(c, get_depth_width_factor(d, self.max_depth_2d, self.appearance_dock.width_spin.value(), self.appearance_dock.variable_width_cb.isChecked()), cap=Qt.RoundCap))
            p.drawLine(int(x1-min_x+20), int(max_y-y1+20), int(x2-min_x+20), int(max_y-y2+20))
        p.end(); self.statusBar().showMessage(f"SVG Exported to {path}")

    def _export_video_setup(self, fmt, fps, crf):
        if not HAS_IMAGEIO: QMessageBox.warning(self, "Error", "Requires imageio."); return
        if fmt == "MP4 Video":
            self.timeline_dock.record_mp4_cb.setChecked(True)
            path, _ = QFileDialog.getSaveFileName(self, "Save MP4", "lsystem.mp4", "MP4 (*.mp4)")
            if not path: return
            try: self.video_writer = imageio.get_writer(path, fps=fps, codec='libx264', output_params=['-pix_fmt', 'yuv420p', '-crf', str(crf)]); self.video_path = path
            except Exception as e: QMessageBox.critical(self, "Error", str(e)); return
        else:
            self.timeline_dock.record_gif_cb.setChecked(True)
            path, _ = QFileDialog.getSaveFileName(self, "Save GIF", "lsystem.gif", "GIF (*.gif)")
            if not path: return
            try: self.gif_writer = imageio.get_writer(path, mode='I', duration=int(1000/fps)); self.gif_path = path
            except Exception as e: QMessageBox.critical(self, "Error", str(e)); return
        
        self._reset_animation(); self.timeline_dock.play_btn.setChecked(True)

    def _qimage_to_numpy(self, qimage):
        qimage = qimage.convertToFormat(QImage.Format_RGB888); w, h = qimage.width() - qimage.width()%2, qimage.height() - qimage.height()%2
        if w==0 or h==0: return None
        qimage = qimage.copy(0,0,w,h); ptr = qimage.bits(); ptr.setsize(h*w*3)
        return np.ascontiguousarray(np.frombuffer(ptr, dtype=np.uint8).reshape((h,w,3)))

    def _capture_video_frame(self):
        if self.video_writer is None and self.gif_writer is None: return
        try:
            qimg = self.view_2d.grab().toImage() if self.tabs.currentIndex() == 0 else (self.view_3d.grabFramebuffer() if HAS_OPENGL else self.view_3d.grab().toImage())
            frame = self._qimage_to_numpy(qimg)
            if frame is not None:
                if self.video_writer: self.video_writer.append_data(frame)
                if self.gif_writer: self.gif_writer.append_data(frame)
        except Exception as e: print(f"Frame error: {e}")

    def _stop_recording(self):
        if self.video_writer:
            try: self.video_writer.close(); self.statusBar().showMessage(f"Saved MP4: {self.video_path}")
            except: pass; self.video_writer = None
        if self.gif_writer:
            try: self.gif_writer.close(); self.statusBar().showMessage(f"Saved GIF: {self.gif_path}")
            except: pass; self.gif_writer = None
        self.timeline_dock.recording_label.setText("")

    def _toggle_animation(self, playing):
        if playing:
            self.timeline_dock.play_btn.setText("⏸ Pause")
            if self.video_writer or self.gif_writer: self.timeline_dock.recording_label.setText("⏺ REC")
            self.anim_timer.start(max(5, 200 - self.timeline_dock.speed_slider.value() * 2))
        else:
            self.anim_timer.stop(); self.timeline_dock.play_btn.setText("▶ Play")
            if self.video_writer or self.gif_writer: self._stop_recording()

    def _update_anim_speed(self, val):
        if self.anim_timer.isActive(): self.anim_timer.setInterval(max(5, 200 - val * 2))

    def _reset_animation(self):
        self.anim_timer.stop(); self.timeline_dock.play_btn.setChecked(False); self.timeline_dock.play_btn.setText("▶ Play")
        self.anim_visible, self.anim_growth_iter = 0, 0
        self.view_2d.visible_count, self.view_3d.visible_count = -1, -1
        self.view_3d._display_list_dirty = True
        self.timeline_dock.progress_bar.setValue(0); self.timeline_dock.progress_bar.setFormat("0%")
        if self.video_writer or self.gif_writer: self._stop_recording()
        self.view_2d.set_data(self.segments_2d, self.depths_2d, self.max_depth_2d)
        self.view_3d.set_data(self.segments_3d, self.depths_3d, self.max_depth_3d)
        self.view_2d.auto_fit = True; self.view_2d._cache_dirty = True; self.view_2d.update(); self.view_3d.update()

    def _anim_tick(self):
        anim_type = self.timeline_dock.anim_type_combo.currentText()
        if anim_type == "Progressive Draw":
            max_segs = max(len(self.segments_2d), len(self.segments_3d), 1)
            speed = max(1, self.timeline_dock.speed_slider.value() * max_segs // 500)
            self.anim_visible = min(self.anim_visible + speed, max_segs)
            self.view_2d.visible_count, self.view_3d.visible_count = self.anim_visible, self.anim_visible
            self.view_3d._display_list_dirty = True; self.view_2d._cache_dirty = True
            pct = int(self.anim_visible / max_segs * 100)
            self.timeline_dock.progress_bar.setValue(pct); self.timeline_dock.progress_bar.setFormat(f"{pct}%")
            if self.timeline_dock.autofit_cb.isChecked(): self.view_2d.auto_fit = True
            if self.anim_visible >= max_segs: self.timeline_dock.play_btn.setChecked(False)
        elif anim_type == "Growth (Iterations)":
            self.anim_growth_iter += 1
            if self.anim_growth_iter > self.current_max_iter: self.anim_growth_iter = self.current_max_iter
            if self.anim_growth_iter in self._growth_cache:
                d = self._growth_cache[self.anim_growth_iter]
                self.view_2d.set_data(d[0], d[1], d[2])
                self.view_3d.set_data(d[3], d[4], d[5])
            if self.timeline_dock.autofit_cb.isChecked(): self.view_2d.auto_fit = True; self.view_2d._cache_dirty = True
            pct = int(self.anim_growth_iter / max(self.current_max_iter, 1) * 100)
            self.timeline_dock.progress_bar.setValue(pct); self.timeline_dock.progress_bar.setFormat(f"Iter {self.anim_growth_iter} ({pct}%)")
            if self.anim_growth_iter >= self.current_max_iter: self.timeline_dock.play_btn.setChecked(False)
        QApplication.processEvents(); self._capture_video_frame()

    def _show_help(self):
        QMessageBox.information(self, "Help", "<h3>Symbols</h3>F,G,L: Draw forward<br>f: Move forward<br>+,-: Turn left/right<br>|: 180°<br>[: Push ]: Pop<br>&,^: Pitch up/down<br>/,\\: Roll left/right")

    def closeEvent(self, event):
        self.view_3d.cleanup(); self._stop_recording(); event.accept()


def main():
    app = QApplication(sys.argv); app.setApplicationName("L-System Studio")
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(30, 30, 46)); palette.setColor(QPalette.WindowText, QColor(205, 214, 244))
    palette.setColor(QPalette.Base, QColor(49, 50, 68)); palette.setColor(QPalette.Text, QColor(205, 214, 244))
    palette.setColor(QPalette.Button, QColor(69, 71, 90)); palette.setColor(QPalette.ButtonText, QColor(205, 214, 244))
    palette.setColor(QPalette.Highlight, QColor(137, 180, 250)); app.setPalette(palette)
    window = MainWindow(); window.show()
    window.config_dock.preset_combo.setCurrentIndex(1); QTimer.singleShot(100, window._generate)
    sys.exit(app.exec())

if __name__ == "__main__":
    main()