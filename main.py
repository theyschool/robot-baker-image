#!/usr/bin/env python3
"""A tiny earnest kitchen robot, dusted in flour, proudly holding a
hilariously lopsided sourdough loaf.

The whole picture is drawn procedurally at run time with nothing but the
Python standard library: a small soft-edged rasteriser (ellipses, rounded
rectangles, capsules, polygons, arcs) paints into an RGB framebuffer, and a
hand-rolled PNG encoder (zlib + struct) writes /output/entry.png at
1024x1024. No network, no assets, no third-party packages.
"""

import math
import os
import random
import struct
import zlib

W = H = 1024
fb = bytearray(W * H * 3)


# --------------------------------------------------------------------------
# tiny rasteriser
# --------------------------------------------------------------------------

def blend(x, y, color, alpha):
    """Alpha-blend one pixel; alpha is 0..1."""
    if alpha <= 0.0 or x < 0 or y < 0 or x >= W or y >= H:
        return
    i = (y * W + x) * 3
    if alpha >= 1.0:
        fb[i], fb[i + 1], fb[i + 2] = color
    else:
        keep = 1.0 - alpha
        fb[i] = int(color[0] * alpha + fb[i] * keep)
        fb[i + 1] = int(color[1] * alpha + fb[i + 1] * keep)
        fb[i + 2] = int(color[2] * alpha + fb[i + 2] * keep)


def shade(color, f):
    """Scale a colour toward black (f<1) or white (f>1)."""
    if f <= 1.0:
        return (int(color[0] * f), int(color[1] * f), int(color[2] * f))
    t = f - 1.0
    return tuple(int(c + (255 - c) * t) for c in color)


def ellipse(cx, cy, rx, ry, color, alpha=1.0, lit=0.0, soft=2.0):
    """Filled ellipse. `lit` adds a soft top-left highlight gradient."""
    x0, x1 = max(0, int(cx - rx - 3)), min(W - 1, int(cx + rx + 3))
    y0, y1 = max(0, int(cy - ry - 3)), min(H - 1, int(cy + ry + 3))
    for y in range(y0, y1 + 1):
        ny = (y - cy) / ry
        for x in range(x0, x1 + 1):
            nx = (x - cx) / rx
            d = nx * nx + ny * ny
            if d > 1.08:
                continue
            edge = min(1.0, max(0.0, (1.0 - math.sqrt(d)) * min(rx, ry) / soft + 0.5))
            c = color
            if lit:
                glow = max(0.0, 1.0 - ((nx + 0.35) ** 2 + (ny + 0.45) ** 2))
                c = shade(color, 1.0 - lit * 0.22 + lit * 0.38 * glow)
            blend(x, y, c, alpha * edge)


def rrect(x0, y0, x1, y1, r, color, alpha=1.0, lit=0.0):
    """Rounded rectangle, optionally with a vertical light gradient."""
    for y in range(max(0, int(y0)), min(H - 1, int(y1)) + 1):
        for x in range(max(0, int(x0)), min(W - 1, int(x1)) + 1):
            qx = max(x0 + r - x, 0, x - (x1 - r))
            qy = max(y0 + r - y, 0, y - (y1 - r))
            d = math.hypot(qx, qy)
            if d > r + 1.5:
                continue
            edge = min(1.0, max(0.0, (r - d) / 2.0 + 0.5))
            c = color
            if lit:
                c = shade(color, 1.0 + lit * (0.16 - 0.30 * (y - y0) / max(1.0, y1 - y0)))
            blend(x, y, c, alpha * edge)


def capsule(x0, y0, x1, y1, r, color, alpha=1.0):
    """Thick line segment with round caps."""
    lo_x, hi_x = int(min(x0, x1) - r - 2), int(max(x0, x1) + r + 2)
    lo_y, hi_y = int(min(y0, y1) - r - 2), int(max(y0, y1) + r + 2)
    dx, dy = x1 - x0, y1 - y0
    length2 = dx * dx + dy * dy or 1.0
    for y in range(max(0, lo_y), min(H - 1, hi_y) + 1):
        for x in range(max(0, lo_x), min(W - 1, hi_x) + 1):
            t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / length2))
            d = math.hypot(x - (x0 + t * dx), y - (y0 + t * dy))
            if d <= r + 1.5:
                blend(x, y, color, alpha * min(1.0, max(0.0, (r - d) / 2.0 + 0.5)))


