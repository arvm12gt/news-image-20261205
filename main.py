#!/usr/bin/env python3
"""Sum up 5 December 2026's world news in one image.

Draws a newspaper front page (1024x1024 PNG) with pure standard library
only: no fonts on disk, no network, no randomness. All text is rendered
with a hand-built single-stroke vector font, all art is drawn with code.
Deterministic: the same input always produces byte-identical output.
"""
import os
import struct
import zlib

W, H = 1024, 1024

# ---------------------------------------------------------------- palette
PAPER = (247, 243, 232)
INK = (26, 26, 26)
RED = (178, 32, 44)
NAVY = (31, 58, 95)
SEA = (214, 226, 232)
LAND = (232, 220, 192)
LAND_LINE = (120, 105, 70)
GREY = (110, 108, 100)
LIGHT_LINE = (200, 192, 172)
WHITE = (255, 255, 255)
CHART_A = (178, 32, 44)
CHART_B = (31, 58, 95)
CHART_C = (150, 120, 60)
CHART_D = (90, 90, 90)


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.buf = bytearray(w * h * 3)
        r, g, b = bg
        for i in range(0, w * h * 3, 3):
            self.buf[i] = r
            self.buf[i + 1] = g
            self.buf[i + 2] = b
        self._brush_cache = {}

    def _set(self, x, y, color, alpha=1.0):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            if alpha >= 1.0:
                self.buf[i], self.buf[i + 1], self.buf[i + 2] = color
            else:
                self.buf[i] = int(color[0] * alpha + self.buf[i] * (1 - alpha))
                self.buf[i + 1] = int(color[1] * alpha + self.buf[i + 1] * (1 - alpha))
                self.buf[i + 2] = int(color[2] * alpha + self.buf[i + 2] * (1 - alpha))

    def fill_rect(self, x0, y0, x1, y1, color):
        x0 = max(0, int(x0)); y0 = max(0, int(y0))
        x1 = min(self.w, int(x1)); y1 = min(self.h, int(y1))
        if x1 <= x0 or y1 <= y0:
            return
        r, g, b = color
        row = bytes([r, g, b]) * (x1 - x0)
        for y in range(y0, y1):
            i = (y * self.w + x0) * 3
            self.buf[i:i + len(row)] = row

    def rect_outline(self, x0, y0, x1, y1, color, t=1):
        self.fill_rect(x0, y0, x1, y0 + t, color)
        self.fill_rect(x0, y1 - t, x1, y1, color)
        self.fill_rect(x0, y0, x0 + t, y1, color)
        self.fill_rect(x1 - t, y0, x1, y1, color)

    def _brush(self, radius):
        key = round(radius * 4)
        if key in self._brush_cache:
            return self._brush_cache[key]
        pts = []
        r = int(radius) + 1
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                d = (dx * dx + dy * dy) ** 0.5
                if d <= radius + 0.5:
                    a = 1.0 if d <= radius - 0.5 else max(0.0, radius + 0.5 - d)
                    pts.append((dx, dy, a))
        self._brush_cache[key] = pts
        return pts

    def _stamp(self, cx, cy, color, radius):
        for dx, dy, a in self._brush(radius):
            self._set(int(round(cx)) + dx, int(round(cy)) + dy, color, a)

    def line(self, x0, y0, x1, y1, color, width=1.0):
        dx, dy = x1 - x0, y1 - y0
        length = max(abs(dx), abs(dy), 1e-6)
        steps = int(length / 0.45) + 1
        r = width / 2.0
        for s in range(steps + 1):
            t = s / steps
            self._stamp(x0 + dx * t, y0 + dy * t, color, r)

    def polyline(self, pts, color, width=1.0, closed=False):
        seq = list(pts) + ([pts[0]] if closed and len(pts) > 1 else [])
        for a, b in zip(seq, seq[1:]):
            self.line(a[0], a[1], b[0], b[1], color, width)

    def filled_circle(self, cx, cy, r, color):
        r = int(r)
        for y in range(-r, r + 1):
            half = int((r * r - y * y) ** 0.5)
            self.fill_rect(cx - half, cy + y, cx + half + 1, cy + y + 1, color)

    def filled_polygon(self, pts, color):
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys)), int(max(ys)) + 1
        n = len(pts)
        for y in range(y0, y1):
            xs = []
            for i in range(n):
                x0, yy0 = pts[i]
                x1, yy1 = pts[(i + 1) % n]
                if (yy0 <= y < yy1) or (yy1 <= y < yy0):
                    t = (y - yy0) / (yy1 - yy0)
                    xs.append(x0 + t * (x1 - x0))
            xs.sort()
            for a, b in zip(xs[0::2], xs[1::2]):
                self.fill_rect(int(a), y, int(b) + 1, y + 1, color)

    def to_png(self):
        raw = bytearray()
        stride = self.w * 3
        for y in range(self.h):
            raw.append(0)
            raw += self.buf[y * stride:(y + 1) * stride]
        comp = zlib.compress(bytes(raw), 6)

        def chunk(tag, data):
            c = struct.pack(">I", len(data)) + tag + data
            return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

        ihdr = struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                + chunk(b"IDAT", comp) + chunk(b"IEND", b""))


