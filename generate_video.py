#!/usr/bin/env python3
"""Astral Age — pilot video generator.

Renders a 60-second vertical (1080x1920) 80s New Age space-magic fantasy
pilot entirely procedurally: nebula skies, chrome geometry, glowing sigils,
a hooded traveller, and a synthesized synth-pad soundtrack. No external
assets of any kind — every pixel and every sample is computed here.

Usage: python3 generate_video.py   (writes video.mp4 next to this file)
"""

import math
import os
import random
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- constants
W, H = 540, 960            # render resolution (upscaled to 1080x1920 by ffmpeg)
FPS = 24
DURATION = 60.0
SHOT_LEN = 7.5             # 8 shots x 7.5 s
N_SHOTS = 8
FRAMES_PER_SHOT = int(SHOT_LEN * FPS)

INK = (8, 6, 26)           # deep indigo sky base
VIOLET = (122, 63, 200)
MAGENTA = (232, 72, 170)
PINK = (255, 150, 205)
CYAN = (64, 224, 255)
TEAL = (32, 180, 190)
GOLD = (255, 205, 110)
SILVER = (205, 215, 235)
CHROME_DARK = (70, 80, 115)
CHROME_LIGHT = (235, 242, 255)

FONT_BIG = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_SMALL = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def clamp(v, lo=0, hi=255):
    return max(lo, min(hi, int(v)))


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def glow_layer(size):
    """A transparent RGBA layer to draw glowing shapes on."""
    return Image.new("RGBA", size, (0, 0, 0, 0))


def apply_glow(base, layer, blur=6):
    """Composite a glowing layer onto base: blurred halo + sharp core."""
    halo = layer.filter(ImageFilter.GaussianBlur(blur))
    base.alpha_composite(halo)
    base.alpha_composite(layer)
    return base


# ------------------------------------------------------------------ nebula
def make_nebula(seed, blobs=16):
    """A soft airbrushed nebula sky: layered gaussian colour clouds."""
    rng = random.Random(seed)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    img = np.zeros((H, W, 3), dtype=np.float32)
    img[:, :] = INK
    palette = [VIOLET, MAGENTA, (60, 40, 160), TEAL, (190, 60, 140), (40, 90, 200)]
    for _ in range(blobs):
        cx, cy = rng.uniform(0, W), rng.uniform(0, H * 0.75)
        sig = rng.uniform(70, 260)
        col = np.array(rng.choice(palette), dtype=np.float32)
        strength = rng.uniform(0.25, 0.85)
        g = np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * sig * sig))
        img += g[:, :, None] * col[None, None, :] * strength
    # darken toward the bottom so the floor reads as ground
    grad = np.linspace(0.0, 0.55, H, dtype=np.float32)[:, None, None]
    img *= (1.0 - grad * 0.6)
    # faint horizontal airbrush bands
    for _ in range(6):
        y0 = rng.uniform(0, H)
        band = np.exp(-((yy - y0) ** 2) / (2 * 18.0 ** 2))
        col = np.array(rng.choice([PINK, CYAN, VIOLET]), dtype=np.float32)
        img += band[:, :, None] * col[None, None, :] * 0.12
    # fine grain so gradients do not band
    img += np.random.RandomState(seed + 7).randn(H, W, 3).astype(np.float32) * 3.0
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB")


def make_stars(seed, count=260):
    """Star field with a few bright cross-flare stars."""
    rng = random.Random(seed)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(count):
        x, y = rng.uniform(0, W), rng.uniform(0, H * 0.8)
        r = rng.choice([1, 1, 1, 2, 2, 3])
        b = rng.randint(140, 255)
        col = (b, b, 255) if rng.random() < 0.7 else (255, b, b)
        d.ellipse([x - r, y - r, x + r, y + r], fill=col + (255,))
        if r >= 3 and rng.random() < 0.5:
            L = r * 4
            d.line([x - L, y, x + L, y], fill=col + (150,), width=1)
            d.line([x, y - L, x, y + L], fill=col + (150,), width=1)
    return layer