def polygon(points, color, alpha=1.0, lit=0.0):
    """Scanline polygon fill; `lit` brightens toward the top."""
    ys = [p[1] for p in points]
    top, bot = min(ys), max(ys)
    for y in range(max(0, int(top)), min(H - 1, int(bot)) + 1):
        hits = []
        for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1]):
            if (ay <= y < by) or (by <= y < ay):
                hits.append(ax + (y - ay) * (bx - ax) / (by - ay))
        hits.sort()
        c = shade(color, 1.0 + lit * (0.14 - 0.28 * (y - top) / max(1.0, bot - top))) if lit else color
        for i in range(0, len(hits) - 1, 2):
            for x in range(max(0, int(hits[i])), min(W - 1, int(hits[i + 1])) + 1):
                blend(x, y, c, alpha)


def arc(cx, cy, r, width, a0, a1, color, alpha=1.0):
    """Thick circular arc, angles in degrees (0 = right, 90 = down)."""
    for y in range(max(0, int(cy - r - width)), min(H - 1, int(cy + r + width)) + 1):
        for x in range(max(0, int(cx - r - width)), min(W - 1, int(cx + r + width)) + 1):
            d = math.hypot(x - cx, y - cy)
            if abs(d - r) > width / 2 + 1.5:
                continue
            ang = math.degrees(math.atan2(y - cy, x - cx)) % 360
            inside = a0 <= ang <= a1 if a0 <= a1 else (ang >= a0 or ang <= a1)
            if inside:
                edge = min(1.0, max(0.0, (width / 2 - abs(d - r)) / 2.0 + 0.5))
                blend(x, y, color, alpha * edge)


def blob(cx, cy, r, color, alpha, rng, squash=0.72):
    """An irregular soft splodge (flour dust, dough, clouds of steam)."""
    for _ in range(7):
        ox, oy = rng.uniform(-0.55, 0.55) * r, rng.uniform(-0.4, 0.4) * r * squash
        rr = r * rng.uniform(0.38, 0.72)
        ellipse(cx + ox, cy + oy, rr, rr * squash, color, alpha)


# --------------------------------------------------------------------------
# palette
# --------------------------------------------------------------------------

CREAM = (255, 243, 222)
PEACH = (252, 214, 172)
WALL_LOW = (244, 183, 140)
WOOD = (166, 106, 66)
WOOD_DARK = (128, 76, 44)
MINT = (168, 216, 196)
MINT_DARK = (110, 168, 148)
SHELL = (240, 246, 240)
SHELL_SHADE = (196, 214, 205)
INK = (52, 44, 48)
CORAL = (240, 116, 96)
PINK = (250, 168, 152)
CRUST = (216, 148, 76)
CRUST_DARK = (168, 102, 48)
CRUMB = (246, 214, 156)
FLOUR = (255, 252, 246)
GOLD = (250, 196, 84)


# --------------------------------------------------------------------------
# scene
# --------------------------------------------------------------------------

