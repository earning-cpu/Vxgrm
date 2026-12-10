"""Pure-code 3D First-Person Palace Renderer with 0-latency exact narration captions."""
import math
import os
import subprocess
import numpy as np
import imageio_ffmpeg

from src import design as D
from src import text_engine as T
from src.timeline import FPS, W, H, VIDEO_END, build_captions
from src.palace3d import Palace3D, FPCamera

_PALACE = None
_CAPS = None


def _init():
    global _PALACE, _CAPS
    if _PALACE is None:
        _PALACE = Palace3D(W, H)
    if _CAPS is None:
        _CAPS = build_captions()


# First-person eye keyframes: (t, x, y, z, yaw_deg, pitch_deg)
_FP_KFS = [
    (0.00,  0.0, 1.65,  0.0,   0.0,   2.0),   # Outside palace gate
    (3.95,  0.0, 1.65,  3.5,   0.0,   5.0),   # Looking up at Dilli Darwaza
    (12.45, 0.0, 1.65, 16.5,   0.0,  -4.0),   # Entering Royal Chamber
    (17.55, 0.0, 1.55, 19.3,   0.0, -24.0),   # Looking down at the scroll on desk
    (23.05, 0.0, 1.65, 25.0,  -8.0,   0.0),   # Turning toward corridor (assassins)
    (26.70, 0.0, 1.65, 30.0,   6.0,   0.0),   # Running down torchlit corridor
    (32.85, 0.0, 1.65, 48.0, -10.0,   4.0),   # Panic look ("Kaka mala vachwa")
    (35.10, 0.0, 1.65, 56.0,   0.0,   0.0),   # Stepping into courtyard
    (42.60, 0.0, 1.75, 64.5,   0.0, -18.0),   # Looking down at river & clay pot
    (44.90, 0.0, 1.65, 69.5,   0.0,  14.0),   # Looking up at 1828 fire
    (48.40, 0.0, 1.65, 76.0,   4.0,   2.0),   # Walking into moonlit ruins
    (56.60, 0.0, 1.65, 81.0,   0.0,   0.0),   # Approaching final lit doorway
    (66.20, 0.0, 1.65, 85.5,   0.0,   0.0),   # Inside doorway
]


def _fp_camera(t: float) -> FPCamera:
    i = 0
    while i < len(_FP_KFS) - 2 and t >= _FP_KFS[i + 1][0]:
        i += 1
    t0, x0, y0, z0, yaw0, p0 = _FP_KFS[i]
    t1, x1, y1, z1, yaw1, p1 = _FP_KFS[i + 1]
    u = max(0.0, min(1.0, (t - t0) / max(0.01, t1 - t0)))
    su = u * u * (3.0 - 2.0 * u)

    bob = 0.045 * math.sin(t * 7.5)
    return FPCamera(
        x=x0 + (x1 - x0) * su,
        y=y0 + (y1 - y0) * su + bob,
        z=z0 + (z1 - z0) * u,
        yaw=math.radians(yaw0 + (yaw1 - yaw0) * su),
        pitch=math.radians(p0 + (p1 - p0) * su),
        focal=950.0,
    )


def _draw_caption(img: np.ndarray, text: str) -> np.ndarray:
    size = 54
    max_w = 920
    tw = T.text_width(text, "dev_b", size)
    if tw > max_w:
        size = max(36, int(size * max_w / tw))
        tw = T.text_width(text, "dev_b", size)
    x = int((W - tw) * 0.5)
    y = int(H * 0.80)
    D.draw_text(
        img, text,
        font="dev_b", size=size,
        color=(248, 244, 234),
        x=x, y=y,
        stroke=7, stroke_color=(14, 12, 16),
    )
    return img


def render_frame(fi: int) -> np.ndarray:
    _init()
    t = fi / FPS
    cam = _fp_camera(t)
    img = _PALACE.render(cam, t)
    img = D.apply_vignette(img, strength=0.35, power=2.0)

    for cap in _CAPS:
        if cap.t0 <= t < cap.t1:
            img = _draw_caption(img, cap.text)
            break

    return np.clip(img, 0.0, 1.0)


def render(out_path: str, audio_path: str) -> None:
    _init()
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    n_frames = int(round(VIDEO_END * FPS))
    exe = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [
        exe, "-y", "-v", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS), "-i", "-",
        "-i", audio_path,
        "-c:v", "libx264", "-preset", "medium", "-crf", "21",
        "-maxrate", "11M", "-bufsize", "22M",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-movflags", "+faststart",
        "-shortest", out_path,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for fi in range(n_frames):
            frame = render_frame(fi)
            proc.stdin.write((frame * 255.0).astype(np.uint8).tobytes())
        proc.stdin.close()
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"ffmpeg exited with {rc}")
    finally:
        if proc.poll() is None:
            proc.kill()