# ------------------------------------------------- single-stroke vector font
# Glyphs on a 6-wide x 10-tall grid, baseline y=10. Strokes separated by ';',
# points by spaces, each point "x,y". All caps: lowercase maps to uppercase.
FONT = {
    "A": "0,10 3,0 6,10;1.8,6 4.2,6",
    "B": "0,0 0,10 4,10 5.5,8 4,6 0,6;0,6 4,6 5.5,4 4,2 3,0 0,0",
    "C": "5.5,2 4,0 1.5,0 0,2 0,8 1.5,10 4,10 5.5,8",
    "D": "0,0 0,10 3.5,10 5.5,8 5.5,2 3.5,0 0,0",
    "E": "0,0 5,0;0,0 0,10;0,5 4,5;0,10 5,10",
    "F": "0,0 5,0;0,0 0,10;0,5 4,5",
    "G": "5.5,2 4,0 1.5,0 0,2 0,8 1.5,10 4,10 5.5,8 5.5,5 3,5",
    "H": "0,0 0,10;6,0 6,10;0,5 6,5",
    "I": "3,0 3,10;1,0 5,0;1,10 5,10",
    "J": "5,0 5,8 4,10 2,10 1,8",
    "K": "0,0 0,10;5.5,0 0,5;1.5,4 5.5,10",
    "L": "0,0 0,10 5.5,10",
    "M": "0,10 0,0 3,7 6,0 6,10",
    "N": "0,10 0,0 6,10 6,0",
    "O": "1.5,0 4.5,0 6,2 6,8 4.5,10 1.5,10 0,8 0,2 1.5,0",
    "P": "0,10 0,0 4.5,0 5.5,2 5,4.5 4,5.5 0,5.5",
    "Q": "1.5,0 4.5,0 6,2 6,8 4.5,10 1.5,10 0,8 0,2 1.5,0;4,7 6.5,10.5",
    "R": "0,10 0,0 4.5,0 5.5,2 5,4.5 4,5.5 0,5.5;3.5,5.5 6,10",
    "S": "5,1.5 4,0 1.5,0 0.5,2 1,4 4,5.5 5,7 4.5,9.5 3,10 1,10 0,8.5",
    "T": "0,0 6,0;3,0 3,10",
    "U": "0,0 0,8 1.5,10 4.5,10 6,8 6,0",
    "V": "0,0 3,10 6,0",
    "W": "0,0 1.5,10 3,4 4.5,10 6,0",
    "X": "0,0 6,10;6,0 0,10",
    "Y": "0,0 3,5 6,0;3,5 3,10",
    "Z": "0,0 6,0 0,10 6,10",
    "0": "1.5,0 4.5,0 6,2 6,8 4.5,10 1.5,10 0,8 0,2 1.5,0;1.5,7.5 4.5,2.5",
    "1": "2,1.5 3.5,0 3.5,10;1.5,10 5.5,10",
    "2": "1,2 2,0 4,0 5.5,2 5,4 0,10 6,10",
    "3": "1,0.5 4,0 5.5,1.5 5,4 3,5;3,5 5.5,6 5,9 3.5,10 1,10",
    "4": "4.5,0 0.5,7 5.5,7;4.5,0 4.5,10",
    "5": "5.5,0 0.5,0 0.5,4.5 4,4.5 5.5,6 5,9 3,10 1,10",
    "6": "5,1.5 3.5,0 1,1 0,3.5 0,7 1.5,10 4,10 5.5,8 5,5.5 3,4.5 1,5.5",
    "7": "0,0 6,0 3.5,10",
    "8": "3,0 5,1 5.5,3 3.5,5 1,5 0,7 1,9.5 3,10 5,9 5.5,7 4,5.5 2,5 0.5,3.5 1,1 3,0",
    "9": "1,8.5 2.5,10 5,9 6,7 6,3 4.5,0 2,0 0.5,2 1,4.5 3,5.5 5,4.5",
    " ": "",
    ".": "2.5,9.6 3.5,9.6",
    ",": "2.5,9.5 3.5,9.5;3,10 1.8,12",
    ":": "2.5,3 3.5,3;2.5,8.5 3.5,8.5",
    ";": "2.5,3 3.5,3;2.5,8.5 3.5,8.5;3,9 1.8,11.5",
    "!": "3,0 3,7;2.5,9.3 3.5,9.3",
    "?": "1,2 2,0 4,0 5.5,2 5,4.5 3.5,5.5 3,6.5 3,7.5;2.5,9.5 3.5,9.5",
    "'": "3,0 2.5,2.5",
    '"': "1.5,0 1,2.5;4.5,0 4,2.5",
    "-": "0.5,5 5.5,5",
    "(": "4.5,0 2,2.5 2,7.5 4.5,10",
    ")": "1.5,0 4,2.5 4,7.5 1.5,10",
    "/": "5,0 1,10",
    "%": "5,0 1,10;0.5,2 1.5,2 1.5,3.5 0.5,3.5;4.5,6.5 5.5,6.5 5.5,8 4.5,8",
    "&": "4.5,0 2,0 0.5,1.5 1,4 3,5.5 5,7.5 5,9.5 3.5,10.5 1.5,10 0.5,8.5;1,4 5.5,8",
    "+": "3,2.5 3,7.5;0.5,5 5.5,5",
    "=": "0.5,3.5 5.5,3.5;0.5,6.5 5.5,6.5",
    "$": "3,-1 3,11;1,2 2,0.5 4,0.5 5,2 4,3.5 2,4.5 1,6 1.5,8 3,9.5 4.5,9.5",
    "°": "2,1 4,1 4.5,2.5 3,4 2,4 1.5,2.5 2,1",
    "·": "2.5,4.5 3.5,4.5",
    "×": "0.5,2.5 5.5,7.5;5.5,2.5 0.5,7.5",
}
ADVANCE = 7.0  # glyph advance in grid units


