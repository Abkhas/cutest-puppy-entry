#!/usr/bin/env python3
"""Draw the Cutest Puppy — original golden-retriever puppy illustration, stdlib only.

Every pixel is produced by the rasterizer below: scanline fills, rotated
ellipses, polygons and thick arcs on a 2x supersampled canvas, box-downsampled
to 1024x1024, and a hand-written PNG encoder (zlib/struct only). No PIL, no
third-party imports, no network, no RNG. Deterministic: fixed palette and
fixed geometry, so two runs write byte-identical files.

Scene: a golden retriever puppy, big tilted head filling the frame, huge dark
eyes with two catchlights each and sleepy droopy lower lids, floppy caramel
ears, snub cream muzzle, tiny pink tongue peeking, chunky paws, one small soft
ball. Warm cream/peach background.
"""
import math
import os
import struct
import zlib

SS = 2
S = 1024 * SS  # render canvas: 2048x2048, downsampled 2x2 to 1024

# ---- palette (warm golden-retriever) ----
BG_TOP = (255, 240, 214)
BG_BOT = (255, 209, 165)
VIGNETTE = (232, 165, 110)
FUR = (238, 190, 110)        # golden mid
FUR_LIGHT = (250, 216, 148)  # golden light
FUR_PALE = (255, 232, 190)   # cream
FUR_DARK = (206, 142, 62)    # golden dark
EAR = (196, 128, 52)         # caramel ears
EAR_DARK = (168, 102, 40)
CREAM = (255, 242, 214)      # muzzle / chest
EYE = (58, 34, 18)           # dark brown eye
IRIS = (146, 88, 38)         # warm brown iris
NOSE = (72, 44, 34)
NOSE_DARK = (40, 24, 18)
MOUTH = (96, 58, 40)
TONGUE = (240, 130, 128)
TONGUE_DARK = (214, 96, 100)
BLUSH = (245, 150, 140)
WHITE = (255, 255, 255)
BALL = (222, 110, 90)
BALL_DARK = (186, 78, 62)
SHADOW = (226, 164, 108)

rows = None  # list of bytearray scanlines, S rows of S*3 bytes
_pat = {}    # colour -> bytes(colour) * S, for fast slice fills


def _pat_of(col):
    pat = _pat.get(col)
    if pat is None:
        pat = bytes(col) * S
        _pat[col] = pat
    return pat


def _run(y, x0, x1, col):
    """Fill the run [x0, x1) on scanline y with col (clipped)."""
    if y < 0 or y >= S or x1 <= x0:
        return
    x0 = max(0, x0)
    x1 = min(S, x1)
    if x1 <= x0:
        return
    row = rows[y]
    row[x0 * 3:x1 * 3] = _pat_of(col)[x0 * 3:x1 * 3]


def _blend_run(y, x0, x1, col, alpha):
    """Alpha-blend a run over the existing pixels (soft blush / vignette)."""
    if y < 0 or y >= S or x1 <= x0:
        return
    x0 = max(0, x0)
    x1 = min(S, x1)
    row = rows[y]
    r, g, b = col
    ia = 1.0 - alpha
    for x in range(x0, x1):
        i = x * 3
        row[i] = int(row[i] * ia + r * alpha + 0.5)
        row[i + 1] = int(row[i + 1] * ia + g * alpha + 0.5)
        row[i + 2] = int(row[i + 2] * ia + b * alpha + 0.5)


def ellipse(cx, cy, rx, ry, col, rot=0.0):
    """Fill an ellipse (optionally rotated by rot radians, y-down screen)."""
    cx = int(cx)
    cy = int(cy)
    rx = float(rx)
    ry = float(ry)
    if rx <= 0 or ry <= 0:
        return
    c = math.cos(rot)
    s = math.sin(rot)
    inv_rx2 = 1.0 / (rx * rx)
    inv_ry2 = 1.0 / (ry * ry)
    # bounding half extents of the rotated ellipse
    hw = math.sqrt((rx * c) ** 2 + (ry * s) ** 2)
    hh = math.sqrt((rx * s) ** 2 + (ry * c) ** 2)
    a = c * c * inv_rx2 + s * s * inv_ry2
    cs = c * s
    dcoef = cs * (inv_rx2 - inv_ry2)  # B = 2*dy*dcoef
    ecoef = s * s * inv_rx2 + c * c * inv_ry2  # C = dy^2*ecoef - 1
    y0 = max(0, int(cy - hh) - 1)
    y1 = min(S - 1, int(cy + hh) + 1)
    for y in range(y0, y1 + 1):
        dy = y - cy
        b = 2.0 * dy * dcoef
        cc = dy * dy * ecoef - 1.0
        disc = b * b - 4.0 * a * cc
        if disc < 0:
            continue
        sq = math.sqrt(disc)
        x_lo = cx + (-b - sq) / (2.0 * a)
        x_hi = cx + (-b + sq) / (2.0 * a)
        _run(y, int(x_lo), int(x_hi) + 1, col)