# ------------------------------------------------------------ chrome shapes
def chrome_gradient(size, top, mid, bottom):
    """Vertical chrome band gradient: bright-dark-bright like polished metal."""
    h = size[1]
    arr = np.zeros((h, size[0], 3), dtype=np.uint8)
    for y in range(h):
        t = y / max(1, h - 1)
        if t < 0.5:
            c = lerp(top, mid, t * 2)
        else:
            c = lerp(mid, bottom, (t - 0.5) * 2)
        arr[y, :, :] = c
    return Image.fromarray(arr, "RGB")


def chrome_polygon(base, points, glow=5):
    """Fill a polygon with a vertical chrome gradient + soft glow edge."""
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    x0, x1 = max(0, int(min(xs)) - 4), min(W, int(max(xs)) + 4)
    y0, y1 = max(0, int(min(ys)) - 4), min(H, int(max(ys)) + 4)
    if x1 <= x0 or y1 <= y0:
        return
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon(points, fill=255)
    grad = chrome_gradient((W, H), CHROME_LIGHT, CHROME_DARK, (150, 170, 210))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    layer.paste(grad, (0, 0), mask)
    edge = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ed = ImageDraw.Draw(edge)
    ed.line(points + [points[0]], fill=CYAN + (170,), width=3)
    apply_glow(base, layer, blur=2)
    apply_glow(base, edge, blur=glow)


def chrome_ring(base, cx, cy, rx, ry, width=7, color=CYAN, glow=9, alpha=235):
    """A glowing ellipse ring (planet ring / portal / orbit)."""
    layer = glow_layer((W, H))
    d = ImageDraw.Draw(layer)
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=color + (alpha,), width=width)
    apply_glow(base, layer, blur=glow)


def chrome_pyramid(base, cx, base_y, half_w, height):
    """A chrome pyramid with a glowing apex and a lit edge."""
    apex = (cx, base_y - height)
    left = (cx - half_w, base_y)
    right = (cx + half_w, base_y)
    chrome_polygon(base, [apex, left, (cx, base_y)], glow=4)
    # right face, darker, for depth
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon([apex, (cx, base_y), right], fill=255)
    dark = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dark.paste(Image.new("RGB", (W, H), (52, 58, 92)), (0, 0), mask)
    base.alpha_composite(dark)
    # apex spark
    spark = glow_layer((W, H))
    sd = ImageDraw.Draw(spark)
    sd.ellipse([apex[0] - 7, apex[1] - 7, apex[0] + 7, apex[1] + 7],
               fill=GOLD + (255,))
    apply_glow(base, spark, blur=10)


def crystal(base, cx, cy, s, tilt=0.0, color=None):
    """A floating faceted crystal shard."""
    color = color or (170, 230, 255)
    pts = [
        (cx, cy - s),
        (cx + s * 0.45, cy - s * 0.1),
        (cx + s * 0.3, cy + s * 0.75),
        (cx - s * 0.3, cy + s * 0.75),
        (cx - s * 0.45, cy - s * 0.1),
    ]
    if tilt:
        pts = [(cx + (x - cx) * math.cos(tilt) - (y - cy) * math.sin(tilt),
                cy + (x - cx) * math.sin(tilt) + (y - cy) * math.cos(tilt))
               for x, y in pts]
    chrome_polygon(base, pts, glow=6)
    # inner facet line
    layer = glow_layer((W, H))
    d = ImageDraw.Draw(layer)
    d.line([pts[0], pts[2]], fill=(255, 255, 255, 160), width=2)
    d.line([pts[0], pts[3]], fill=(255, 255, 255, 120), width=2)
    base.alpha_composite(layer)

