"""
Color schemes and rendering utilities for L-System visualization.
"""

import math
from PySide6.QtGui import QColor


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


# ── Easing functions for smooth animation ── #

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