def backdrop():
    # warm vertical gradient wall
    for y in range(H):
        t = y / H
        if t < 0.62:
            c = tuple(int(CREAM[i] + (PEACH[i] - CREAM[i]) * (t / 0.62)) for i in range(3))
        else:
            c = tuple(int(PEACH[i] + (WALL_LOW[i] - PEACH[i]) * ((t - 0.62) / 0.38)) for i in range(3))
        row = bytes(c) * W
        fb[y * W * 3:(y + 1) * W * 3] = row
    # big soft morning glow behind the hero
    for r, a in ((430, 0.16), (360, 0.18), (290, 0.20)):
        ellipse(512, 470, r, r, (255, 250, 230), a)
    # arched window, left, kept pale so the robot stays the focus
    rrect(58, 120, 252, 520, 96, (255, 236, 198), 0.85)
    rrect(78, 140, 232, 500, 80, (255, 248, 224), 0.9)
    capsule(155, 150, 155, 495, 7, (238, 196, 150), 0.8)
    capsule(84, 320, 226, 320, 7, (238, 196, 150), 0.8)
    ellipse(150, 235, 42, 42, GOLD, 0.75)          # sun
    blob(150, 420, 46, FLOUR, 0.55, random.Random(4))  # cloud
    # shelf with jars, right, low contrast
    rrect(742, 300, 972, 322, 10, WOOD, 0.75)
    for x, hgt, col in ((782, 96, (226, 160, 120)), (852, 74, (196, 150, 110)),
                        (918, 108, (232, 178, 128))):
        rrect(x - 27, 300 - hgt, x + 27, 302, 16, col, 0.8)
        rrect(x - 30, 292 - hgt, x + 30, 306 - hgt, 7, WOOD_DARK, 0.8)
    # hanging pan + whisk silhouettes, far right
    capsule(905, 360, 905, 420, 6, (170, 120, 88), 0.55)
    ellipse(905, 468, 52, 52, (186, 138, 100), 0.5)
    ellipse(905, 468, 36, 36, (214, 168, 128), 0.5)
    # bunting across the top for a bake-sale feel
    cols = [CORAL, GOLD, MINT_DARK, PINK]
    for i in range(9):
        x = 70 + i * 112
        sag = 26 * math.sin(i / 8 * math.pi)
        polygon([(x, 26 + sag), (x + 76, 20 + sag), (x + 38, 104 + sag)], cols[i % 4], 0.85)


def counter():
    polygon([(0, 848), (W, 848), (W, H), (0, H)], WOOD, lit=0.7)
    rrect(-10, 830, W + 10, 866, 14, shade(WOOD, 1.18), lit=0.5)
    for i, y in enumerate((912, 962)):
        capsule(0, y, W, y + (6 if i else -4), 3, WOOD_DARK, 0.35)
    ellipse(500, 884, 330, 42, (90, 52, 30), 0.30)   # hero shadow


def robot_body():
    # stubby legs + shoes peeking under the apron, on the counter
    capsule(438, 800, 430, 856, 24, MINT_DARK)
    capsule(560, 800, 572, 856, 24, MINT_DARK)
    ellipse(424, 862, 46, 20, CORAL, lit=0.6)
    ellipse(580, 862, 46, 20, CORAL, lit=0.6)
    # round little torso
    ellipse(500, 712, 148, 138, MINT, lit=1.0)
    ellipse(500, 742, 118, 104, shade(MINT, 0.94), 0.55)
    # apron: white bib with a coral pocket and a floury handprint
    polygon([(428, 640), (572, 640), (606, 838), (394, 838)], FLOUR, lit=0.55)
    capsule(452, 648, 470, 596, 9, FLOUR)
    capsule(548, 648, 530, 596, 9, FLOUR)
    rrect(462, 748, 538, 812, 16, PINK, lit=0.5)
    rrect(462, 748, 538, 766, 8, CORAL, 0.9)
    ellipse(500, 700, 13, 13, CORAL)                 # apron button heart-dot
    # arms reaching out to the loaf's sides, straining under its weight
    capsule(392, 676, 292, 706, 30, MINT_DARK)
    capsule(292, 706, 302, 716, 27, MINT)
    capsule(608, 676, 762, 700, 30, MINT_DARK)
    capsule(762, 700, 776, 706, 27, MINT)