# ------------------------------------------------------------------- sigil
def make_sigil(size, seed, color=GOLD, inner_color=CYAN):
    """A glowing circular sigil: rings, spokes, rune ticks, small triangles."""
    rng = random.Random(seed)
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    c = size // 2
    r_out = size // 2 - 6
    d.ellipse([c - r_out, c - r_out, c + r_out, c + r_out],
              outline=color + (255,), width=5)
    d.ellipse([c - int(r_out * 0.78), c - int(r_out * 0.78),
               c + int(r_out * 0.78), c + int(r_out * 0.78)],
              outline=inner_color + (230,), width=3)
    d.ellipse([c - int(r_out * 0.42), c - int(r_out * 0.42),
               c + int(r_out * 0.42), c + int(r_out * 0.42)],
              outline=color + (200,), width=2)
    # spokes
    for k in range(12):
        a = math.radians(k * 30)
        x1 = c + int(math.cos(a) * r_out * 0.78)
        y1 = c + int(math.sin(a) * r_out * 0.78)
        x2 = c + int(math.cos(a) * r_out * 0.94)
        y2 = c + int(math.sin(a) * r_out * 0.94)
        d.line([x1, y1, x2, y2], fill=color + (220,), width=3)
    # rune ticks on the middle ring
    for k in range(24):
        a = math.radians(k * 15 + rng.uniform(-4, 4))
        rr = r_out * rng.choice([0.55, 0.62, 0.70])
        x1 = c + int(math.cos(a) * rr)
        y1 = c + int(math.sin(a) * rr)
        x2 = c + int(math.cos(a + 0.12) * rr)
        y2 = c + int(math.sin(a + 0.12) * rr)
        d.line([x1, y1, x2, y2], fill=inner_color + (200,), width=3)
    # cardinal triangles
    for k in range(4):
        a = math.radians(k * 90 + 45)
        tx = c + int(math.cos(a) * r_out * 0.55)
        ty = c + int(math.sin(a) * r_out * 0.55)
        s = 12
        d.polygon([(tx, ty - s), (tx + s, ty + s), (tx - s, ty + s)],
                  outline=color + (230,), width=2)
    # bright centre star
    d.ellipse([c - 10, c - 10, c + 10, c + 10], fill=(255, 255, 255, 255))
    return layer


