"""Texture-mapped 3D First-Person Palace Renderer using handcrafted paper-cutout art."""
import math
from dataclasses import dataclass
from typing import Dict, List, Tuple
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
class TexQuad3D:
    pts: Tuple[Tuple[float, float, float], Tuple[float, float, float],
               Tuple[float, float, float], Tuple[float, float, float]]  # TL, TR, BR, BL
    tex: np.ndarray  # uint8 RGB


def _rot_cam(p: Tuple[float, float, float], cam: FPCamera) -> Tuple[float, float, float]:
    dx, dy, dz = p[0] - cam.x, p[1] - cam.y, p[2] - cam.z
    cy, sy = math.cos(-cam.yaw), math.sin(-cam.yaw)
    x1 = dx * cy - dz * sy
    z1 = dx * sy + dz * cy
    cp, sp = math.cos(-cam.pitch), math.sin(-cam.pitch)
    y2 = dy * cp - z1 * sp
    z2 = dy * sp + z1 * cp
    return (x1, y2, z2)


def _load_tex(path: str, size=(540, 960)) -> np.ndarray:
    img = cv2.imread(path)
    if img is None:
        return np.full((size[1], size[0], 3), 40, dtype=np.uint8)
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    return cv2.resize(img, size, interpolation=cv2.INTER_AREA)


class Palace3D:
    def __init__(self, w: int = 1080, h: int = 1920):
        self.w = w
        self.h = h
        self.quads: List[TexQuad3D] = []
        self._build_palace()

    def _build_palace(self):
        t_hook = _load_tex("assets/img/paper_test_hook.png")
        t_gate = _load_tex("assets/img/paper_test_gate.png")
        t_let = _load_tex("assets/img/p04_letter.png")
        t_ass = _load_tex("assets/img/p05_assassins.png")
        t_run = _load_tex("assets/img/p06_running.png")
        t_crt = _load_tex("assets/img/p07_courtyard.png")
        t_riv = _load_tex("assets/img/p08_river.png")
        t_fire = _load_tex("assets/img/p09_fire.png")
        t_ruin = _load_tex("assets/img/p10_ruins.png")
        t_door = _load_tex("assets/img/p11_doorway.png")

        # Continuous 3D palace stations (TL, TR, BR, BL)
        stations = [
            (4.5,  t_hook),
            (11.0, t_gate),
            (19.5, t_let),
            (27.0, t_ass),
            (35.0, t_run),
            (49.5, t_hook),
            (58.0, t_crt),
            (66.5, t_riv),
            (72.0, t_fire),
            (79.0, t_ruin),
            (89.5, t_door),
        ]
        for z, tex in stations:
            self.quads.append(TexQuad3D((
                (-2.2, 4.6, z), (2.2, 4.6, z),
                (2.2, -0.4, z), (-2.2, -0.4, z)
            ), tex))

        # Side palace corridor walls (stone/arch texture)
        for z0 in range(0, 88, 6):
            z1 = z0 + 6.0
            self.quads.append(TexQuad3D(((-2.5, 4.6, z0), (-2.5, 4.6, z1), (-2.5, -0.4, z1), (-2.5, -0.4, z0)), t_run))
            self.quads.append(TexQuad3D(((2.5, 4.6, z1), (2.5, 4.6, z0), (2.5, -0.4, z0), (2.5, -0.4, z1)), t_run))

    def render(self, cam: FPCamera, t: float) -> np.ndarray:
        img = np.zeros((self.h, self.w, 3), dtype=np.uint8)
        img[:, :] = (16, 18, 26)

        projected = []
        for q in self.quads:
            cpts = [_rot_cam(p, cam) for p in q.pts]
            if any(p[2] <= 0.35 for p in cpts):
                continue
            avg_z = sum(p[2] for p in cpts) / 4.0
            if avg_z > 28.0:
                continue

            dst = np.array([
                [self.w * 0.5 + (p[0] / p[2]) * cam.focal,
                 self.h * 0.5 - (p[1] / p[2]) * cam.focal]
                for p in cpts
            ], dtype=np.float32)

            if dst[:, 0].max() < 0 or dst[:, 0].min() >= self.w or dst[:, 1].max() < 0 or dst[:, 1].min() >= self.h:
                continue
            projected.append((avg_z, dst, q.tex))

        projected.sort(key=lambda item: item[0], reverse=True)
        for avg_z, dst, tex in projected:
            th, tw = tex.shape[:2]
            src = np.array([[0, 0], [tw, 0], [tw, th], [0, th]], dtype=np.float32)
            M = cv2.getPerspectiveTransform(src, dst)
            warped = cv2.warpPerspective(tex, M, (self.w, self.h), flags=cv2.INTER_LINEAR,
                                         borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
            mask = np.zeros((self.h, self.w), dtype=np.uint8)
            cv2.fillConvexPoly(mask, dst.astype(np.int32), 255)
            m = mask > 0
            img[m] = warped[m]

        return img.astype(np.float32) / 255.0