def circle(cx, cy, r, col):
    ellipse(cx, cy, r, r, col, 0.0)


def blend_circle(cx, cy, r, col, alpha):
    """Soft alpha-blended disc (blush, vignette, glow)."""
    cx = int(cx)
    cy = int(cy)
    r = int(r)
    y0 = max(0, cy - r)
    y1 = min(S - 1, cy + r)
    for y in range(y0, y1 + 1):
        dy = y - cy
        dx = int(math.sqrt(max(0, r * r - dy * dy)))
        _blend_run(y, cx - dx, cx + dx + 1, col, alpha)


def poly(points, col):
    """Fill a polygon given as [(x, y), ...] (scanline fill)."""
    if len(points) < 3:
        return
    ys = [p[1] for p in points]
    y0 = max(0, int(min(ys)))
    y1 = min(S - 1, int(max(ys)) + 1)
    n = len(points)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x0, y0p = points[i]
            x1, y1p = points[(i + 1) % n]
            if (y0p <= y < y1p) or (y1p <= y < y0p):
                if y1p == y0p:
                    continue
                xs.append(x0 + (y - y0p) * (x1 - x0) / (y1p - y0p))
        if len(xs) < 2:
            continue
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            _run(y, int(xs[k]), int(xs[k + 1]) + 1, col)


def thick_line(x0, y0, x1, y1, w, col):
    """Thick segment drawn as stamped discs."""
    dx = x1 - x0
    dy = y1 - y0
    length = math.hypot(dx, dy)
    steps = max(1, int(length / max(1.0, w * 0.4)))
    r = w / 2.0
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + dx * t, y0 + dy * t, r, col)


def arc(cx, cy, rx, ry, a0_deg, a1_deg, w, col):
    """Thick elliptical arc; angles in degrees, 0 = +x, 90 = +y (down)."""
    a0 = math.radians(a0_deg)
    a1 = math.radians(a1_deg)
    span = a1 - a0
    steps = max(4, int(abs(span) * max(rx, ry) / max(1.0, w * 0.5)))
    r = w / 2.0
    for i in range(steps + 1):
        a = a0 + span * i / steps
        circle(cx + rx * math.cos(a), cy + ry * math.sin(a), r, col)


# ---- head frame: everything puppy is drawn in local coords, then rotated ----
HC = (1024.0, 960.0)   # head centre on the canvas
THETA = 0.17            # head tilt, radians (clockwise, top leans right)


def R(x, y):
    """Rotate a head-local point (origin = head centre) onto the canvas."""
    c = math.cos(THETA)
    s = math.sin(THETA)
    return (HC[0] + x * c - y * s, HC[1] + x * s + y * c)


def E(lx, ly, rx, ry, col, local_rot=0.0):
    """Ellipse in head-local coords (rotation adds to the head tilt)."""
    cx, cy = R(lx, ly)
    ellipse(cx, cy, rx, ry, col, THETA + local_rot)


def C(lx, ly, r, col):
    cx, cy = R(lx, ly)
    circle(cx, cy, r, col)


def P(points, col):
    poly([R(x, y) for x, y in points], col)


def L(x0, y0, x1, y1, w, col):
    ax, ay = R(x0, y0)
    bx, by = R(x1, y1)
    thick_line(ax, ay, bx, by, w, col)


def A(lx, ly, rx, ry, a0, a1, w, col):
    cx, cy = R(lx, ly)
    arc(cx, cy, rx, ry, a0 + math.degrees(THETA), a1 + math.degrees(THETA),
        w, col)


def draw_background():
    # vertical cream -> peach gradient, one solid run per row
    for y in range(S):
        t = y / (S - 1)
        col = (
            int(BG_TOP[0] + (BG_BOT[0] - BG_TOP[0]) * t + 0.5),
            int(BG_TOP[1] + (BG_BOT[1] - BG_TOP[1]) * t + 0.5),
            int(BG_TOP[2] + (BG_BOT[2] - BG_TOP[2]) * t + 0.5),
        )
        _run(y, 0, S, col)


def draw_ball():
    # one small soft prop, bottom-right: a terracotta ball with a stripe
    bx, by = 1700, 1780
    ellipse(bx, by + 118, 150, 34, SHADOW)
    circle(bx, by, 118, BALL)
    arc(bx, by, 118, 118, 200, 340, 26, BALL_DARK)
    blend_circle(bx - 42, by - 46, 30, WHITE, 0.55)