def text_width(s, size):
    """Width in pixels of string s rendered at font size (cap height px)."""
    return len(s) * ADVANCE * size / 10.0


def draw_text(cv, x, y, s, size, color, width=None, align="left", tracking=0.0):
    """Draw string s with cap height `size` px; (x, y) is the top-left of the
    cap-height box. Returns the drawn width in pixels."""
    if width is None:
        width = max(1.0, size / 10.0)
    s = (s.replace("—", "-").replace("’", "'").replace("“", '"')
         .replace("”", '"').replace("−", "-"))
    scale = size / 10.0
    total = sum(ADVANCE + tracking for _ in s) * scale - tracking * scale
    if align == "center":
        x -= total / 2.0
    elif align == "right":
        x -= total
    cx = x
    for ch in s:
        g = FONT.get(ch.upper(), FONT.get(ch, ""))
        for stroke in g.split(";"):
            pts = []
            for tok in stroke.split():
                px, py = tok.split(",")
                pts.append((cx + float(px) * scale, y + float(py) * scale))
            if len(pts) >= 2:
                cv.polyline(pts, color, width)
            elif len(pts) == 1:
                cv._stamp(pts[0][0], pts[0][1], color, width / 2.0)
        cx += (ADVANCE + tracking) * scale
    return total


def wrap_text(s, size, max_w):
    """Greedy word wrap; returns list of lines fitting max_w pixels."""
    words = s.split()
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if text_width(trial, size) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


# ------------------------------------------------------------------ helpers
def hline(cv, x0, x1, y, color=INK, t=1):
    cv.fill_rect(x0, y, x1, y + t, color)


def draw_burst(cv, cx, cy, r, color, spikes=12):
    pts = []
    import math
    for i in range(spikes * 2):
        ang = math.pi * i / spikes
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
    cv.filled_polygon(pts, color)


def draw_building(cv, x, y, w, h, color):
    cv.fill_rect(x, y, x + w, y + h, color)
    cv.fill_rect(x - 2, y - 4, x + w + 2, y, color)