def robot_head(rng):
    # ear knobs
    ellipse(336, 424, 34, 44, CORAL, lit=0.8)
    ellipse(664, 424, 34, 44, CORAL, lit=0.8)
    ellipse(336, 424, 16, 24, GOLD)
    ellipse(664, 424, 16, 24, GOLD)
    # big rounded head held high and proud above the loaf
    rrect(348, 272, 652, 562, 132, SHELL, lit=1.0)
    rrect(348, 492, 652, 562, 60, SHELL_SHADE, 0.35)
    # face screen
    rrect(386, 328, 614, 520, 92, (58, 66, 78), lit=0.7)
    rrect(402, 340, 598, 442, 70, (84, 98, 112), 0.55)
    # huge earnest eyes, pupils rolled up toward the loaf in pride
    for cx in (458, 548):
        ellipse(cx, 420, 41, 50, FLOUR)
        ellipse(cx + 6, 402, 24, 30, INK)
        ellipse(cx + 14, 390, 9, 11, FLOUR)
        ellipse(cx - 4, 416, 4, 5, FLOUR, 0.9)
    # raised hopeful brows
    arc(452, 382, 34, 10, 205, 320, FLOUR, 0.9)
    arc(554, 382, 34, 10, 220, 335, FLOUR, 0.9)
    # small open "ta-daa!" mouth
    ellipse(503, 488, 27, 21, (120, 52, 52))
    ellipse(503, 498, 17, 10, PINK)
    arc(503, 478, 30, 8, 15, 165, FLOUR, 0.9)
    # blushing cheeks, one dusted with flour
    ellipse(416, 480, 30, 19, PINK, 0.85)
    ellipse(592, 480, 30, 19, PINK, 0.85)
    blob(600, 462, 20, FLOUR, 0.75, rng)
    blob(404, 332, 26, FLOUR, 0.8, rng)              # flour smudge on the shell
    # antenna poking out beside the hat, cherry bulb dusted with flour
    capsule(372, 300, 338, 238, 9, MINT_DARK)
    ellipse(332, 226, 24, 24, CORAL, lit=1.0)
    ellipse(324, 217, 8, 8, FLOUR, 0.9)
    blob(350, 248, 20, FLOUR, 0.9, rng)


def chef_hat(rng):
    # tilted toque: band + three puffs, sliding comically to one side
    for cx, cy, r in ((428, 240, 66), (512, 204, 80), (592, 234, 62)):
        ellipse(cx, cy, r, r * 0.86, FLOUR, lit=0.85)
    ellipse(512, 264, 128, 42, shade(FLOUR, 0.94), 0.8)
    polygon([(404, 264), (624, 240), (630, 302), (410, 328)], FLOUR, lit=0.6)
    polygon([(410, 310), (628, 284), (630, 302), (410, 328)], (226, 222, 210), 0.9)
    blob(560, 210, 34, (255, 255, 255), 0.95, rng)   # extra flour on the hat
    blob(452, 254, 24, (255, 255, 255), 0.9, rng)
    for _ in range(26):                              # flour freckles on the band
        ellipse(rng.uniform(420, 616), rng.uniform(262, 318),
                rng.uniform(2, 5), rng.uniform(1.6, 4), (255, 255, 255), 0.85)


def loaf(rng):
    """The star: a sourdough loaf with one enormous bulging cheek and one
    sad droopy tip, held high in front of the robot."""
    for grow, a in ((26, 0.07), (16, 0.09), (8, 0.11)):   # soft drop shadow
        ellipse(548, 686, 262 + grow, 150 + grow, (110, 62, 34), a)
    # droopy thin tail on the left, sagging sadly down with a drip tip
    polygon([(252, 668), (336, 612), (374, 672), (332, 758), (268, 788), (232, 736)],
             CRUST, lit=0.8)
    ellipse(256, 756, 40, 56, CRUST, lit=0.9)
    ellipse(248, 806, 24, 30, shade(CRUST, 0.94), lit=0.8)
    # main body: a fat dome leaning right, cradled at chest height
    ellipse(540, 672, 256, 144, CRUST, lit=1.0)
    # the hilariously oversized bulge ballooning up on the right
    ellipse(716, 600, 150, 134, CRUST, lit=1.0)
    ellipse(764, 536, 88, 72, shade(CRUST, 1.02), lit=1.0)
    # gentle baked shading underneath + a pale flour-dusted top
    ellipse(548, 762, 224, 58, CRUST_DARK, 0.22)
    blob(620, 562, 116, CRUMB, 0.42, rng, squash=0.5)
    blob(452, 604, 80, CRUMB, 0.38, rng, squash=0.5)
    blob(748, 508, 54, FLOUR, 0.5, rng, squash=0.55)
    # proud scoring slashes: short curved cuts opening to pale crumb
    for cx, cy, ang in ((462, 612, -30), (584, 578, -36), (706, 540, -42)):
        dx, dy = 36 * math.cos(math.radians(ang)), 36 * math.sin(math.radians(ang))
        capsule(cx - dx, cy - dy - 4, cx + dx, cy + dy - 4, 10, shade(CRUST_DARK, 1.02), 0.7)
        capsule(cx - dx, cy - dy + 3, cx + dx, cy + dy + 3, 11, CRUMB)
    # a few heroic cracks and toasted speckles
    for _ in range(46):
        a, rr = rng.uniform(0, 6.28), math.sqrt(rng.uniform(0, 1))
        x, y = 560 + rr * 230 * math.cos(a), 672 + rr * 126 * math.sin(a)
        ellipse(x, y, rng.uniform(2.5, 6), rng.uniform(2, 4), CRUST_DARK, 0.35)
    # soft steam puffs drifting up off the fresh crust, clear of the face
    for cx, cy, r in ((356, 512, 34), (330, 452, 26), (824, 428, 36), (852, 364, 27)):
        blob(cx, cy, r, (232, 218, 210), 0.55, rng, squash=0.8)


