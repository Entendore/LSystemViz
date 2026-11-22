"""
2D L-System rendering widget with pan, zoom, and caching.
"""

from PySide6.QtWidgets import QWidget, QSizePolicy
from PySide6.QtCore import Qt
from PySide6.QtGui import (
    QPainter, QPen, QColor, QFont, QPainterPath, QImage, QPixmap,
)

from color_utils import get_segment_color, get_depth_width_factor, get_depth_alpha


class LSystem2DWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.segments, self.depths, self.max_depth = [], [], 0
        self.color_scheme = "Depth Gradient"
        self.bg_color = QColor(18, 18, 28)
        self.line_width = 1.5
        self.variable_width = False
        self.depth_alpha = False
        self.scale, self.offset_x, self.offset_y = 1.0, 0.0, 0.0
        self.auto_fit = True
        self._last_pos = None
        self.visible_count = -1
        self._full_bounds = None
        self._pixmap_cache = None
        self._cache_dirty = True
        self.setMinimumSize(300, 300)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setFocusPolicy(Qt.StrongFocus)

    # ── Public API ── #

    def set_data(self, segments, depths, max_depth):
        self.segments, self.depths, self.max_depth = segments, depths, max_depth
        self.visible_count = -1
        self.auto_fit = True
        self._precompute_bounds()
        self._cache_dirty = True
        self.update()

    def clear(self):
        self.segments, self.depths, self.max_depth = [], [], 0
        self.visible_count = -1
        self._full_bounds = None
        self._pixmap_cache = None
        self._cache_dirty = True
        self.update()

    def render_to_image(self, width, height):
        """High-res offscreen render — used for image export and video frames."""
        if width <= 0 or height <= 0:
            return QImage()
        img = QImage(width, height, QImage.Format_ARGB32)
        if img.isNull():
            return QImage()
        img.fill(self.bg_color)
        p = QPainter(img)
        try:
            p.setRenderHint(QPainter.Antialiasing, True)
            self._compute_transform(width, height)
            self._draw_segments(p, width, height)
        finally:
            p.end()
        self.auto_fit = True
        self._cache_dirty = True
        return img

    def render_frame_to_image(self, width, height, visible_count):
        """Render a specific animation frame offscreen."""
        old_vc = self.visible_count
        old_af = self.auto_fit
        self.visible_count = visible_count
        self.auto_fit = True
        img = self.render_to_image(width, height)
        self.visible_count = old_vc
        self.auto_fit = old_af
        return img

    # ── Bounds ── #

    def _precompute_bounds(self):
        if not self.segments:
            self._full_bounds = None
            return
        xs = [s[0][0] for s in self.segments] + [s[1][0] for s in self.segments]
        ys = [s[0][1] for s in self.segments] + [s[1][1] for s in self.segments]
        if xs:
            self._full_bounds = (min(xs), max(xs), min(ys), max(ys))
        else:
            self._full_bounds = None

    def _compute_transform(self, w=None, h=None):
        if not self.segments:
            return
        width = w or self.width()
        height = h or self.height()
        if self._full_bounds:
            min_x, max_x, min_y, max_y = self._full_bounds
        else:
            n = len(self.segments) if self.visible_count < 0 else min(self.visible_count, len(self.segments))
            xs = [s[0][0] for s in self.segments[:n]] + [s[1][0] for s in self.segments[:n]]
            ys = [s[0][1] for s in self.segments[:n]] + [s[1][1] for s in self.segments[:n]]
            if not xs:
                return
            min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
        dw, dh = max_x - min_x or 1.0, max_y - min_y or 1.0
        pad = 50
        sx = (width - 2 * pad) / dw
        sy = (height - 2 * pad) / dh
        self.scale = min(sx, sy)
        self.offset_x = width / 2 - (min_x + max_x) / 2 * self.scale
        self.offset_y = height / 2 + (min_y + max_y) / 2 * self.scale
        self.auto_fit = False

    def _to_screen(self, x, y):
        return x * self.scale + self.offset_x, -y * self.scale + self.offset_y

    # ── Drawing ── #

    def _draw_segments(self, p, width, height):
        n = len(self.segments) if self.visible_count < 0 else min(self.visible_count, len(self.segments))
        total = max(n, 1)
        depth_based = {"Depth Gradient", "Forest", "Ice", "Sunset", "Earth Tones"}

        if self.color_scheme in depth_based and not self.depth_alpha and not self.variable_width:
            paths_by_depth = {}
            for i in range(n):
                d = self.depths[i] if i < len(self.depths) else 0
                if d not in paths_by_depth:
                    paths_by_depth[d] = QPainterPath()
                (x1, y1), (x2, y2) = self.segments[i]
                sx1, sy1 = self._to_screen(x1, y1)
                sx2, sy2 = self._to_screen(x2, y2)
                path = paths_by_depth[d]
                path.moveTo(sx1, sy1)
                path.lineTo(sx2, sy2)
            for d, path in paths_by_depth.items():
                color = get_segment_color(0, total, d, self.max_depth, self.color_scheme)
                # FIX: Pass Qt.RoundCap positionally
                p.setPen(QPen(color, self.line_width, Qt.SolidLine, Qt.RoundCap))
                p.drawPath(path)
        else:
            for i in range(n):
                (x1, y1), (x2, y2) = self.segments[i]
                sx1, sy1 = self._to_screen(x1, y1)
                sx2, sy2 = self._to_screen(x2, y2)
                d = self.depths[i] if i < len(self.depths) else 0
                color = get_segment_color(i, total, d, self.max_depth, self.color_scheme)
                color.setAlpha(get_depth_alpha(d, self.max_depth, self.depth_alpha))
                lw = get_depth_width_factor(d, self.max_depth, self.line_width, self.variable_width)
                # FIX: Pass Qt.RoundCap positionally
                p.setPen(QPen(color, lw, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(int(sx1), int(sy1), int(sx2), int(sy2))

    # ── Qt Events ── #

    def paintEvent(self, event):
        if self.width() <= 0 or self.height() <= 0:
            return

        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.Antialiasing, True)
            p.fillRect(self.rect(), self.bg_color)
            if not self.segments:
                p.setPen(QColor(120, 120, 140))
                p.setFont(QFont("Sans", 12))
                p.drawText(self.rect(), Qt.AlignCenter, "Generate an L-System to visualize")
                return

            if self.auto_fit:
                self._compute_transform()

            if self._cache_dirty or self._pixmap_cache is None or self._pixmap_cache.size() != self.size() * self.devicePixelRatio():
                sz = self.size() * self.devicePixelRatio()
                if sz.width() > 0 and sz.height() > 0:
                    self._pixmap_cache = QPixmap(sz)
                    self._pixmap_cache.setDevicePixelRatio(self.devicePixelRatio())
                    self._pixmap_cache.fill(self.bg_color)
                    
                    pp = QPainter(self._pixmap_cache)
                    try:
                        pp.setRenderHint(QPainter.Antialiasing, True)
                        self._draw_segments(pp, self.width(), self.height())
                        n = len(self.segments) if self.visible_count < 0 else min(self.visible_count, len(self.segments))
                        pp.setPen(QColor(160, 160, 180, 200))
                        pp.setFont(QFont("Sans", 9))
                        pp.drawText(10, self.height() - 10, f"Segments: {n:,}")
                    finally:
                        pp.end()
                    self._cache_dirty = False
                else:
                    self._pixmap_cache = None
                    
            if self._pixmap_cache is not None:
                p.drawPixmap(0, 0, self._pixmap_cache)
        finally:
            p.end()

    def mousePressEvent(self, event):
        self._last_pos = event.position()
        self.setFocus()

    def mouseMoveEvent(self, event):
        if not self._last_pos:
            return
        pos = event.position()
        dx = pos.x() - self._last_pos.x()
        dy = pos.y() - self._last_pos.y()
        if event.buttons() & Qt.LeftButton:
            self.auto_fit = False
            self.offset_x += dx
            self.offset_y += dy
            self._cache_dirty = True
        elif event.buttons() & Qt.RightButton:
            self.auto_fit = False
            self.scale *= 1.005 ** dx
            self._cache_dirty = True
        self._last_pos = pos
        self.update()

    def mouseReleaseEvent(self, event):
        self._last_pos = None

    def wheelEvent(self, event):
        self.auto_fit = False
        delta = event.angleDelta().y()
        factor = 1.15 if delta > 0 else 1.0 / 1.15
        pos = event.position()
        self.offset_x = pos.x() - (pos.x() - self.offset_x) * factor
        self.offset_y = pos.y() - (pos.y() - self.offset_y) * factor
        self.scale *= factor
        self._cache_dirty = True
        self.update()

    def resizeEvent(self, event):
        self._cache_dirty = True
        super().resizeEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_R:
            self.auto_fit = True
            self._cache_dirty = True
            self.update()
        elif event.key() in (Qt.Key_Plus, Qt.Key_Equal):
            self.auto_fit = False
            f = 1.2
            cx, cy = self.width() / 2, self.height() / 2
            self.offset_x = cx - (cx - self.offset_x) * f
            self.offset_y = cy - (cy - self.offset_y) * f
            self.scale *= f
            self._cache_dirty = True
            self.update()
        elif event.key() == Qt.Key_Minus:
            self.auto_fit = False
            f = 1 / 1.2
            cx, cy = self.width() / 2, self.height() / 2
            self.offset_x = cx - (cx - self.offset_x) * f
            self.offset_y = cy - (cy - self.offset_y) * f
            self.scale *= f
            self._cache_dirty = True
            self.update()
        else:
            super().keyPressEvent(event)