def draw_skyline(cv, x0, y0, x1, y1, color):
    """City skyline silhouette with a drone and smoke, inside a box.
    Building heights scale to the box height."""
    import math
    bh = y1 - y0
    cv.fill_rect(x0, y0, x1, y1, (238, 232, 214))
    cv.filled_circle(x1 - 55, y0 + int(bh * 0.30), max(4, int(bh * 0.20)),
                     (240, 214, 150))
    fracs = [0.50, 0.68, 0.42, 0.85, 0.60, 1.0, 0.52, 0.74, 0.36, 0.90,
             0.62, 0.46, 0.72]
    bw = (x1 - x0) / len(fracs)
    for i, f in enumerate(fracs):
        hh = int(f * bh)
        bx = x0 + i * bw + 2
        cv.fill_rect(bx, y1 - hh, bx + bw - 4, y1, color)
        if bh >= 28:
            for wy in range(int(y1 - hh + 6), int(y1 - 4), 10):
                if (i * 7 + int(wy)) % 3 == 0:
                    cv.fill_rect(bx + 3, wy, bx + 7, wy + 4, (240, 200, 90))
    # smoke columns
    sr = max(3, int(bh * 0.16))
    for sx in (x0 + 120, x0 + 300):
        cv.filled_circle(sx, y0 + int(bh * 0.45), sr, (150, 140, 125))
        cv.filled_circle(sx + 7, y0 + int(bh * 0.28), sr - 1, (170, 160, 145))
    # drone silhouette
    dx, dy = x0 + 430, y0 + int(bh * 0.22)
    cv.line(dx - 13, dy - 5, dx + 13, dy + 5, INK, 2)
    cv.line(dx - 13, dy + 5, dx + 13, dy - 5, INK, 2)
    cv.filled_circle(dx, dy, 4, INK)
    # explosion burst over the skyline
    br = max(6, int(bh * 0.38))
    draw_burst(cv, x0 + 210, y0 + int(bh * 0.72), br, (214, 120, 40), 10)
    draw_burst(cv, x0 + 210, y0 + int(bh * 0.72), br // 2, (240, 200, 90), 8)


# ------------------------------------------------------------- world map data
# Coarse continent outlines as (lon, lat) pairs, equirectangular.
NORTH_AMERICA = [(-168, 66), (-140, 70), (-125, 71), (-110, 68), (-95, 69),
                 (-85, 66), (-80, 73), (-70, 62), (-65, 60), (-55, 52),
                 (-60, 47), (-70, 44), (-75, 39), (-80, 32), (-81, 26),
                 (-84, 30), (-90, 21), (-97, 26), (-105, 20), (-110, 23),
                 (-115, 29), (-120, 34), (-124, 40), (-125, 49), (-130, 55),
                 (-140, 60), (-155, 58), (-165, 60), (-168, 66)]
GREENLAND = [(-58, 64), (-45, 60), (-40, 65), (-32, 68), (-22, 70),
             (-30, 76), (-55, 76), (-58, 70), (-58, 64)]
SOUTH_AMERICA = [(-80, 9), (-77, 4), (-80, -3), (-81, -6), (-77, -12),
                 (-72, -18), (-70, -23), (-70, -30), (-72, -37), (-73, -44),
                 (-70, -52), (-66, -55), (-68, -50), (-62, -41), (-57, -38),
                 (-52, -33), (-48, -28), (-41, -23), (-35, -9), (-35, -6),
                 (-44, -3), (-50, 0), (-55, 5), (-60, 8), (-68, 11),
                 (-75, 11), (-80, 9)]
AFRICA = [(-17, 15), (-16, 20), (-13, 27), (-10, 31), (-6, 34), (10, 37),
          (11, 34), (20, 32), (30, 31), (32, 31), (35, 28), (39, 21),
          (43, 12), (51, 11), (48, 1), (40, -5), (40, -12), (36, -18),
          (33, -26), (28, -33), (20, -35), (17, -32), (14, -22), (12, -17),
          (13, -12), (9, -1), (9, 4), (-8, 5), (-13, 8), (-17, 12), (-17, 15)]
EURASIA = [(-10, 36), (-9, 43), (-2, 44), (-1, 46), (-4, 48), (-2, 50),
           (3, 53), (8, 57), (10, 59), (5, 60), (12, 65), (18, 69),
           (25, 71), (30, 70), (40, 68), (50, 69), (60, 69), (68, 72),
           (75, 72), (80, 73), (90, 75), (100, 77), (110, 74), (120, 73),
           (130, 72), (140, 72), (150, 70), (160, 69), (170, 67), (178, 65),
           (170, 60), (162, 60), (158, 52), (150, 59), (142, 55), (140, 50),
           (135, 43), (130, 42), (127, 40), (122, 38), (120, 32), (122, 28),
           (115, 23), (109, 18), (105, 9), (100, 8), (98, 12), (94, 17),
           (91, 22), (88, 22), (85, 19), (80, 15), (77, 8), (75, 12),
           (72, 20), (68, 23), (66, 25), (61, 25), (57, 26), (52, 27),
           (48, 30), (44, 29), (40, 30), (36, 36), (30, 36), (27, 37),
           (23, 36), (19, 40), (12, 44), (8, 44), (3, 43), (0, 40),
           (-2, 37), (-6, 36), (-10, 36)]
AUSTRALIA = [(113, -22), (114, -30), (115, -35), (120, -34), (124, -33),
             (129, -32), (132, -32), (135, -35), (138, -35), (140, -38),
             (145, -38), (150, -37), (153, -32), (153, -27), (150, -23),
             (146, -19), (142, -15), (142, -11), (137, -12), (135, -15),
             (132, -12), (130, -13), (126, -14), (122, -17), (117, -20),
             (113, -22)]
UK = [(-5, 50), (-3, 53), (-5, 56), (-3, 58), (-1, 57), (0, 53), (1, 51),
      (-3, 50), (-5, 50)]
JAPAN = [(130, 31), (133, 34), (137, 35), (140, 38), (141, 42), (144, 44),
         (142, 40), (139, 37), (135, 33), (131, 33), (130, 31)]
CONTINENTS = [NORTH_AMERICA, GREENLAND, SOUTH_AMERICA, AFRICA, EURASIA,
              AUSTRALIA, UK, JAPAN]

# Map pins: (number or None, lon, lat, label, label dx, label dy).
# Numbers match the brief numbers below; None = unnumbered dot.
PINS = [
    (1, 30.5, 50.4, "KYIV", 14, 2),
    (2, 43.3, 54.9, "SAROV", 14, -14),
    (3, 13.4, 52.5, "BERLIN", -14, -14),
    (4, 116.4, 39.9, "BEIJING", -14, -6),
    (None, 125.8, 39.0, "", 0, 0),
    (5, 77.2, 28.6, "NEW DELHI", -14, 10),
    (7, -77.0, 38.9, "WASHINGTON", 14, -6),
    (9, -82.4, 23.1, "HAVANA", 14, 6),
    (10, 34.5, 31.5, "GAZA", 14, -6),
    (None, 35.5, 33.9, "", 0, 0),
    (11, 6.1, 46.2, "GENEVA", -14, 16),
    (12, 77.5, 25.7, "KUNO", -14, 12),
    (None, -95.4, 29.8, "", 0, 0),
]


def draw_map(cv, x0, y0, x1, y1):
    cv.fill_rect(x0, y0, x1, y1, SEA)
    lat0, lat1 = -45.0, 80.0
    w = x1 - x0
    h = y1 - y0

    def proj(lon, lat):
        return (x0 + (lon + 180.0) / 360.0 * w,
                y0 + (lat1 - lat) / (lat1 - lat0) * h)

    # graticule
    for lon in range(-150, 181, 30):
        px = x0 + (lon + 180.0) / 360.0 * w
        cv.line(px, y0, px, y1, (255, 255, 255), 1)
    for lat in range(-40, 81, 20):
        py = y0 + (lat1 - lat) / (lat1 - lat0) * h
        cv.line(x0, py, x1, py, (255, 255, 255), 1)
    # continents
    for poly in CONTINENTS:
        pts = [proj(lon, lat) for lon, lat in poly]
        cv.filled_polygon(pts, LAND)
        cv.polyline(pts, LAND_LINE, 1.5, closed=True)
    # pins; small nudges keep the tight Europe cluster and Kuno legible
    NUDGE = {3: (5, -5), 11: (-5, 5), 12: (14, 12)}
    for num, lon, lat, label, ldx, ldy in PINS:
        px, py = proj(lon, lat)
        if num is None:
            cv.filled_circle(px, py, 4, RED)
            continue
        ox, oy = NUDGE.get(num, (0, 0))
        if num == 12:  # leader back to the true spot (Kuno ~ Delhi)
            cv.line(px, py, px + ox, py + oy, GREY, 1)
        px, py = px + ox, py + oy
        cv.filled_circle(px, py, 10, RED)
        draw_text(cv, px, py - 6.5, str(num), 13, WHITE, width=2.0,
                  align="center")
        if label:
            lx = px + ldx
            anchor = "left" if ldx >= 0 else "right"
            ly = py + ldy - 5
            cv.line(px, py, lx + (0 if ldx >= 0 else 0), ly + 4, GREY, 1)
            draw_text(cv, lx, ly, label, 9, NAVY, width=1.4, align=anchor)


# ------------------------------------------------------------ brief pictograms
def pict(cv, kind, x, y, s=30):
    """Small drawn scene icon inside a ~s x s box at (x, y)."""
    if kind == "strike":  # explosion burst over rooftops
        draw_building(cv, x + 2, y + 18, 10, 12, NAVY)
        draw_building(cv, x + 16, y + 12, 10, 18, NAVY)
        draw_burst(cv, x + 15, y + 10, 9, RED, 8)
    elif kind == "blast":  # burst + radiation trefoil hint
        draw_burst(cv, x + 15, y + 15, 13, (214, 120, 40), 10)
        cv.filled_circle(x + 15, y + 15, 4, INK)
    elif kind == "berlin":  # embassy columns
        cv.fill_rect(x + 3, y + 4, 24, 4, NAVY)
        for cx in (x + 5, x + 13, x + 21):
            cv.fill_rect(cx, y + 8, 4, 16, NAVY)
        cv.fill_rect(x + 3, y + 24, 24, 4, NAVY)
    elif kind == "kim":  # flag on pole
        cv.line(x + 6, y + 2, x + 6, y + 28, INK, 2)
        cv.filled_polygon([(x + 6, y + 3), (x + 26, y + 8), (x + 6, y + 14)],
                          RED)
    elif kind == "bank":  # central bank
        cv.filled_polygon([(x + 2, y + 12), (x + 15, y + 2), (x + 28, y + 12)],
                          NAVY)
        for cx in (x + 5, x + 13, x + 21):
            cv.fill_rect(cx, y + 13, 4, 12, NAVY)
        cv.fill_rect(x + 2, y + 25, 26, 3, NAVY)
    elif kind == "coin":  # falling coin
        cv.filled_circle(x + 15, y + 12, 11, (214, 170, 40))
        draw_text(cv, x + 15, y + 4.5, "B", 15, INK, width=2.2, align="center")
        cv.line(x + 4, y + 26, x + 12, y + 20, RED, 2.5)
        cv.line(x + 12, y + 20, x + 20, y + 26, RED, 2.5)
    elif kind == "dome":  # theatre / Kennedy Center dome
        cv.filled_circle(x + 15, y + 16, 10, NAVY)
        cv.fill_rect(x + 5, y + 16, x + 25, y + 26, PAPER)  # dome: top half only
        cv.fill_rect(x + 4, y + 16, x + 26, y + 28, NAVY)
        cv.fill_rect(x + 2, y + 28, x + 28, y + 30, NAVY)
    elif kind == "scroll":  # bill / document
        cv.fill_rect(x + 6, y + 3, 18, 24, WHITE)
        cv.rect_outline(x + 6, y + 3, x + 24, y + 27, INK, 1.5)
        for ly in (9, 14, 19):
            cv.line(x + 10, y + ly, x + 20, y + ly, INK, 1.5)
        cv.line(x + 11, y + 23, x + 14, y + 26, RED, 2)
        cv.line(x + 14, y + 26, x + 20, y + 20, RED, 2)
    elif kind == "plane":  # jet over sea
        cv.filled_polygon([(x + 2, y + 10), (x + 26, y + 10), (x + 20, y + 14),
                           (x + 8, y + 14)], NAVY)
        cv.fill_rect(x + 13, y + 4, 4, 8, NAVY)
        for wy in (20, 24, 28):
            cv.line(x + 2, y + wy, x + 28, y + wy, (120, 160, 190), 1.5)
    elif kind == "waves":  # flood waves + house
        for wy in (8, 15, 22):
            cv.line(x + 2, y + wy, x + 10, y + wy + 4, (60, 120, 170), 2)
            cv.line(x + 10, y + wy + 4, x + 18, y + wy, (60, 120, 170), 2)
            cv.line(x + 18, y + wy, x + 28, y + wy + 4, (60, 120, 170), 2)
    elif kind == "chess":  # chessboard
        for r in range(4):
            for c in range(4):
                if (r + c) % 2 == 0:
                    cv.fill_rect(x + c * 7, y + r * 7, x + c * 7 + 7,
                                 y + r * 7 + 7, INK)
        cv.rect_outline(x, y, x + 28, y + 28, INK, 1.5)
    elif kind == "paw":  # cheetah paw
        cv.filled_circle(x + 15, y + 18, 8, (200, 150, 60))
        for px, py in [(x + 7, y + 8), (x + 15, y + 5), (x + 23, y + 8)]:
            cv.filled_circle(px, py, 4, (200, 150, 60))


BRIEFS = [
    ("1", "KYIV HIT AGAIN", "strike",
     "Russian strikes kill 8 more in Kyiv; a shopping centre is hit on the "
     "third day of raids. 36 wounded in the capital. (AFP)"),
    ("2", "BLAST AT NUCLEAR CENTRE", "blast",
     "5 dead at Russia's main nuclear arms centre in Sarov; officials say "
     "no radiation leak. IAEA informed. (AP)"),
    ("3", "BERLIN ANSWERS", "berlin",
     "Germany summons Russia's envoy over the embassy strike and sends more "
     "IRIS-T air-defence missiles to Kyiv. (AFP)"),
    ("4", "KIM GOES HOME", "kim",
     "Kim Jong Un ends his state visit to China; Xi says Beijing and "
     "Pyongyang will tighten ties. (AFP)"),
    ("5", "RBI HIKES TO 6%", "bank",
     "India's central bank lifts its repo rate 50bp to 6% to tame "
     "inflation. (RBI)"),
    ("6", "BITCOIN SLIDES", "coin",
     "Bitcoin tumbles about 14% as an encryption-security alert dents "
     "sentiment across crypto. (Reuters)"),
    ("7", "KENNEDY CENTRE RULING", "dome",
     "A judge lets Trump close the Kennedy Center but blocks demolition for "
     "now. (AP)"),
    ("8", "EPSTEIN FILES BILL", "scroll",
     "The Senate passes a bill letting states and victims sue for the "
     "Epstein files; it goes to Trump. (AP)"),
    ("9", "JET OVER HAVANA", "plane",
     "Cuba condemns a 'flagrant' airspace violation after a military jet "
     "flies over Havana. (AFP)"),
    ("10", "GAZA FLOODS", "waves",
     "Winter rain floods displacement camps in Gaza; a child dies as the UN "
     "raises the alarm. (UN)"),
    ("11", "CHESS: GAME 9 DRAW", "chess",
     "Gukesh draws Game 9 of the World Chess Championship in Geneva; "
     "Sindarov still leads by two points."),
    ("12", "FOUR CHEETAH CUBS", "paw",
     "A Botswana-born cheetah gives birth to four cubs at Kuno; India's "
     "total reaches 66. (PIB)"),
]

TIMELINE = [
    ("02:30", "Court lets Fort Hood execution proceed"),
    ("04:30", "RBI lifts repo rate 50bp to 6%"),
    ("08:00", "Sarov blast: 5 dead, no radiation leak"),
    ("12:00", "Kyiv hit again; Berlin summons envoy"),
    ("16:00", "Kim returns after China state visit"),
    ("21:00", "Senate passes Epstein-files bill"),
]

ALSO = ("ALSO TODAY:  Flu surges across the US  ·  Ex-Trump adviser John "
        "Bolton jailed for 6 months  ·  Grenade attack wounds 3 soldiers in "
        "Lebanon  ·  Vance meets Qatari and Emirati officials on Iran  ·  "
        "Haiti opens a new public hospital  ·  4 Texas deputies wounded in "
        "a Houston standoff")


# ------------------------------------------------------------------- render
def render():
    cv = Canvas(W, H, PAPER)
    cv.rect_outline(0, 0, W, H, INK, 3)

    # ---- masthead ---------------------------------------------------
    cv.filled_circle(52, 50, 26, SEA)
    cv.polyline([(52, 24), (52, 76)], NAVY, 1.5)
    cv.polyline([(26, 50), (78, 50)], NAVY, 1.5)
    cv.polyline([(34, 30), (40, 50), (34, 70)], NAVY, 1.5)
    cv.polyline([(70, 30), (64, 50), (70, 70)], NAVY, 1.5)
    draw_text(cv, 512, 8, "SATURDAY 5 DECEMBER 2026", 15, RED, width=2.0,
              align="center", tracking=1.0)
    draw_text(cv, 512, 30, "THE WORLD IN ONE PAGE", 44, INK, width=3.2,
              align="center", tracking=1.5)
    hline(cv, 100, 924, 79, INK, 2)
    draw_text(cv, 512, 87, "WORLD NEWS  -  EVERY STORY ON THIS PAGE HAPPENED ON 5 DECEMBER 2026",
              10, GREY, width=1.4, align="center")

    # ---- headline zone ----------------------------------------------
    x0, y0 = 8, 96
    draw_text(cv, x0 + 4, y0 + 4, "RUSSIA'S WAR:", 50, INK, width=3.2)
    draw_text(cv, x0 + 4, y0 + 58, "A DEADLY DAY", 50, RED, width=3.2)
    sub = ("Kyiv struck again - 8 killed; a blast at Russia's nuclear arms "
           "centre kills 5; Berlin summons Moscow's envoy.")
    yy = y0 + 118
    for ln in wrap_text(sub, 15, 640):
        draw_text(cv, x0 + 4, yy, ln, 15, INK, width=1.9)
        yy += 20
    # skyline scene under the subhead
    draw_skyline(cv, x0 + 4, y0 + 164, x0 + 648, y0 + 200, INK)

    # ---- headline chart ----------------------------------------------
    cx0, cy0, cx1, cy1 = 668, 100, 1016, 296
    cv.rect_outline(cx0, cy0, cx1, cy1, INK, 2)
    draw_text(cv, (cx0 + cx1) // 2, cy0 + 8, "LIVES LOST IN THE DAY'S NEWS",
              13, INK, width=1.8, align="center")
    hline(cv, cx0 + 10, cx1 - 10, cy0 + 28, LIGHT_LINE, 1)
    bars = [("KYIV STRIKES", 8, CHART_A), ("SAROV BLAST", 5, CHART_B),
            ("GAZA FLOODS", 1, CHART_C), ("TEXAS STANDOFF", 1, CHART_D)]
    maxv, bar_max = 8, 210
    by = cy0 + 38
    for label, val, col in bars:
        draw_text(cv, cx0 + 12, by, label, 11, INK, width=1.5)
        draw_text(cv, cx1 - 12, by, str(val), 13, col, width=1.8, align="right")
        cv.fill_rect(cx0 + 12, by + 15, cx0 + 12 + int(bar_max * val / maxv),
                     by + 27, col)
        by += 36
    draw_text(cv, (cx0 + cx1) // 2, cy1 - 14, "Sources: AFP, AP, UN - 5 Dec 2026",
              9, GREY, width=1.3, align="center")

    # ---- map + numbers -----------------------------------------------
    mx0, my0, mx1, my1 = 8, 304, 648, 506
    cv.rect_outline(mx0, my0, mx1, my1, INK, 2)
    draw_map(cv, mx0 + 2, my0 + 22, mx1 - 2, my1 - 2)
    draw_text(cv, mx0 + 10, my0 + 5, "WHERE IT HAPPENED", 13, INK, width=1.8)
    draw_text(cv, mx1 - 10, my0 + 5, "PINS MATCH THE BRIEFS BELOW", 10, GREY,
              width=1.3, align="right")

    nx0, ny0, nx1, ny1 = 656, 304, 1016, 506
    cv.rect_outline(nx0, ny0, nx1, ny1, INK, 2)
    draw_text(cv, (nx0 + nx1) // 2, ny0 + 6, "THE DAY IN NUMBERS", 14, INK,
              width=1.9, align="center")
    hline(cv, nx0 + 10, nx1 - 10, ny0 + 28, LIGHT_LINE, 1)
    stats = [("8", "KILLED IN KYIV STRIKES", RED),
             ("5", "DEAD IN SAROV BLAST", NAVY),
             ("+50bp", "RBI RATE HIKE, TO 6%", INK),
             ("-14%", "BITCOIN SLIDE", INK)]
    sy = ny0 + 36
    for num, lab, col in stats:
        draw_text(cv, nx0 + 16, sy, num, 30, col, width=2.6)
        for i, ln in enumerate(wrap_text(lab, 12, 200)):
            draw_text(cv, nx0 + 150, sy + 4 + i * 15, ln, 12, INK, width=1.6)
        sy += 40
    draw_text(cv, nx0 + 16, ny1 - 14, "62 DEAD IN PAPUA UNREST WERE REPORTED 4 DEC",
              9, GREY, width=1.2)

    # ---- briefs -------------------------------------------------------
    bx0, by0 = 8, 514
    col_w, row_h = 330, 90
    for i, (num, title, kind, body) in enumerate(BRIEFS):
        col, row = i % 3, i // 3
        px = bx0 + col * (col_w + 9)
        py = by0 + row * (row_h + 8)
        cv.rect_outline(px, py, px + col_w, py + row_h, LIGHT_LINE, 1)
        cv.filled_circle(px + 14, py + 13, 9, RED)
        draw_text(cv, px + 14, py + 6.5, num, 12, WHITE, width=1.9,
                  align="center")
        draw_text(cv, px + 28, py + 5, title, 13, INK, width=1.7)
        hline(cv, px + 28, px + col_w - 8, py + 22, LIGHT_LINE, 1)
        pict(cv, kind, px + 8, py + 30)
        lines = wrap_text(body, 11.5, col_w - 56)
        yy = py + 28
        for ln in lines[:4]:
            draw_text(cv, px + 46, yy, ln, 11.5, INK, width=1.5)
            yy += 14

    # ---- timeline ------------------------------------------------------
    tx0, ty0, tx1, ty1 = 8, 900, 1016, 972
    cv.rect_outline(tx0, ty0, tx1, ty1, INK, 2)
    draw_text(cv, tx0 + 10, ty0 + 5, "THE DAY AS IT BROKE - UTC", 12, INK,
              width=1.7)
    hline(cv, tx0 + 10, tx1 - 10, ty0 + 40, INK, 2)
    slot = (tx1 - tx0 - 20) / len(TIMELINE)
    for i, (t, ev) in enumerate(TIMELINE):
        sx = tx0 + 10 + i * slot
        cv.filled_circle(sx + 8, ty0 + 40, 4, RED)
        draw_text(cv, sx + 8, ty0 + 24, t, 11, RED, width=1.6, align="center")
        yy = ty0 + 48
        for ln in wrap_text(ev, 9.5, slot - 14):
            draw_text(cv, sx + 2, yy, ln, 9.5, INK, width=1.3)
            yy += 11

    # ---- footer ---------------------------------------------------------
    yy = 978
    for ln in wrap_text(ALSO, 10.5, 1000):
        draw_text(cv, 512, yy, ln, 10.5, INK, width=1.4, align="center")
        yy += 13
    hline(cv, 100, 924, 1004, INK, 2)
    draw_text(cv, 512, 1008, "SOURCES: AP, AFP, BBC, REUTERS, UN, RBI, PIB  -  ALL SCENES DRAWN, NOT PHOTOGRAPHS",
              10, GREY, width=1.3, align="center")
    return cv


def main():
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    cv = render()
    data = cv.to_png()
    with open(os.path.join(outdir, "entry.png"), "wb") as f:
        f.write(data)


if __name__ == "__main__":
    main()
