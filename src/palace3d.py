"""Richly textured & shaded 3D First-Person Palace Renderer for 'काका मला वाचवा'."""
import math
from dataclasses import dataclass
from typing import List, Tuple
import cv2
import numpy as np


@dataclass
class FPCamera:
    x: float = 0.0
    y: float = 1.65
    z: float = 0.0
    yaw: float = 0.0
    pitch: float = 0.0
    focal: float = 950.0


@dataclass
class Quad3D:
    pts: Tuple[Tuple[float, float, float], ...]
    color: Tuple[int, int, int]
    fog: bool = True
    glow: bool = False


def _rot_cam(p: Tuple[float, float, float], cam: FPCamera) -> Tuple[float, float, float]:
    dx, dy, dz = p[0] - cam.x, p[1] - cam.y, p[2] - cam.z
    cy, sy = math.cos(-cam.yaw), math.sin(-cam.yaw)
    x1 = dx * cy - dz * sy
    z1 = dx * sy + dz * cy
    cp, sp = math.cos(-cam.pitch), math.sin(-cam.pitch)
    y2 = dy * cp - z1 * sp
    z2 = dy * sp + z1 * cp
    return (x1, y2, z2)


def _clip_near(poly: List[Tuple[float, float, float]], z_near: float = 0.25):
    if not poly:
        return []
    out = []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        da, db = a[2] - z_near, b[2] - z_near
        if da >= 0:
            out.append(a)
            if db < 0:
                t = da / (da - db)
                out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]), z_near))
        elif db >= 0:
            t = da / (da - db)
            out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]), z_near))
    return out