def draw_sigil(base, cx, cy, size, angle_deg, alpha=255, glow=10):
    """Paste a rotated sigil onto the frame, with glow."""
    sig = make_sigil(size, seed=42, color=GOLD, inner_color=CYAN)
    sig = sig.rotate(angle_deg, resample=Image.BICUBIC, center=(size // 2, size // 2))
    if alpha < 255:
        a = sig.split()[3].point(lambda v: v * alpha // 255)
        sig.putalpha(a)
    halo = sig.filter(ImageFilter.GaussianBlur(glow))
    base.alpha_composite(halo, (cx - size // 2, cy - size // 2))
    base.alpha_composite(sig, (cx - size // 2, cy - size // 2))


# --------------------------------------------------------------- grid floor
def draw_grid_floor(base, horizon_y, vanishing_x=None, color=CYAN, alpha=150):
    """A glowing perspective chrome grid receding to the horizon."""
    vx = vanishing_x if vanishing_x is not None else W // 2
    layer = glow_layer((W, H))
    d = ImageDraw.Draw(layer)
    # horizontal lines, spacing grows toward the viewer
    y = horizon_y
    step = 6
    while y < H + 20:
        d.line([0, y, W, y], fill=color + (alpha,), width=2)
        y += step
        step = int(step * 1.45) + 1
    # converging verticals
    for gx in range(-8, 9):
        x_bottom = vx + gx * 130
        d.line([vx + gx * 8, horizon_y, x_bottom, H], fill=color + (alpha,), width=2)
    # bright horizon line
    d.line([0, horizon_y, W, horizon_y], fill=(255, 255, 255, 220), width=3)
    apply_glow(base, layer, blur=5)


# ---------------------------------------------------------------- traveller
def draw_traveller(base, cx, base_y, s, pose="stand", phase=0.0):
    """The hooded traveller: dark cloak, violet rim light, glowing eyes.

    One consistent silhouette in every shot so the viewer recognises the
    same character from the first frame to the last. `s` is the cloak
    height in pixels; pose is "stand", "walk" or "raise".
    """
    bob = math.sin(phase * 2 * math.pi) * s * 0.012
    top = base_y - s + bob
    layer = glow_layer((W, H))
    d = ImageDraw.Draw(layer)
    hw = s * 0.30          # half cloak width at the hem
    sw = s * 0.16          # half shoulder width
    # cloak body: shoulders flare to a wavy hem
    hem_y = base_y + bob
    cloak = [
        (cx - sw, top + s * 0.30),
        (cx - hw * 0.92, hem_y - s * 0.06),
        (cx - hw * 0.55, hem_y),
        (cx - hw * 0.15, hem_y - s * 0.03),
        (cx + hw * 0.15, hem_y - s * 0.03),
        (cx + hw * 0.55, hem_y),
        (cx + hw * 0.92, hem_y - s * 0.06),
        (cx + sw, top + s * 0.30),
    ]
    d.polygon(cloak, fill=(16, 12, 38, 255))
    # hood: rounded point, darker than the sky but rim-lit
    hood_cx, hood_cy = cx, top + s * 0.14
    hr = s * 0.17
    d.ellipse([hood_cx - hr, hood_cy - hr, hood_cx + hr, hood_cy + hr * 0.9],
              fill=(14, 10, 34, 255))
    d.polygon([(hood_cx - hr * 0.9, hood_cy - hr * 0.2),
               (hood_cx, hood_cy - hr * 1.45),
               (hood_cx + hr * 0.9, hood_cy - hr * 0.2)],
              fill=(14, 10, 34, 255))
    # face shadow with two glowing eyes
    d.ellipse([hood_cx - hr * 0.62, hood_cy - hr * 0.45,
               hood_cx + hr * 0.62, hood_cy + hr * 0.45],
              fill=(4, 2, 12, 255))
    eye_y = hood_cy + hr * 0.05
    for ex in (-hr * 0.26, hr * 0.26):
        d.ellipse([hood_cx + ex - 3.5, eye_y - 3.5, hood_cx + ex + 3.5, eye_y + 3.5],
                  fill=CYAN + (255,))
    base.alpha_composite(layer)
    # violet rim light along the cloak's lit edge
    rim = glow_layer((W, H))
    rd = ImageDraw.Draw(rim)
    rd.line([(cx - sw, top + s * 0.30), (cx - hw * 0.92, hem_y - s * 0.06)],
            fill=VIOLET + (220,), width=3)
    rd.arc([hood_cx - hr, hood_cy - hr, hood_cx + hr, hood_cy + hr * 0.9],
           start=100, end=260, fill=PINK + (220,), width=3)
    apply_glow(base, rim, blur=4)
    # glowing eyes halo
    eyes = glow_layer((W, H))
    ed = ImageDraw.Draw(eyes)
    for ex in (-hr * 0.26, hr * 0.26):
        ed.ellipse([hood_cx + ex - 5, eye_y - 5, hood_cx + ex + 5, eye_y + 5],
                   fill=CYAN + (200,))
    apply_glow(base, eyes, blur=6)
    # staff with a glowing orb
    if pose in ("raise", "walk"):
        staff = glow_layer((W, H))
        sd = ImageDraw.Draw(staff)
        hx = cx + hw * 0.75
        hy = top + s * 0.52
        if pose == "raise":
            sx, sy = cx + hw * 1.15, top - s * 0.28   # staff thrust skyward
            ox, oy = sx, sy - 14
        else:
            sx, sy = cx + hw * 0.95, top + s * 0.05
            ox, oy = sx, sy - 12
        sd.line([hx, hy, sx, sy], fill=(180, 190, 220, 255), width=5)
        sd.ellipse([ox - 11, oy - 11, ox + 11, oy + 11], fill=GOLD + (255,))
        apply_glow(base, staff, blur=8)
    # soft glow pooled at the traveller's feet
    pool = glow_layer((W, H))
    pd = ImageDraw.Draw(pool)
    pd.ellipse([cx - hw * 1.5, hem_y - 8, cx + hw * 1.5, hem_y + 14],
               fill=CYAN + (90,))
    apply_glow(base, pool, blur=12)


def draw_planet(base, cx, cy, r, seed=5):
    """A banded ringed planet in the sky."""
    rng = random.Random(seed)
    layer = glow_layer((W, H))
    d = ImageDraw.Draw(layer)
    bands = [(200, 90, 170), (120, 70, 190), (230, 140, 200), (90, 60, 160)]
    for i, col in enumerate(bands):
        y0 = cy - r + i * (2 * r / len(bands))
        y1 = cy - r + (i + 1) * (2 * r / len(bands))
        d.rectangle([cx - r, y0, cx + r, y1], fill=col + (255,))
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    planet = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    planet.paste(layer, (0, 0), mask)
    # terminator shadow on the right side
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.ellipse([cx - r + r * 0.55, cy - r, cx + r, cy + r], fill=(10, 8, 30, 160))
    sh.putalpha(Image.composite(sh.split()[3], Image.new("L", (W, H), 0), mask))
    planet.alpha_composite(sh)
    apply_glow(base, planet, blur=3)
    # tilted ring
    ring = glow_layer((W, H))
    rd = ImageDraw.Draw(ring)
    rd.ellipse([cx - int(r * 1.9), cy - int(r * 0.42), cx + int(r * 1.9), cy + int(r * 0.42)],
               outline=GOLD + (220,), width=5)
    rd.ellipse([cx - int(r * 1.55), cy - int(r * 0.34), cx + int(r * 1.55), cy + int(r * 0.34)],
               outline=(255, 230, 170, 160), width=3)
    apply_glow(base, ring, blur=7)

# -------------------------------------------------------------------- shots
def build_shot_bgs():
    """Precompute one static background per shot (nebula + stars)."""
    bgs = []
    for i in range(N_SHOTS):
        bg = make_nebula(seed=100 + i * 17).convert("RGBA")
        bg.alpha_composite(make_stars(seed=200 + i * 13))
        bgs.append(bg)
    return bgs


def render_frame(shot, t, bg):
    """Render one frame of a shot. t in [0, 1) across the shot."""
    f = bg.copy()
    pulse = 0.75 + 0.25 * math.sin(t * math.pi * 4)
    if shot == 0:
        # OPENING: traveller large on the grid plain, ringed planet above.
        draw_planet(f, W // 2 + 60, 250, 150, seed=5)
        draw_grid_floor(f, 640)
        draw_sigil(f, W // 2, 700, 300, angle_deg=t * 25, alpha=200)
        draw_traveller(f, W // 2, 760, 340, pose="stand", phase=t)
    elif shot == 1:
        # Chrome pyramid + floating crystals, traveller walking at its base.
        draw_planet(f, W - 110, 190, 95, seed=9)
        draw_grid_floor(f, 700)
        chrome_pyramid(f, W // 2, 700, 190, 300)
        for k, (ox, oy, s) in enumerate([(-150, 330, 42), (150, 260, 55), (90, 430, 30)]):
            crystal(f, W // 2 + ox, oy + int(math.sin(t * 6.28 + k * 2.1) * 12),
                    s, tilt=0.25 * k)
        draw_traveller(f, W // 2 - 60, 830, 200, pose="walk", phase=t)
    elif shot == 2:
        # The portal gate: a giant rotating sigil ring the traveller walks through.
        draw_grid_floor(f, 660)
        draw_sigil(f, W // 2, 480, 560, angle_deg=t * 55, alpha=255)
        # inner portal glow
        glow = glow_layer((W, H))
        gd = ImageDraw.Draw(glow)
        gd.ellipse([W // 2 - 120, 360, W // 2 + 120, 600],
                   fill=(255, 190, 230, int(60 + 60 * pulse)))
        apply_glow(f, glow, blur=30)
        draw_traveller(f, W // 2, 800, 260, pose="walk", phase=t)
    elif shot == 3:
        # Chrome temple: pillars with sigils, traveller walking toward camera.
        draw_grid_floor(f, 620)
        for px in (70, 200, 340, 470):
            chrome_polygon(f, [(px - 26, 620), (px + 26, 620),
                               (px + 18, 180), (px - 18, 180)], glow=4)
            draw_sigil(f, px, 250, 90, angle_deg=t * 30 + px, alpha=210, glow=6)
        draw_traveller(f, W // 2, 860, 300 + int(t * 40), pose="walk", phase=t)
    elif shot == 4:
        # The traveller raises the staff: light burst, stars spiral.
        draw_grid_floor(f, 680)
        draw_sigil(f, W // 2, 700, 340, angle_deg=-t * 30, alpha=220)
        draw_traveller(f, W // 2, 800, 320, pose="raise", phase=t)
        # burst of light from the orb
        burst = glow_layer((W, H))
        bd = ImageDraw.Draw(burst)
        ox, oy = W // 2 + 120, 800 - 320 - 90
        for k in range(10):
            a = math.radians(k * 36 + t * 90)
            L = 90 + 70 * pulse
            bd.line([ox, oy, ox + int(math.cos(a) * L), oy + int(math.sin(a) * L)],
                    fill=GOLD + (200,), width=4)
        bd.ellipse([ox - 26, oy - 26, ox + 26, oy + 26], fill=(255, 240, 200, 255))
        apply_glow(f, burst, blur=12)
    elif shot == 5:
        # Floating crystal island with a chrome obelisk and orbiting rings.
        draw_planet(f, 110, 200, 80, seed=12)
        # island: a chrome wedge floating in the nebula
        chrome_polygon(f, [(90, 640), (450, 640), (380, 760), (160, 760)], glow=5)
        chrome_polygon(f, [(250, 640), (290, 640), (278, 380), (262, 380)], glow=5)
        draw_sigil(f, W // 2, 330, 130, angle_deg=t * 45, alpha=230, glow=7)
        for k in range(3):
            a = t * 2 * math.pi + k * 2.09
            rx, ry = 170, 42
            ex = W // 2 + int(math.cos(a) * rx)
            ey = 640 + int(math.sin(a) * ry)
            cr = glow_layer((W, H))
            ImageDraw.Draw(cr).ellipse([ex - 12, ey - 12, ex + 12, ey + 12],
                                       fill=CYAN + (230,))
            apply_glow(f, cr, blur=8)
        crystal(f, 130, 600, 40, tilt=-0.3)
        crystal(f, 420, 600, 34, tilt=0.35)
        draw_traveller(f, 185, 650, 175, pose="stand", phase=t)
    elif shot == 6:
        # The giant sky sigil: traveller faces the heavens.
        draw_sigil(f, W // 2, 330, 620, angle_deg=t * 20, alpha=255)
        draw_grid_floor(f, 700)
        draw_planet(f, W - 100, 800, 70, seed=21)
        draw_traveller(f, W // 2, 830, 300, pose="stand", phase=t)
        # light raining down from the sigil onto the traveller
        rain = glow_layer((W, H))
        rd = ImageDraw.Draw(rain)
        for k in range(7):
            x = W // 2 - 120 + k * 40
            rd.line([x, 560, x - 20, 830], fill=GOLD + (120,), width=3)
        apply_glow(f, rain, blur=6)
    else:
        # CLOSING: same framing as the opening, portal bright behind the
        # traveller; the series title fades in.
        draw_planet(f, W // 2 + 60, 250, 150, seed=5)
        draw_grid_floor(f, 640)
        glow = glow_layer((W, H))
        gd = ImageDraw.Draw(glow)
        gd.ellipse([W // 2 - 190, 380, W // 2 + 190, 760],
                   fill=(255, 200, 235, int(50 + 90 * pulse)))
        apply_glow(f, glow, blur=34)
        draw_sigil(f, W // 2, 560, 420, angle_deg=t * 18, alpha=200)
        draw_traveller(f, W // 2, 760, 340, pose="stand", phase=t)
        # title card
        a = clamp(int(255 * min(1.0, t * 2.2)))
        if a > 4:
            title = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            td = ImageDraw.Draw(title)
            big = ImageFont.truetype(FONT_BIG, 64)
            small = ImageFont.truetype(FONT_SMALL, 26)
            text = "ASTRAL AGE"
            bb = td.textbbox((0, 0), text, font=big)
            tw = bb[2] - bb[0]
            td.text(((W - tw) / 2, 830), text, font=big,
                    fill=(255, 240, 200, a),
                    stroke_width=2, stroke_fill=(120, 40, 140, a))
            sub = "EPISODE ONE  ·  THE TRAVELLER"
            bb2 = td.textbbox((0, 0), sub, font=small)
            td.text(((W - (bb2[2] - bb2[0])) / 2, 905), sub, font=small,
                    fill=(200, 235, 255, a))
            f.alpha_composite(title)
    # gentle push-in so every shot feels alive
    z = 1.0 + 0.05 * t
    zw, zh = int(W * z), int(H * z)
    f = f.resize((zw, zh), Image.LANCZOS)
    f = f.crop(((zw - W) // 2, (zh - H) // 2, (zw + W) // 2, (zh + H) // 2))
    return f.convert("RGB")


# -------------------------------------------------------------------- audio
def synth_audio(path):
    """A 60-second original synth-pad soundtrack, synthesized from sines.

    Slow chord pads (Am9 -> Fmaj7 -> Cmaj7 -> G6), a low drone, a gentle
    pentatonic pluck arpeggio and high shimmer. No samples, no loops.
    """
    sr = 44100
    n = int(DURATION * sr)
    t = np.arange(n, dtype=np.float32) / sr
    out = np.zeros(n, dtype=np.float32)

    chords = [
        [110.00, 130.81, 164.81, 196.00, 246.94],   # Am9
        [87.31, 110.00, 130.81, 164.81],            # Fmaj7
        [130.81, 164.81, 196.00, 246.94],           # Cmaj7
        [98.00, 123.47, 146.83, 164.81],            # G6
    ]
    # pads: one chord per 15 s, slow attack/release, soft detune shimmer
    for ci, freqs in enumerate(chords):
        start, end = ci * 15.0, (ci + 1) * 15.0
        seg = (t >= start) & (t < end)
        tt = t[seg] - start
        env = np.minimum(1.0, tt / 3.0) * np.minimum(1.0, (15.0 - tt) / 3.0)
        env = np.clip(env, 0, 1) ** 1.5
        for fr in freqs:
            trem = 1.0 + 0.18 * np.sin(2 * np.pi * 0.11 * t[seg] + fr)
            out[seg] += (0.055 * np.sin(2 * np.pi * fr * t[seg])
                         + 0.035 * np.sin(2 * np.pi * fr * 1.004 * t[seg])
                         + 0.018 * np.sin(2 * np.pi * fr * 2.0 * t[seg])) * env * trem
    # low drone throughout
    out += 0.05 * np.sin(2 * np.pi * 55.0 * t) * (0.8 + 0.2 * np.sin(2 * np.pi * 0.05 * t))
    # plucked pentatonic arpeggio, one note every 0.5 s
    scale = [440.00, 523.25, 587.33, 659.25, 783.99, 880.00, 1046.50]
    rng = random.Random(11)
    for k in range(int(DURATION / 0.5)):
        t0 = k * 0.5 + rng.uniform(-0.03, 0.03)
        fr = scale[rng.randrange(len(scale))]
        idx = (t >= t0) & (t < t0 + 1.6)
        dt = t[idx] - t0
        decay = np.exp(-dt * 3.2)
        out[idx] += 0.10 * decay * np.sin(2 * np.pi * fr * t[idx])
        out[idx] += 0.04 * decay * np.sin(2 * np.pi * fr * 2.0 * t[idx])
    # high shimmer blips
    for k in range(24):
        t0 = rng.uniform(2, 58)
        fr = rng.uniform(1800, 3200)
        idx = (t >= t0) & (t < t0 + 0.7)
        dt = t[idx] - t0
        out[idx] += 0.02 * np.exp(-dt * 6) * np.sin(2 * np.pi * fr * t[idx])
    # fades + normalize
    fade = np.minimum(1.0, t / 2.0) * np.minimum(1.0, (DURATION - t) / 2.0)
    out *= fade
    peak = np.max(np.abs(out))
    out = (out / peak * 0.85) if peak > 0 else out
    stereo = np.column_stack([out, out])
    pcm = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    print("audio written:", path)


# --------------------------------------------------------------------- main
def main():
    frames_dir = os.path.join(HERE, "frames")
    os.makedirs(frames_dir, exist_ok=True)
    bgs = build_shot_bgs()
    print("rendering frames ...")
    fi = 0
    for shot in range(N_SHOTS):
        for k in range(FRAMES_PER_SHOT):
            t = k / FRAMES_PER_SHOT
            frame = render_frame(shot, t, bgs[shot])
            frame.save(os.path.join(frames_dir, "f%04d.png" % fi))
            fi += 1
            if fi % 240 == 0:
                print("  frame %d/%d" % (fi, N_SHOTS * FRAMES_PER_SHOT))
    print("rendered %d frames" % fi)

    audio_path = os.path.join(HERE, "audio.wav")
    synth_audio(audio_path)

    out = os.path.join(HERE, "video.mp4")
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-framerate", str(FPS), "-i", os.path.join(frames_dir, "f%04d.png"),
        "-i", audio_path,
        "-vf", "scale=1080:1920:flags=lanczos",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
        "-preset", "medium",
        "-c:a", "aac", "-b:a", "160k",
        "-movflags", "+faststart",
        "-shortest", out,
    ]
    subprocess.run(cmd, check=True)
    print("video written:", out)
    subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                    "format=duration,size", "-show_entries",
                    "stream=codec_name,width,height",
                    "-of", "default=noprint_wrappers=1", out], check=False)


if __name__ == "__main__":
    main()
