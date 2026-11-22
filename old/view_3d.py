"""
3D L-System rendering widget using OpenGL (with fallback).
"""

import numpy as np
from PySide6.QtWidgets import QWidget, QSizePolicy
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPainter, QColor, QFont

from color_utils import get_segment_color, get_depth_width_factor, get_depth_alpha

try:
    from PySide6.QtOpenGLWidgets import QOpenGLWidget
    from OpenGL.GL import *
    from OpenGL.GLU import *
    HAS_OPENGL = True
except ImportError:
    HAS_OPENGL = False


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