class Palace3D:
    def __init__(self, w: int = 1080, h: int = 1920):
        self.w = w
        self.h = h
        self.static_quads: List[Quad3D] = []
        # Precompute subtle stone-grain texture overlay
        rng = np.random.default_rng(77)
        self.grain = rng.normal(0.0, 7.0, (h // 2, w // 2, 1)).astype(np.float32)
        self.grain = cv2.resize(self.grain, (w, h), interpolation=cv2.INTER_NEAREST)[:, :, None]
        self._build_palace()

    def _add_box(self, x0, y0, z0, x1, y1, z1, col_front, col_side, col_top=None):
        self.static_quads.append(Quad3D(((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)), col_front))
        self.static_quads.append(Quad3D(((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)), col_front))
        self.static_quads.append(Quad3D(((x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)), col_side))
        self.static_quads.append(Quad3D(((x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0)), col_side))
        if col_top:
            self.static_quads.append(Quad3D(((x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)), col_top))

    def _add_person(self, quads: List[Quad3D], x: float, y: float, z: float,
                    robe_col, skin_col, turban_col, stride: float = 0.0, arm_raise: float = 0.0, scale: float = 1.0):
        """Articulated 3D character mesh (legs, torso, arms, head, turban)."""
        s = scale
        # Legs
        l_off = 0.25 * math.sin(stride) * s
        quads.append(Quad3D(((x - 0.16*s, y, z + l_off), (x - 0.03*s, y, z + l_off),
                             (x - 0.03*s, y + 0.75*s, z), (x - 0.16*s, y + 0.75*s, z)), robe_col))
        quads.append(Quad3D(((x + 0.03*s, y, z - l_off), (x + 0.16*s, y, z - l_off),
                             (x + 0.16*s, y + 0.75*s, z), (x + 0.03*s, y + 0.75*s, z)), robe_col))
        # Torso (angarkha)
        quads.append(Quad3D(((x - 0.24*s, y + 0.72*s, z), (x + 0.24*s, y + 0.72*s, z),
                             (x + 0.20*s, y + 1.42*s, z), (x - 0.20*s, y + 1.42*s, z)), robe_col))
        # Arms
        ay = 1.35*s + arm_raise * 0.45*s
        quads.append(Quad3D(((x - 0.34*s, y + 0.95*s, z), (x - 0.22*s, y + 0.95*s, z),
                             (x - 0.20*s, y + 1.38*s, z), (x - 0.30*s, y + 1.38*s, z)), robe_col))
        quads.append(Quad3D(((x + 0.22*s, y + 0.95*s, z), (x + 0.36*s, y + ay, z - 0.15*s),
                             (x + 0.30*s, y + ay + 0.10*s, z - 0.15*s), (x + 0.20*s, y + 1.38*s, z)), robe_col))
        # Head & Turban
        quads.append(Quad3D(((x - 0.11*s, y + 1.42*s, z), (x + 0.11*s, y + 1.42*s, z),
                             (x + 0.11*s, y + 1.66*s, z), (x - 0.11*s, y + 1.66*s, z)), skin_col))
        quads.append(Quad3D(((x - 0.15*s, y + 1.62*s, z), (x + 0.15*s, y + 1.62*s, z),
                             (x + 0.13*s, y + 1.82*s, z), (x - 0.13*s, y + 1.82*s, z)), turban_col))

    def _build_palace(self):
        # Checkered stone floor
        for z in range(-2, 96, 2):
            for x in range(-6, 6, 2):
                c = (44, 40, 46) if ((x // 2 + z // 2) % 2 == 0) else (32, 29, 35)
                self.static_quads.append(Quad3D(((x, 0.0, z), (x + 2, 0.0, z), (x + 2, 0.0, z + 2), (x, 0.0, z + 2)), c))

        # 1. Entrance Gate (Dilli Darwaza, z = 7..10)
        self._add_box(-5.5, 0.0, 7.0, -2.0, 6.2, 10.0, (62, 52, 54), (44, 38, 42))
        self._add_box(2.0, 0.0, 7.0, 5.5, 6.2, 10.0, (62, 52, 54), (44, 38, 42))
        self._add_box(-2.2, 4.0, 7.0, 2.2, 6.2, 10.0, (70, 58, 56), (48, 40, 44))
        # Wooden studded gate doors (ajar)
        self._add_box(-2.0, 0.0, 7.2, -1.1, 3.9, 7.5, (76, 44, 28), (52, 30, 20))
        self._add_box(1.1, 0.0, 7.2, 2.0, 3.9, 7.5, (76, 44, 28), (52, 30, 20))

        # 2. Royal Chamber & Desk (z = 16..26)
        for z in (16, 20, 24):
            self._add_box(-4.2, 0.0, z, -3.4, 5.0, z + 0.8, (64, 52, 48), (46, 38, 38))
            self._add_box(3.4, 0.0, z, 4.2, 5.0, z + 0.8, (64, 52, 48), (46, 38, 38))
        # Royal desk + parchment scroll + inkpot
        self._add_box(-1.3, 0.0, 20.5, 1.3, 0.9, 22.0, (74, 46, 32), (54, 32, 22), (92, 58, 40))
        self.static_quads.append(Quad3D(((-0.5, 0.92, 20.8), (0.5, 0.92, 20.8), (0.5, 0.92, 21.6), (-0.5, 0.92, 21.6)), (236, 226, 202)))
        # Raghunathrao behind desk
        self._add_person(self.static_quads, 0.0, 0.0, 22.4, (132, 36, 32), (195, 160, 132), (216, 170, 78))

        # 3. Long Arched Corridor (z = 28..56)
        for z in range(28, 56, 4):
            self._add_box(-3.2, 0.0, z, -2.5, 4.8, z + 0.7, (58, 48, 48), (40, 34, 36))
            self._add_box(2.5, 0.0, z, 3.2, 4.8, z + 0.7, (58, 48, 48), (40, 34, 36))
            self._add_box(-2.6, 3.8, z, 2.6, 4.8, z + 0.7, (48, 38, 42), (34, 28, 32))

        # 4. Courtyard & Riverbank (z = 58..74)
        self._add_box(-6.0, 0.0, 62.0, -2.5, 4.5, 64.0, (48, 44, 52), (34, 32, 40))
        self._add_box(2.5, 0.0, 62.0, 6.0, 4.5, 64.0, (48, 44, 52), (34, 32, 40))

        # 5. Final Ruins & Doorway (z = 76..92)
        for z in range(76, 90, 4):
            self._add_box(-3.5, 0.0, z, -2.6, 4.6, z + 0.8, (40, 36, 42), (28, 26, 32))
            self._add_box(2.6, 0.0, z, 3.5, 4.6, z + 0.8, (40, 36, 42), (28, 26, 32))
        self.static_quads.append(Quad3D(((-1.3, 0.0, 90.0), (1.3, 0.0, 90.0), (1.3, 3.6, 90.0), (-1.3, 3.6, 90.0)), (208, 198, 178), glow=True))

    def _dynamic_quads(self, t: float) -> List[Quad3D]:
        dyn: List[Quad3D] = []

        # Full Moon in sky
        dyn.append(Quad3D(((-2.5, 9.5, 38.0), (2.5, 9.5, 38.0), (2.5, 14.5, 38.0), (-2.5, 14.5, 38.0)), (238, 232, 214), fog=False, glow=True))

        # Flickering torches along corridor
        for z in range(30, 54, 4):
            fl = 0.16 * math.sin(t * 14.0 + z)
            for sx in (-2.35, 2.35):
                dyn.append(Quad3D(((sx - 0.14, 2.1, z + 0.35), (sx + 0.14, 2.1, z + 0.35), (sx, 2.60 + fl, z + 0.35)), (242, 138, 42), fog=False, glow=True))

        # Assassins (Gardis) lunging at z = 28..31
        for ax, az in ((-0.9, 28.5), (0.8, 29.5), (0.0, 30.8)):
            self._add_person(dyn, ax, 0.0, az, (28, 24, 30), (160, 128, 108), (146, 31, 26),
                             stride=t * 6.0 + ax, arm_raise=0.8 + 0.2 * math.sin(t * 8.0))

        # Narayanrao running down the corridor (z = 33..49)
        nz = 33.0 + max(0.0, min(16.0, (t - 26.5) * 2.6))
        self._add_person(dyn, 0.15 * math.sin(t * 5.0), 0.0, nz, (233, 223, 200), (205, 172, 142), (186, 44, 38),
                         stride=t * 13.0, arm_raise=0.4, scale=0.92)

        # River waves & floating clay pot
        for z in (66.0, 68.0, 70.0):
            wx = 0.65 * math.sin(t * 2.5 + z)
            dyn.append(Quad3D(((-6.0 + wx, 0.05, z), (6.0 + wx, 0.05, z), (6.0 + wx, 0.05, z + 1.8), (-6.0 + wx, 0.05, z + 1.8)), (32, 58, 86)))
        pot_y = 0.16 + 0.08 * math.sin(t * 3.8)
        dyn.append(Quad3D(((-0.35, pot_y, 68.5), (0.35, pot_y, 68.5), (0.28, pot_y + 0.55, 68.5), (-0.28, pot_y + 0.55, 68.5)), (168, 92, 54)))

        # 1828 Fire
        for fx in (-2.0, -0.7, 0.7, 2.0):
            fh = 2.8 + 0.9 * abs(math.sin(t * 11.0 + fx * 2.0))
            dyn.append(Quad3D(((fx - 0.50, 0.0, 74.0), (fx + 0.50, 0.0, 74.0), (fx, fh, 74.0)), (236, 98, 32), fog=False, glow=True))

        # Shadowy figure in final doorway
        self._add_person(dyn, 0.0, 0.0, 89.2, (16, 14, 20), (16, 14, 20), (16, 14, 20))
        return dyn

    def render(self, cam: FPCamera, t: float) -> np.ndarray:
        img = np.zeros((self.h, self.w, 3), dtype=np.uint8)
        img[:, :] = (16, 18, 28)

        all_quads = self.static_quads + self._dynamic_quads(t)
        projected = []

        for q in all_quads:
            cam_pts = [_rot_cam(p, cam) for p in q.pts]
            clipped = _clip_near(cam_pts, 0.25)
            if len(clipped) < 3:
                continue
            avg_z = sum(p[2] for p in clipped) / len(clipped)
            if avg_z > 42.0:
                continue

            scr = []
            for px, py, pz in clipped:
                sx = int(round(self.w * 0.5 + (px / pz) * cam.focal))
                sy = int(round(self.h * 0.5 - (py / pz) * cam.focal))
                scr.append((sx, sy))

            xs = [p[0] for p in scr]
            ys = [p[1] for p in scr]
            if max(xs) < 0 or min(xs) >= self.w or max(ys) < 0 or min(ys) >= self.h:
                continue

            col = q.color
            if q.fog:
                fog_f = max(0.15, 1.0 - (avg_z / 42.0))
                col = (
                    int(col[0] * fog_f + 16 * (1 - fog_f)),
                    int(col[1] * fog_f + 18 * (1 - fog_f)),
                    int(col[2] * fog_f + 28 * (1 - fog_f)),
                )
            projected.append((avg_z, np.array(scr, dtype=np.int32), col))

        projected.sort(key=lambda item: item[0], reverse=True)
        for _, pts2d, col in projected:
            cv2.fillPoly(img, [pts2d], col)

        out = np.clip(img.astype(np.float32) + self.grain, 0.0, 255.0) / 255.0
        return out
