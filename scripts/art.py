"""Renders the dithered banner and the About picture. Needs numpy and Pillow.

  python3 scripts/art.py

Both scenes are ray-marched signed distance fields, reduced to one bit per pixel
against a fixed blue-noise mask so the dots stay put while the shuttle turns.
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).parent.parent / "assets"
INK = {"dark": (240, 243, 246), "light": (31, 35, 40)}
FRAMES, SCALE = 24, 3


def blue_noise(n=64, seed=3):
    """Rank pixels by repeatedly filling the emptiest spot (void and cluster)."""
    f = np.fft.fftfreq(n)
    kernel = np.exp(-(f[:, None] ** 2 + f[None] ** 2) * 2 * (np.pi * 1.6) ** 2)
    cell = np.fft.ifft2(kernel).real
    energy = np.random.default_rng(seed).random((n, n)) * 1e-6
    rank = np.zeros((n, n))
    for i in range(n * n):
        y, x = np.unravel_index(np.argmin(energy), energy.shape)
        rank[y, x] = i
        energy += np.roll(cell, (y, x), (0, 1))
        energy[y, x] = np.inf
    return (rank + 0.5) / (n * n)


def rot(axis, a):
    c, s = np.cos(a), np.sin(a)
    return np.array({"x": [[1, 0, 0], [0, c, -s], [0, s, c]], "y": [[c, 0, s], [0, 1, 0], [-s, 0, c]], "z": [[c, -s, 0], [s, c, 0], [0, 0, 1]]}[axis])


def capsule(p, a, b, r):
    a, b = np.array(a, float), np.array(b, float)
    h = np.clip(((p - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1)
    return np.linalg.norm(p - a - h[..., None] * (b - a), axis=-1) - r


def box(p, size, r=0.0):
    q = np.abs(p) - (np.array(size) - r)
    return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - r


def shuttle(p):
    """Axis along x: cork at the origin, sixteen feathers opening towards +x."""
    x, r = p[..., 0], np.hypot(p[..., 1], p[..., 2])
    cork = np.where(x < 0, np.linalg.norm(p, axis=-1) - 0.5, np.maximum(r - 0.5, x - 0.38))
    seg = 2 * np.pi / 16
    a = (np.arctan2(p[..., 2], p[..., 1]) + seg / 2) % seg - seg / 2
    out, t = r * np.cos(a) - (0.36 + 0.31 * x), r * np.sin(a)
    quill = np.maximum(np.hypot(out, t) - 0.035, np.maximum(0.3 - x, x - 3.0))
    half = np.clip(0.24 * np.sqrt(np.clip((3.25 - x) / 0.5, 0, 1)) * np.clip((x - 1.15) / 0.4, 0, 1), 0.001, 1)
    vane = np.maximum.reduce([np.abs(out + 0.35 * t) - 0.02, np.abs(t) - half, 1.2 - x, x - 3.25])
    rings = np.minimum.reduce([np.hypot(r - (0.36 + 0.31 * c), x - c) - 0.05 for c in (0.8, 1.15)])
    return np.minimum.reduce([cork, quill * 0.8, vane * 0.7, rings])


def racket(p):
    """Head centred on the origin in the xy plane, handle running towards -x."""
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    ax, ay = 2.1, 1.65
    k = np.sqrt((x / ax) ** 2 + (y / ay) ** 2) + 1e-6
    ring = (k - 1) * k / (np.sqrt((x / ax**2) ** 2 + (y / ay**2) ** 2) + 1e-6)
    frame = np.hypot(ring, z) - 0.12
    pitch = 0.3
    gx, gy = np.abs((x + pitch / 2) % pitch - pitch / 2), np.abs((y + pitch / 2) % pitch - pitch / 2)
    strings = np.maximum(np.minimum(np.hypot(gx, z), np.hypot(gy, z)) - 0.024, ring)
    shaft = capsule(p, (-2.1, 0, 0), (-5.2, 0, 0), 0.085)
    cone = capsule(p, (-5.0, 0, 0), (-5.5, 0, 0), 0.17)
    grip = capsule(p, (-5.6, 0, 0), (-9, 0, 0), 0.27 + 0.02 * np.sin(x * 14 + np.arctan2(z, y)))
    return np.minimum.reduce([frame, strings, shaft, cone, grip * 0.8])


def march(sdf, w, h, scale, centre, steps=90, depth=6.0, paint=None):
    """Orthographic render. Returns brightness in 0..1, zero where nothing is hit."""
    ys, xs = np.mgrid[0:h, 0:w]
    p = np.stack([(xs - w / 2) / scale + centre[0], -(ys - h / 2) / scale + centre[1], np.full(xs.shape, depth)], -1).reshape(-1, 3)
    live, hit = np.arange(len(p)), np.zeros(len(p), bool)
    for _ in range(steps):
        d = sdf(p[live])
        p[live, 2] -= np.maximum(d, 0.004) * 0.85
        hit[live[d < 0.012]] = True
        live = live[(d >= 0.012) & (p[live, 2] > -depth)]
        if not len(live):
            break
    q, e = p[hit], 0.01
    n = np.stack([sdf(q + o) - sdf(q - o) for o in np.eye(3) * e], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9
    key = np.array([-0.45, 0.75, 0.5]) / np.linalg.norm([-0.45, 0.75, 0.5])
    lit = 0.1 + 0.8 * np.clip(n @ key, 0, 1) + 0.25 * (1 - np.abs(n[:, 2])) ** 2
    out = np.zeros(w * h)
    lit = np.clip(lit, 0.06, 1)
    out[hit] = paint(q, lit) if paint else lit
    return out.reshape(h, w), hit.reshape(h, w)


def dither(tone, mask, theme, noise):
    h, w = tone.shape
    t = np.tile(noise, (h // 64 + 1, w // 64 + 1))[:h, :w]
    # On white paper ink means shadow, so the tones flip; a floor keeps lit faces visible.
    v = tone if theme == "dark" else np.where(mask, np.clip(1.08 - tone * 0.95, 0.14, 1), 0)
    return v > t


W, H = 460, 196
TOP, BOTTOM = 12, 170


def banner_frame(i):
    a = 2 * np.pi * i / FRAMES
    m = rot("z", 0.36) @ rot("y", 0.5) @ rot("x", a / 8)  # an eighth-turn is two feathers, so it loops
    bob = np.array([0.05 * np.cos(a), 0.10 * np.sin(a), 0])
    s = march(lambda p: shuttle((p - np.array([2.4, -0.1, 0]) - bob) @ m / 1.2) * 1.2, W, H, 32, (0, 0.05))
    return s


def racket_layer():
    m = rot("z", 0.30) @ rot("y", 0.45) @ rot("x", -0.5)
    return march(lambda p: racket((p - np.array([-2.45, 0.3, 0])) @ m), W, H, 32, (0, 0.05))


def window(size, box_, label):
    im = Image.new("1", size)
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = box_
    d.rectangle(box_, outline=1)
    d.rectangle((x0 + 1, y0 + 1, x1 - 1, y1 - 1), outline=1)
    d.line((x0, y0 + 13, x1, y0 + 13), fill=1)
    d.text((x0 + 6, y0 + 2), label, fill=1, font=ImageFont.load_default_imagefont())
    for k in range(3):
        bx = x1 - 11 - k * 10
        d.rectangle((bx, y0 + 4, bx + 6, y0 + 10), outline=1)
    return np.array(im)


def computer(p):
    body = box(p, (1.5, 1.25, 0.8), 0.14)
    back = box(p - np.array([0, -0.05, -1.0]), (1.15, 0.95, 0.6), 0.25)
    cut = box(p - np.array([0, 0.12, 0.85]), (1.24, 0.9, 0.2), 0.1)
    foot = box(p - np.array([0, -1.42, -0.1]), (0.8, 0.2, 0.6), 0.06)
    base = box(p - np.array([0, -1.86, 0.1]), (1.75, 0.27, 1.1), 0.08)
    slot = box(p - np.array([0.85, -1.8, 1.2]), (0.55, 0.035, 0.12))
    return np.minimum.reduce([np.maximum(body, -cut), back, foot, np.maximum(base, -slot)])


# Lines on the screen: row, indent, length, in screen units.
CODE = [(0, 0, 0.7), (1, 0.25, 1.2), (2, 0.25, 0.8), (3, 0.5, 1.1), (4, 0.25, 0.5), (5, 0, 0.3)]


def paint_screen(p, lit):
    x, y = p[:, 0], p[:, 1] - 0.12
    glass = (np.abs(x) < 1.15) & (np.abs(y) < 0.81) & (np.abs(p[:, 2] - 0.65) < 0.05)
    ink = np.zeros(len(p), bool)
    for row, indent, length in CODE:
        ink |= (np.abs(y - 0.58 + row * 0.23) < 0.045) & (x > -0.95 + indent) & (x < -0.95 + indent + length)
    return np.where(glass, np.where(ink, 1.05, 0.0), lit)


def save(bits, theme, path):
    a = np.kron(bits, np.ones((SCALE, SCALE), bool))
    im = Image.fromarray(np.where(a, 1, 0).astype("uint8"), "P")
    im.putpalette([0, 0, 0, *INK[theme]])
    if path:
        im.save(path, transparency=0, optimize=True)
    return im


def main():
    noise = blue_noise()
    with ProcessPoolExecutor(4) as pool:
        rk = pool.submit(racket_layer)
        frames = list(pool.map(banner_frame, range(FRAMES)))
        rk = rk.result()
    win = window((W, H), (166, 26, 300, 150), "rally.exe")
    # The computer, seen from slightly above, with a prompt on its screen.
    cam = rot("y", 0.5).T @ rot("x", 0.32).T
    cw, ch = 220, 220
    tone, mask = march(lambda p: computer(p @ cam.T), cw, ch, 47, (0, -0.35), paint=lambda q, lit: paint_screen(q @ cam.T, lit))
    for theme in INK:
        seq = []
        for tone_s, mask_s in frames:
            t = np.where(mask_s, tone_s, rk[0])
            bits = dither(t, mask_s | rk[1], theme, noise) | win
            bits = bits[TOP:BOTTOM]
            seq.append(save(bits, theme, None))
        seq[0].save(OUT / f"banner-{theme}.gif", save_all=True, append_images=seq[1:], duration=90, loop=0, transparency=0, disposal=2, optimize=False)
        save(dither(tone, mask, theme, noise), theme, OUT / f"computer-{theme}.png")


if __name__ == "__main__":
    main()
