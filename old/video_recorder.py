"""
Offline video recorder for multi-minute MP4 / GIF export.
Renders frames without real-time playback for perfectly smooth output.
"""

import numpy as np
from PySide6.QtWidgets import QProgressDialog, QApplication
from PySide6.QtGui import QImage, QPainter, QPen
from PySide6.QtCore import Qt, QElapsedTimer

from color_utils import (
    get_segment_color, get_depth_width_factor, get_depth_alpha,
    EASING_FUNCTIONS,
)

try:
    import imageio
    HAS_IMAGEIO = True
except ImportError:
    HAS_IMAGEIO = False


# ── Utility ── #

def qimage_to_numpy(qimage):
    """Convert QImage → numpy RGB array (even dimensions)."""
    qimage = qimage.convertToFormat(QImage.Format_RGB888)
    w = qimage.width() - qimage.width() % 2
    h = qimage.height() - qimage.height() % 2
    if w == 0 or h == 0:
        return None
    qimage = qimage.copy(0, 0, w, h)
    ptr = qimage.bits()
    ptr.setsize(h * w * 3)
    return np.ascontiguousarray(np.frombuffer(ptr, dtype=np.uint8).reshape((h, w, 3)))


# ── Standalone 2D frame renderer (no widget required) ── #

def render_2d_frame(segments, depths, max_depth, visible_count,
                    width, height, color_scheme, line_width, bg_color,
                    variable_width=False, depth_alpha=False, fade_alpha=1.0):
    """
    Render a 2D L-System frame to a numpy RGB array.
    Uses full segment bounds for stable camera across all frames.
    """
    if width <= 0 or height <= 0:
        return None
    img = QImage(width, height, QImage.Format_ARGB32)
    if img.isNull():
        return None
    img.fill(bg_color)
    p = QPainter(img)
    try:
        p.setRenderHint(QPainter.Antialiasing, True)

        n = min(visible_count, len(segments)) if visible_count >= 0 else len(segments)
        if n > 0:
            all_xs = [s[0][0] for s in segments] + [s[1][0] for s in segments]
            all_ys = [s[0][1] for s in segments] + [s[1][1] for s in segments]
            min_x, max_x = min(all_xs), max(all_xs)
            min_y, max_y = min(all_ys), max(all_ys)
            dw = max_x - min_x or 1.0
            dh = max_y - min_y or 1.0
            pad = 50
            sx = (width - 2 * pad) / dw
            sy = (height - 2 * pad) / dh
            scale = min(sx, sy)
            off_x = width / 2 - (min_x + max_x) / 2 * scale
            off_y = height / 2 + (min_y + max_y) / 2 * scale

            total = max(len(segments), 1)
            for i in range(n):
                (x1, y1), (x2, y2) = segments[i]
                sx1 = x1 * scale + off_x
                sy1 = -y1 * scale + off_y
                sx2 = x2 * scale + off_x
                sy2 = -y2 * scale + off_y
                d = depths[i] if i < len(depths) else 0
                color = get_segment_color(i, total, d, max_depth, color_scheme)
                a = get_depth_alpha(d, max_depth, depth_alpha)
                if fade_alpha < 1.0:
                    a = int(a * fade_alpha)
                color.setAlpha(a)
                lw = get_depth_width_factor(d, max_depth, line_width, variable_width)
                # FIX: Pass Qt.RoundCap positionally
                p.setPen(QPen(color, lw, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(int(sx1), int(sy1), int(sx2), int(sy2))
    finally:
        p.end()
    return qimage_to_numpy(img)


# ── Video Recorder ── #

class VideoRecorder:
    """
    Offline video renderer for multi-minute L-System animations.
    """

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

        progress = QProgressDialog("Recording video…", "Cancel", 0, total_frames, self.parent)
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

    # ── Internal helpers ── #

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
                    f"Frame {frame_idx}/{total_frames}  •  ETA {mins}m {secs}s"
                )
        return False

    def _render_frame(self, params, t, fade_alpha=1.0):
        easing_name = params.get("easing", "Ease In/Out")
        easing_fn = EASING_FUNCTIONS.get(easing_name, EASING_FUNCTIONS["Ease In/Out"])
        et = easing_fn(t)

        anim_type = params.get("animation_type", "Progressive Draw")
        is_3d = params.get("is_3d", False)

        if "Growth" in anim_type and "Rotate" in anim_type:
            return self._render_growth_rotate(params, et, fade_alpha)
        elif anim_type == "Growth (Iterations)":
            return self._render_growth(params, et, fade_alpha)
        elif anim_type == "Rotate 3D":
            return self._render_rotate(params, et, fade_alpha)
        else:
            return self._render_progressive(params, et, fade_alpha)

    def _render_progressive(self, params, t, fade_alpha=1.0):
        is_3d = params.get("is_3d", False)
        segments = params["segments_3d"] if is_3d else params["segments_2d"]
        depths = params["depths_3d"] if is_3d else params["depths_2d"]
        max_depth = params["max_depth_3d"] if is_3d else params["max_depth_2d"]
        total_segs = len(segments)
        visible = max(1, int(t * total_segs))

        if is_3d:
            return self._grab_3d_frame(params, visible, t)
        else:
            return render_2d_frame(
                segments, depths, max_depth, visible,
                params["width"], params["height"],
                params["color_scheme"], params["line_width"],
                params["bg_color_qcolor"],
                params.get("variable_width", False),
                params.get("depth_alpha", False),
                fade_alpha,
            )

    def _render_growth(self, params, t, fade_alpha=1.0):
        growth_cache = params.get("growth_cache", {})
        max_iter = params.get("max_iterations", 0)
        is_3d = params.get("is_3d", False)

        current_iter = min(int(t * max_iter), max_iter)
        if current_iter not in growth_cache:
            return None
        seg2d, dep2d, md2, seg3d, dep3d, md3 = growth_cache[current_iter]

        if is_3d:
            view_3d = params.get("view_3d")
            if view_3d is None:
                return None
            view_3d.set_data(seg3d, dep3d, md3)
            view_3d.update()
            QApplication.processEvents()
            return self._grab_3d_raw(params)
        else:
            return render_2d_frame(
                seg2d, dep2d, md2, -1,
                params["width"], params["height"],
                params["color_scheme"], params["line_width"],
                params["bg_color_qcolor"],
                params.get("variable_width", False),
                params.get("depth_alpha", False),
                fade_alpha,
            )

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
                _, _, _, seg3d, dep3d, md3 = growth_cache[current_iter]
                view_3d.set_data(seg3d, dep3d, md3)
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