def hands_and_flour(rng):
    # coral oven mitts gripping the loaf's sides, thumbs hooked over the crust
    for cx, cy, flip in ((302, 716, 1), (780, 706, -1)):
        ellipse(cx, cy, 44, 52, CORAL, lit=0.9)
        ellipse(cx + flip * 34, cy - 34, 20, 30, CORAL, lit=0.9)   # thumb
        rrect(cx - 40, cy + 34, cx + 40, cy + 58, 10, shade(CORAL, 0.82))
        blob(cx - 6, cy - 22, 24, FLOUR, 0.8, rng)
    # flour spill + dust motes drifting in the light
    blob(330, 866, 70, FLOUR, 0.38, rng, squash=0.2)
    blob(688, 868, 80, FLOUR, 0.34, rng, squash=0.2)
    blob(238, 864, 60, FLOUR, 0.45, rng, squash=0.24)
    # gold pride-sparkles twinkling around the loaf
    for sx, sy, sr in ((252, 540, 26), (856, 512, 30), (806, 640, 20), (300, 420, 18)):
        polygon([(sx, sy - sr), (sx + sr * 0.28, sy - sr * 0.28), (sx + sr, sy),
                 (sx + sr * 0.28, sy + sr * 0.28), (sx, sy + sr),
                 (sx - sr * 0.28, sy + sr * 0.28), (sx - sr, sy),
                 (sx - sr * 0.28, sy - sr * 0.28)], GOLD, 0.9)
    for _ in range(90):
        x, y = rng.uniform(120, 920), rng.uniform(150, 820)
        r = rng.uniform(1.6, 4.6)
        ellipse(x, y, r, r, FLOUR, rng.uniform(0.25, 0.8))
    # a small flour sack slumped on the counter, left
    polygon([(120, 848), (140, 736), (222, 736), (244, 848)], (232, 204, 164), lit=0.6)
    polygon([(140, 736), (222, 736), (214, 706), (148, 706)], (206, 172, 128), lit=0.6)
    blob(181, 712, 40, FLOUR, 0.95, rng, squash=0.4)
    ellipse(181, 792, 34, 26, CORAL, 0.85)           # sack label medallion
    ellipse(181, 792, 20, 15, CRUMB, 0.95)
    # rolling pin resting right, handles out
    capsule(782, 820, 934, 796, 25, (222, 178, 130))
    capsule(748, 826, 786, 819, 12, WOOD_DARK)
    capsule(930, 797, 968, 790, 12, WOOD_DARK)
    blob(858, 800, 44, FLOUR, 0.6, rng, squash=0.35)


def vignette():
    for y in range(H):
        for x in range(0, W, 2):
            d = math.hypot(x - 512, y - 500) / 760
            if d > 0.72:
                a = min(0.20, (d - 0.72) * 0.55)
                blend(x, y, (120, 64, 40), a)
                blend(x + 1, y, (120, 64, 40), a)


def draw():
    rng = random.Random(20261217)
    backdrop()
    counter()
    robot_body()
    robot_head(rng)
    chef_hat(rng)
    loaf(rng)
    hands_and_flour(rng)
    vignette()


# --------------------------------------------------------------------------
# PNG writer
# --------------------------------------------------------------------------

def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)                                # filter: none
        raw += fb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    draw()
    out_dir = "/output" if os.path.isdir("/output") else "output"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path)
    print(f"wrote {path}: {W}x{H}, {size} bytes")


if __name__ == "__main__":
    main()