def draw_puppy():
    # ---- chest (behind head) ----
    E(0, 700, 480, 360, FUR)
    E(0, 760, 330, 260, CREAM)

    # ---- floppy ears (hang DOWN beside the cheeks, tops tucked at the head) ----
    for side in (-1, 1):
        E(side * 605, 190, 150, 380, EAR, local_rot=side * 0.32)
        E(side * 575, 235, 92, 260, EAR_DARK, local_rot=side * 0.32)
        E(side * 575, 255, 55, 180, FUR_DARK, local_rot=side * 0.32)

    # ---- head: fur-clump ring first, then the main mass over it ----
    for k in range(30):
        a = k * 2.0 * math.pi / 30.0
        px = 640.0 * math.cos(a)
        py = 570.0 * math.sin(a)
        r = 58.0 + 26.0 * math.sin(k * 2.39)
        col = FUR_LIGHT if k % 3 == 0 else FUR
        C(px * 1.01, py * 1.01, r, col)
    E(0, 0, 640, 570, FUR_LIGHT)
    E(0, 60, 580, 500, FUR)
    # forehead lighter patch (small, subtle — same family as the fur)
    E(0, -260, 230, 110, FUR_LIGHT)
    # forehead tuft
    C(-70, -545, 62, FUR_LIGHT)
    C(10, -565, 70, FUR)
    C(90, -540, 58, FUR_LIGHT)
    # cheek fluff
    C(-560, 330, 90, FUR_LIGHT)
    C(-480, 400, 55, FUR)
    C(560, 330, 90, FUR_LIGHT)
    C(480, 400, 55, FUR)

    # ---- blush (soft, under the eyes) ----
    for side in (-1, 1):
        cx, cy = R(side * 385, 190)
        blend_circle(cx, cy, 105, BLUSH, 0.32)

    # ---- eyes: huge, dark, two catchlights, lightly droopy lower lids ----
    for side in (-1, 1):
        ex, ey = side * 255, -60
        E(ex, ey, 112, 135, EYE)
        E(ex, ey - 6, 92, 114, IRIS)
        E(ex, ey - 6, 56, 70, EYE)
        cx, cy = R(ex + side * 34, ey - 50)
        circle(cx, cy, 32, WHITE)          # big catchlight (outer-upper)
        cx, cy = R(ex - side * 36, ey + 44)
        circle(cx, cy, 15, WHITE)          # small second catchlight
        # lightly droopy lower lid: fur just kissing the bottom of the eye
        E(ex, ey + 108, 112, 42, FUR_LIGHT)

    # ---- muzzle ----
    E(0, 250, 335, 205, CREAM)
    # nose: wide rounded shape + lobes + nostrils
    E(0, 125, 105, 68, NOSE)
    C(-58, 150, 48, NOSE)
    C(58, 150, 48, NOSE)
    E(-42, 140, 16, 22, NOSE_DARK)
    E(42, 140, 16, 22, NOSE_DARK)
    cx, cy = R(-38, 100)
    ellipse(cx, cy, 22, 13, WHITE, THETA)
    # philtrum + "w" mouth
    L(0, 185, 0, 238, 12, MOUTH)
    A(-55, 240, 58, 45, 5, 175, 12, MOUTH)
    A(55, 240, 58, 45, 5, 175, 12, MOUTH)
    # tiny pink tongue peeking below the mouth
    E(0, 350, 68, 80, TONGUE)
    L(0, 305, 0, 395, 8, TONGUE_DARK)
    # chin fluff
    C(-95, 440, 58, CREAM)
    C(95, 440, 58, CREAM)
    C(0, 465, 60, CREAM)

    # ---- chunky paws at the bottom ----
    for side in (-1, 1):
        E(side * 320, 920, 190, 130, CREAM)
        A(side * 320 - 60, 905, 34, 30, 250, 70, 10, FUR_DARK)
        A(side * 320 + 60, 905, 34, 30, 250, 70, 10, FUR_DARK)


def downsample():
    """Box-average the 2048 canvas to 1024x1024 RGB scanlines (filter 0)."""
    out = bytearray()
    for oy in range(1024):
        ra = rows[2 * oy]
        rb = rows[2 * oy + 1]
        out += b"\x00"
        out += bytes(
            v
            for i in range(0, S * 3, 6)
            for v in (
                (ra[i] + ra[i + 3] + rb[i] + rb[i + 3] + 2) // 4,
                (ra[i + 1] + ra[i + 4] + rb[i + 1] + rb[i + 4] + 2) // 4,
                (ra[i + 2] + ra[i + 5] + rb[i + 2] + rb[i + 5] + 2) // 4,
            )
        )
    return bytes(out)


def _chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def png_bytes(scanlines):
    ihdr = struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr)
            + _chunk(b"IDAT", zlib.compress(scanlines, 6))
            + _chunk(b"IEND", b""))


def draw():
    global rows
    rows = [bytearray(S * 3) for _ in range(S)]
    draw_background()
    draw_ball()
    draw_puppy()


def main():
    draw()
    png = png_bytes(downsample())
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "entry.png"), "wb") as f:
        f.write(png)


if __name__ == "__main__":
    main()
