"""
L-System string generation and 2D/3D interpretation engine.
"""

import math
import random
import numpy as np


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
            if not line or line.startswith("#"):
                continue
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
    def interpret_2d(lstring, angle, step=1.0):
        segments, depths = [], []
        x, y, heading, depth = 0.0, 0.0, 90.0, 0
        stack = []
        for ch in lstring:
            if ch in ("F", "G", "L"):
                rad = math.radians(heading)
                nx, ny = x + step * math.cos(rad), y + step * math.sin(rad)
                segments.append(((x, y), (nx, ny)))
                depths.append(depth)
                x, y = nx, ny
            elif ch == "f":
                rad = math.radians(heading)
                x += step * math.cos(rad)
                y += step * math.sin(rad)
            elif ch == "+":
                heading += angle
            elif ch == "-":
                heading -= angle
            elif ch == "|":
                heading += 180
            elif ch == "[":
                stack.append((x, y, heading, depth))
                depth += 1
            elif ch == "]":
                if stack:
                    x, y, heading, depth = stack.pop()
        return segments, depths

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