"""Renders the dithered banner and the About picture. Needs numpy and Pillow.

  python3 scripts/art.py

Both scenes are ray-marched signed distance fields, reduced to one bit per pixel
against a fixed blue-noise mask so the dots stay put while the shapes move.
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


def box(p, size, r=0.0):
    q = np.abs(p) - (np.array(size) - r)
    return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - r


def browser(p):
    return box(p, (1.95, 1.4, 0.16), 0.1)


def paint_browser(p, lit):
    """A title bar with three buttons, then a page: heading, text, and a button."""
    x, y, face = p[:, 0], p[:, 1], p[:, 2] > 0.13
    ink = np.abs(y - 0.92) < 0.035
    for i in range(3):
        ink |= np.hypot(x + 1.6 - i * 0.28, y - 1.14) < 0.085
    for cy, x0, x1, half in ((0.52, -1.6, 0.1, 0.12), (0.12, -1.6, -0.2, 0.045), (-0.12, -1.6, 0.0, 0.045), (-0.36, -1.6, -0.5, 0.045), (-0.86, -1.6, -0.7, 0.15)):
        ink |= (np.abs(y - cy) < half) & (x > x0) & (x < x1)
    ink |= (np.abs(x - 1.0) < 0.6) & (np.abs(y + 0.2) < 0.8) & ((np.abs(x - 1.0) > 0.53) | (np.abs(y + 0.2) > 0.73) | (np.abs(y + 0.2 - (x - 1.0) * 0.6) < 0.05))
    return np.where(face, np.where(ink, 1.05, 0.0), lit)


def chip(p):
    """Lies in the xy plane with legs on all four sides."""
    q = np.abs(p[..., :2])
    side, along = q.max(-1), q.min(-1)
    pitch = 0.36
    a = np.abs(along % pitch - pitch / 2)
    leg = np.maximum.reduce([a - 0.075, np.abs(side - 1.5) - 0.32, np.abs(p[..., 2] + 0.05) - 0.05, along - 1.08])
    return np.minimum(box(p, (1.3, 1.3, 0.2), 0.06), np.minimum(leg * 0.8, box(p - np.array([0, 0, 0.2]), (0.68, 0.68, 0.12), 0.04)))


def paint_chip(p, lit):
    q = np.abs(p[:, :2]).max(1)
    top = (p[:, 2] > 0.17) & (q < 1.24) & (q > 0.74)
    trace = np.abs(np.abs(p[:, :2]).min(1) % 0.36 - 0.18) < 0.035
    die = (p[:, 2] > 0.29) & (q < 0.62)
    glyph = die & (((np.abs(p[:, 0]) + np.abs(p[:, 1]) - 0.38) < 0) & ((np.abs(p[:, 0]) + np.abs(p[:, 1])) > 0.24))
    return np.where(glyph, 0.0, np.where(top, np.where(trace, 1.0, 0.12), lit))


def database(p):
    r, y = np.hypot(p[..., 0], p[..., 2]), p[..., 1]
    disks = [np.maximum(r - 1.3, np.abs(y - c) - 0.36) for c in (-0.95, 0, 0.95)]
    return np.minimum.reduce(disks + [np.maximum(r - 1.1, np.abs(y) - 1.2)])


def paint_database(p, lit):
    lamp = np.zeros(len(p), bool)
    ang = np.arctan2(p[:, 0], p[:, 2])
    for c in (-0.95, 0, 0.95):
        lamp |= (np.abs(p[:, 1] - c) < 0.08) & (np.abs(np.abs(ang + 0.25) - 0.14) < 0.07)
    side = np.hypot(p[:, 0], p[:, 2]) > 1.27
    return np.where(lamp & side, 1.05, lit)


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


W, H = 460, 150
WIRE_Y = 84


def banner_frame(i):
    a = 2 * np.pi * i / FRAMES
    sway = 0.16 * np.sin(a)
    parts = [
        (browser, paint_browser, -4.75, 0.10 * np.sin(a), rot("x", 0.22).T @ rot("y", 0.5 + sway).T, 31),
        (chip, paint_chip, 0.0, 0.10 * np.sin(a + 2.1), rot("x", -0.85) @ rot("z", 0.785 + 0.5 * sway), 31),
        (database, paint_database, 4.75, 0.10 * np.sin(a + 4.2), rot("x", 0.42) @ rot("y", sway), 31),
    ]
    tone, mask = np.zeros((H, W)), np.zeros((H, W), bool)
    for sdf, paint, cx, cy, m, scale in parts:
        t, k = march(lambda p: sdf((p - np.array([cx, cy, 0])) @ m), W, H, scale, (0, 0.0), paint=lambda q, lit: paint((q - np.array([cx, cy, 0])) @ m, lit))
        tone, mask = np.where(k, t, tone), mask | k
    # Packets travel left to right, only where nothing covers the wire.
    wire = np.zeros((H, W), bool)
    for x in range(148, 316):
        phase = (x - i * 28 / FRAMES) % 28
        if x % 4 == 0:
            wire[WIRE_Y : WIRE_Y + 2, x : x + 2] = True
        if phase < 7:
            wire[WIRE_Y - 2 : WIRE_Y + 4, x] = True
    return tone, mask, wire & ~mask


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
        frames = list(pool.map(banner_frame, range(FRAMES)))
    win = window((W, H), (163, 8, 297, 142), "stack.exe")
    # The computer, seen from slightly above, with a prompt on its screen.
    cam = rot("y", 0.5).T @ rot("x", 0.32).T
    cw, ch = 220, 220
    tone, mask = march(lambda p: computer(p @ cam.T), cw, ch, 47, (0, -0.35), paint=lambda q, lit: paint_screen(q @ cam.T, lit))
    for theme in INK:
        seq = []
        for tone_s, mask_s, wire in frames:
            bits = dither(tone_s, mask_s, theme, noise) | wire | win
            seq.append(save(bits, theme, None))
        seq[0].save(OUT / f"stack-{theme}.gif", save_all=True, append_images=seq[1:], duration=90, loop=0, transparency=0, disposal=2, optimize=False)
        save(dither(tone, mask, theme, noise), theme, OUT / f"computer-{theme}.png")


if __name__ == "__main__":
    main()
