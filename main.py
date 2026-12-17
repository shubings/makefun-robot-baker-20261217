#!/usr/bin/env python3
"""Flour-dusted robot baker hoisting a comically lopsided loaf.

Pure standard library only (the grading sandbox has no PIL): shapes are
rasterised into an RGB buffer at double size, box-downsampled to
1024x1024, and encoded as PNG via zlib/struct. Deterministic, offline.
Output: $MAKEFUN_OUTPUT_DIR/entry.png, else /output/entry.png,
else ./entry.png.
"""
import math
import os
import random
import struct
import zlib

SS = 2
SIDE = 1024
DEV = SIDE * SS


def C(hexstr):
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Painter:
    """Tiny shape rasteriser working in logical 1024x1024 coordinates."""

    def __init__(self):
        self.buf = bytearray(DEV * DEV * 3)
        self._tables = {}

    def _span(self, row, x_lo, x_hi, col, alpha=1.0):
        if row < 0 or row >= DEV:
            return
        x_lo = max(0, int(x_lo))
        x_hi = min(DEV - 1, int(x_hi))
        if x_hi < x_lo:
            return
        start = (row * DEV + x_lo) * 3
        n = x_hi - x_lo + 1
        if alpha >= 0.999:
            self.buf[start:start + 3 * n] = bytes(col) * n
            return
        for ch in range(3):
            key = (col[ch], round(alpha, 3))
            table = self._tables.get(key)
            if table is None:
                src, a = key
                table = bytes(round(src * a + d * (1 - a)) for d in range(256))
                self._tables[key] = table
            seg = slice(start + ch, start + ch + 3 * n, 3)
            self.buf[seg] = bytes(self.buf[seg]).translate(table)

    def rect(self, x, y, w, h, col, alpha=1.0):
        for row in range(int(y * SS), int((y + h) * SS)):
            self._span(row, x * SS, (x + w) * SS - 1, col, alpha)

    def vgrad(self, y0, y1, top, bottom):
        rows = max(1, int((y1 - y0) * SS))
        for i in range(rows):
            self._span(int(y0 * SS) + i, 0, DEV - 1,
                       mix(top, bottom, i / max(1, rows - 1)))

    def ellipse(self, cx, cy, rx, ry, col, alpha=1.0):
        for row in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            t = (row / SS - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self._span(row, (cx - dx) * SS, (cx + dx) * SS - 1, col, alpha)

    def circle(self, cx, cy, r, col, alpha=1.0):
        self.ellipse(cx, cy, r, r, col, alpha)

    def poly(self, pts, col, alpha=1.0):
        ys = [p[1] for p in pts]
        n = len(pts)
        for row in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            y = row / SS
            hits = []
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    hits.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            hits.sort()
            for i in range(0, len(hits) - 1, 2):
                self._span(row, hits[i] * SS, hits[i + 1] * SS - 1, col, alpha)

    def rrect(self, x, y, w, h, r, col, alpha=1.0):
        self.rect(x + r, y, w - 2 * r, h, col, alpha)
        self.rect(x, y + r, w, h - 2 * r, col, alpha)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.circle(cx, cy, r, col, alpha)

    def stroke(self, x1, y1, x2, y2, w, col, alpha=1.0):
        steps = max(1, int(math.hypot(x2 - x1, y2 - y1) / max(1.0, w * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, col, alpha)

    def path(self, pts, w, col, alpha=1.0):
        for i in range(len(pts) - 1):
            self.stroke(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                        w, col, alpha)

    def arc(self, cx, cy, r, a0, a1, w, col, alpha=1.0, ry=None):
        ry = r if ry is None else ry
        steps = max(8, int(abs(a1 - a0) * max(r, ry) / max(1.0, w * 0.35)))
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            p = (cx + math.cos(a) * r, cy + math.sin(a) * ry)
            if prev is not None:
                self.stroke(prev[0], prev[1], p[0], p[1], w, col, alpha)
            prev = p

    def ring(self, cx, cy, r, w, col, alpha=1.0, ry=None):
        self.arc(cx, cy, r, 0, math.tau, w, col, alpha, ry=ry)

    def curve(self, p0, p1, p2, w, col, alpha=1.0):
        prev = p0
        for i in range(1, 41):
            t = i / 40
            p = ((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
                 (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1])
            self.stroke(prev[0], prev[1], p[0], p[1], w, col, alpha)
            prev = p

    def tilted_ellipse(self, cx, cy, rx, ry, tilt, col, alpha=1.0, wobble=0.0):
        """Ellipse rotated by `tilt` radians; wobble makes it lopsided."""
        pts = []
        for i in range(72):
            a = i * math.tau / 72
            squash = 1.0 + wobble * math.sin(3 * a + 0.7)
            lx, ly = math.cos(a) * rx * squash, math.sin(a) * ry * squash
            pts.append((cx + lx * math.cos(tilt) - ly * math.sin(tilt),
                        cy + lx * math.sin(tilt) + ly * math.cos(tilt)))
        self.poly(pts, col, alpha)
        return pts

    def speckle(self, x0, y0, x1, y1, count, cols, seed, rmax=3.0, alpha=0.55):
        rng = random.Random(seed)
        for _ in range(count):
            self.circle(rng.uniform(x0, x1), rng.uniform(y0, y1),
                        rng.uniform(0.8, rmax),
                        cols[rng.randrange(len(cols))], alpha)

    def save(self, path):
        raw = bytearray()
        buf = self.buf
        for y in range(SIDE):
            raw.append(0)
            r0 = (2 * y) * DEV * 3
            r1 = (2 * y + 1) * DEV * 3
            for x in range(SIDE):
                i0 = r0 + 6 * x
                i1 = r1 + 6 * x
                raw.append((buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2)
                raw.append((buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4]) >> 2)
                raw.append((buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5]) >> 2)

        def chunk(tag, data):
            return (struct.pack(">I", len(data)) + tag + data
                    + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", struct.pack(">IIBBBBB", SIDE, SIDE, 8, 2, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
               + chunk(b"IEND", b""))
        folder = os.path.dirname(path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(png)
        return len(png)


# ---------------------------------------------------------------- scene ---
def puff(p, x, y, s, col):
    for dx, dy, r in ((-34, 8, 26), (0, -8, 36), (36, 10, 27), (2, 14, 30)):
        p.circle(x + dx * s, y + dy * s, r * s, col)


def jar(p, x, y, col, lid):
    p.rrect(x - 26, y - 58, 52, 62, 12, col)
    p.rrect(x - 30, y - 72, 60, 18, 8, lid)
    p.rrect(x - 16, y - 44, 12, 34, 6, C("#ffffff"), alpha=0.45)


def draw():
    p = Painter()
    # warm bakery wall with faint tiles, checkered floor
    p.vgrad(0, 806, C("#ffedc9"), C("#ffd9a3"))
    for x in range(64, 1024, 128):
        p.stroke(x, 0, x, 806, 3, C("#f2c184"), alpha=0.5)
    for y in range(96, 806, 128):
        p.stroke(0, y, 1024, y, 3, C("#f2c184"), alpha=0.5)
    p.rect(0, 800, 1024, 224, C("#b96a42"))
    for row in range(3):
        y = 800 + row * 76
        for col in range(8):
            if (row + col) % 2 == 0:
                p.poly([(col * 140 - row * 18, y), ((col + 1) * 140 - row * 18, y),
                        ((col + 1) * 140 - (row + 1) * 18, y + 76),
                        (col * 140 - (row + 1) * 18, y + 76)], C("#f7dfba"))
    p.rect(0, 792, 1024, 14, C("#9c5533"))
    # bunting in the top corners
    for i in range(6):
        x = 26 + i * 62
        p.poly([(x, 18 + i * 7), (x + 52, 24 + i * 7), (x + 26, 78 + i * 7)],
               [C("#e85d47"), C("#2fa8a0"), C("#ffd34d")][i % 3])
        x = 972 - i * 62
        p.poly([(x, 18 + i * 7), (x - 52, 24 + i * 7), (x - 26, 78 + i * 7)],
               [C("#2fa8a0"), C("#ffd34d"), C("#e85d47")][i % 3])
    # side shelves with jars and a spare mini loaf
    for sx in (118, 906):
        p.rrect(sx - 96, 512, 192, 18, 8, C("#9c5533"))
        p.poly([(sx - 76, 530), (sx - 52, 530), (sx - 76, 566)], C("#7c4025"))
        p.poly([(sx + 76, 530), (sx + 52, 530), (sx + 76, 566)], C("#7c4025"))
    jar(p, 66, 512, C("#f6c9d8"), C("#c95f7e"))
    jar(p, 140, 512, C("#bfe9f7"), C("#2f7ea8"))
    p.tilted_ellipse(212, 486, 52, 30, -0.12, C("#d98a3d"))
    p.stroke(188, 472, 206, 492, 6, C("#f7dfba"))
    p.stroke(216, 466, 234, 486, 6, C("#f7dfba"))
    jar(p, 852, 512, C("#ffe3a3"), C("#d98a3d"))
    jar(p, 928, 512, C("#cdeac0"), C("#5d8a4a"))
    # hanging whisk and ladle
    p.stroke(96, 150, 96, 218, 8, C("#8a97a5"))
    for dx in (-22, 0, 22):
        p.curve((96, 218), (96 + dx * 1.7, 262), (96, 306), 6, C("#aab6c2"))
    p.stroke(930, 150, 930, 244, 9, C("#8a97a5"))
    p.ellipse(930, 282, 34, 42, C("#c3cedb"))
    p.ellipse(930, 276, 24, 32, C("#eef3f8"))

    # ---- robot arms reaching up (behind bread and head) ----
    metal, dark = C("#57b8ad"), C("#2c7a72")
    p.path([(382, 648), (300, 500), (322, 316)], 44, dark)
    p.path([(382, 648), (300, 500), (322, 316)], 30, metal)
    p.path([(626, 648), (724, 486), (736, 292)], 44, dark)
    p.path([(626, 648), (724, 486), (736, 292)], 30, metal)
    for x, y in ((300, 500), (724, 486)):
        p.circle(x, y, 30, C("#ffd34d"))
        p.circle(x, y, 13, C("#c98a1e"))
    # wobble motion arcs by the raised arms
    for x, y, a0 in ((252, 392, 2.4), (786, 368, -0.4)):
        p.arc(x, y, 46, a0, a0 + 1.5, 8, C("#c98a5e"), alpha=0.8)
        p.arc(x, y, 70, a0 + 0.2, a0 + 1.3, 8, C("#c98a5e"), alpha=0.55)

    # ---- the enormous lopsided loaf, tilted, bigger than the robot ----
    p.tilted_ellipse(548, 196, 356, 146, -0.15, C("#a85f24"), wobble=0.05)
    p.tilted_ellipse(542, 186, 348, 140, -0.15, C("#e09a45"), wobble=0.05)
    p.tilted_ellipse(520, 150, 300, 102, -0.15, C("#eda856"), wobble=0.04)
    p.tilted_ellipse(452, 118, 190, 56, -0.15, C("#f7c274"), alpha=0.9)
    # deep scoring slashes, following the tilt
    for cx, cy in ((330, 150), (468, 128), (606, 108), (736, 92)):
        p.curve((cx - 52, cy + 26), (cx, cy - 22), (cx + 58, cy - 34),
                17, C("#b96f2a"))
        p.curve((cx - 46, cy + 20), (cx, cy - 18), (cx + 52, cy - 30),
                9, C("#ffe3ae"))
    # flour dusting and sesame-ish speckles on the crust
    p.speckle(280, 70, 820, 250, 150, [C("#fff3d0"), C("#ffffff")], 5, 4.2, 0.5)
    p.speckle(300, 90, 800, 260, 70, [C("#b96f2a")], 9, 3.0, 0.45)
    puff(p, 238, 268, 0.85, C("#ffffff"))
    puff(p, 838, 214, 0.75, C("#ffffff"))
    # little hands gripping the underside, fingers splayed
    for hx, hy in ((322, 310), (736, 286)):
        p.circle(hx, hy, 34, C("#ffd34d"))
        for dx in (-26, -9, 9, 26):
            p.stroke(hx + dx, hy - 8, hx + dx * 1.25, hy - 44, 15, C("#ffd34d"))
        p.circle(hx, hy, 15, C("#c98a1e"))

    # ---- robot body ----
    p.ellipse(504, 948, 250, 34, C("#8a4a2a"), alpha=0.55)   # ground shadow
    # legs: one planted wheel, one slipping sideways
    p.stroke(452, 838, 440, 918, 34, dark)
    p.circle(438, 934, 40, C("#37424e"))
    p.circle(438, 934, 22, C("#8a97a5"))
    p.circle(438, 934, 9, C("#ffd34d"))
    p.path([(566, 838), (656, 884), (724, 872)], 32, dark)
    p.ellipse(752, 872, 52, 30, C("#37424e"))
    p.ellipse(752, 864, 36, 18, C("#8a97a5"))
    for i in range(3):   # skid marks
        p.arc(700 + i * 34, 922, 30, 3.4, 5.6, 7, C("#ffffff"), alpha=0.75)
    # torso with rivets and a control panel peeking over the apron
    p.rrect(372, 606, 264, 252, 56, dark)
    p.rrect(384, 616, 240, 232, 48, metal)
    p.ellipse(452, 672, 62, 40, C("#8fd8cf"), alpha=0.8)
    for x, y in ((404, 640), (604, 640), (404, 824), (604, 824)):
        p.circle(x, y, 8, C("#2c7a72"))
    p.rrect(452, 632, 104, 40, 16, C("#23404a"))
    for i, col in enumerate((C("#e85d47"), C("#ffd34d"), C("#7ee787"))):
        p.circle(478 + i * 28, 652, 10, col)
    # flour-splattered apron with a pocket and a stitched heart
    p.poly([(428, 690), (580, 690), (606, 848), (402, 848)], C("#fff6ec"))
    p.path([(428, 690), (402, 848), (606, 848), (580, 690)], 7, C("#e3cdb2"))
    p.stroke(446, 690, 420, 632, 14, C("#fff6ec"))
    p.stroke(562, 690, 590, 632, 14, C("#fff6ec"))
    p.rrect(462, 764, 84, 62, 14, C("#f7e8d2"))
    p.stroke(462, 786, 546, 786, 6, C("#e3cdb2"))
    hx, hy = 504, 728
    p.circle(hx - 17, hy - 8, 18, C("#e85d47"))
    p.circle(hx + 17, hy - 8, 18, C("#e85d47"))
    p.poly([(hx - 33, hy), (hx + 33, hy), (hx, hy + 40)], C("#e85d47"))
    p.speckle(420, 700, 596, 840, 90, [C("#ffffff")], 21, 4.0, 0.85)

    # ---- head ----
    p.rrect(486, 584, 36, 34, 10, dark)                       # neck
    p.circle(344, 500, 34, C("#ffd34d"))                      # ear dials
    p.circle(344, 500, 17, C("#c98a1e"))
    p.circle(664, 500, 34, C("#ffd34d"))
    p.circle(664, 500, 17, C("#c98a1e"))
    p.rrect(352, 388, 304, 222, 64, dark)
    p.rrect(364, 398, 280, 202, 56, C("#a8e0d8"))
    p.ellipse(448, 448, 84, 46, C("#d8f4ef"), alpha=0.85)
    # face screen
    p.rrect(398, 438, 212, 128, 44, C("#23404a"))
    # left eye wide and looking up at the loaf; right eye squinting
    p.ellipse(456, 492, 34, 40, C("#ffffff"))
    p.circle(462, 474, 16, C("#23404a"))
    p.circle(467, 468, 5.5, C("#ffffff"))
    p.arc(552, 492, 30, 3.35, 6.05, 11, C("#ffffff"))
    p.circle(552, 486, 9, C("#ffffff"))
    # raised worried brows, tiny o mouth, blush
    p.curve((420, 448), (452, 428), (488, 444), 9, C("#ffd34d"))
    p.curve((522, 440), (552, 426), (582, 442), 9, C("#ffd34d"))
    p.ellipse(504, 540, 15, 19, C("#ffffff"))
    p.ellipse(504, 542, 8, 11, C("#23404a"))
    p.circle(424, 534, 17, C("#ffb3c0"), alpha=0.9)
    p.circle(584, 534, 17, C("#ffb3c0"), alpha=0.9)
    # flour all over the face and head
    puff(p, 404, 420, 0.62, C("#ffffff"))
    puff(p, 614, 566, 0.55, C("#ffffff"))
    p.speckle(370, 400, 640, 600, 130, [C("#ffffff")], 33, 4.4, 0.8)
    p.circle(590, 462, 20, C("#ffffff"), alpha=0.92)          # blob on the brow

    # ---- chef hat, sliding down to the right ----
    p.circle(392, 352, 58, C("#f2e4ce"))
    p.circle(478, 322, 74, C("#fffaf0"))
    p.circle(570, 336, 66, C("#fffaf0"))
    p.circle(640, 376, 48, C("#f2e4ce"))
    p.ellipse(462, 300, 52, 30, C("#ffffff"))
    p.poly([(356, 378), (648, 438), (656, 386), (370, 326)], C("#fff6ec"))
    p.poly([(360, 362), (652, 420), (654, 402), (366, 344)], C("#e85d47"))
    p.speckle(380, 270, 650, 420, 70, [C("#ffffff"), C("#f2e4ce")], 41, 4.0, 0.9)
    # antenna poking out from under the hat, star tip wobbling
    p.curve((368, 402), (318, 366), (300, 316), 10, dark)
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        r = 26 if i % 2 == 0 else 12
        pts.append((298 + math.cos(a) * r, 296 + math.sin(a) * r))
    p.poly(pts, C("#ffd34d"))

    # ---- props: flour sack, egg bowl, rolling pin, footprints ----
    p.poly([(96, 952), (118, 824), (226, 824), (248, 952)], C("#e8d3ae"))
    p.poly([(118, 824), (226, 824), (218, 862), (126, 862)], C("#c9a86f"))
    puff(p, 172, 818, 0.95, C("#ffffff"))
    p.circle(172, 906, 30, C("#e85d47"))
    p.tilted_ellipse(172, 906, 20, 12, -0.5, C("#fff6ec"))
    p.speckle(90, 830, 260, 960, 80, [C("#ffffff")], 55, 4.0, 0.8)
    p.ellipse(856, 916, 96, 26, C("#8a4a2a"), alpha=0.5)
    p.poly([(776, 884), (936, 884), (900, 950), (812, 950)], C("#2fa8a0"))
    p.ellipse(856, 884, 80, 22, C("#57b8ad"))
    for ex, ey in ((816, 872), (856, 862), (896, 872)):
        p.ellipse(ex, ey, 26, 32, C("#fff3d0"))
        p.ellipse(ex - 8, ey - 12, 9, 12, C("#ffffff"))
    p.stroke(640, 972, 872, 946, 34, C("#d9a05e"))            # rolling pin
    p.stroke(606, 976, 646, 972, 16, C("#9c5533"))
    p.stroke(866, 947, 906, 942, 16, C("#9c5533"))
    for i in range(5):                                        # floury footprints
        x, y = 286 + i * 52, 986 - (i % 2) * 26
        p.ellipse(x, y, 15, 10, C("#ffffff"), alpha=0.85)
    p.speckle(0, 806, 1024, 1024, 260, [C("#ffffff")], 67, 3.4, 0.55)
    puff(p, 150, 700, 0.7, C("#ffffff"))
    puff(p, 884, 668, 0.6, C("#ffffff"))
    return p


def main():
    env_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    candidates = ([os.path.join(env_dir, "entry.png")] if env_dir else []) + [
        "/output/entry.png", os.path.join(".", "entry.png")]
    last_err = None
    for path in candidates:
        try:
            size = draw().save(path)
        except OSError as err:      # e.g. /output not writable in the sandbox
            last_err = err
            continue
        print(f"wrote {path}: 1024x1024, {size} bytes")
        return
    raise last_err


if __name__ == "__main__":
    main()
