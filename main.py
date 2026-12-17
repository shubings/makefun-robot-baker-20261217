"""A tiny earnest kitchen robot proudly holding a lopsided sourdough loaf.

Deterministic PIL illustration, drawn at 2x and downscaled to a crisp
1024x1024 PNG. No network, no randomness beyond a fixed seed.
Writes $MAKEFUN_OUTPUT_DIR/entry.png, else /output/entry.png, else ./entry.png.
"""

import math
import os
import random

from PIL import Image, ImageDraw, ImageFont

S = 2  # supersampling factor
W = H = 1024 * S

CREAM = (252, 240, 214)
WALL = (250, 226, 185)
TEAL = (64, 166, 160)
TEAL_D = (38, 112, 112)
MINT = (168, 224, 210)
INK = (43, 42, 54)
CRUST = (196, 116, 52)
CRUST_D = (150, 76, 34)
CRUMB = (244, 196, 122)
FLOUR = (255, 252, 244)
CORAL = (240, 101, 84)
WOOD = (166, 106, 66)
WOOD_D = (128, 78, 46)


def sc(box):
    return [v * S for v in box]


def font(size):
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ):
        try:
            return ImageFont.truetype(path, size * S)
        except OSError:
            continue
    return ImageFont.load_default()


def loaf_points(cx, cy, rx, ry, tilt_deg):
    """A deliberately lopsided loaf outline: one huge bulge, one droopy end."""
    pts = []
    tilt = math.radians(tilt_deg)
    for i in range(72):
        a = 2 * math.pi * i / 72
        # Asymmetry: swell the upper-left, pinch and droop the lower-right.
        bulge = 1.0 + 0.46 * max(0.0, math.cos(a - 2.5)) - 0.22 * max(0.0, math.cos(a + 0.5))
        x = rx * bulge * math.cos(a)
        y = ry * bulge * math.sin(a) + 52 * max(0.0, math.cos(a)) ** 2  # right end sags hard
        pts.append((cx + x * math.cos(tilt) - y * math.sin(tilt),
                    cy + x * math.sin(tilt) + y * math.cos(tilt)))
    return [(x * S, y * S) for x, y in pts]


def draw():
    img = Image.new("RGB", (W, H), WALL)
    d = ImageDraw.Draw(img, "RGBA")

    # --- kitchen backdrop: arch window, shelf, hanging pans (kept quiet) ---
    d.rounded_rectangle(sc([70, 60, 954, 880]), 60 * S, fill=CREAM)
    d.rounded_rectangle(sc([120, 110, 420, 470]), 150 * S, fill=(196, 228, 232))
    d.ellipse(sc([300, 150, 390, 240]), fill=(252, 209, 102))  # morning sun
    d.line(sc([270, 110, 270, 470]), fill=FLOUR, width=14 * S)
    d.line(sc([120, 300, 420, 300]), fill=FLOUR, width=14 * S)
    d.rectangle(sc([620, 210, 900, 232]), fill=WOOD)
    for x, c in ((660, CORAL), (735, TEAL), (810, (244, 178, 80))):
        d.rounded_rectangle(sc([x, 140, x + 52, 212]), 10 * S, fill=c)
        d.rectangle(sc([x + 4, 128, x + 48, 144]), fill=INK)
    d.line(sc([700, 300, 700, 340]), fill=INK, width=6 * S)
    d.ellipse(sc([648, 340, 752, 444]), fill=(90, 96, 110), outline=INK, width=6 * S)
    d.ellipse(sc([678, 370, 722, 414]), fill=(140, 148, 162))

    # --- counter ---
    d.rectangle(sc([0, 852, 1024, 1024]), fill=WOOD)
    d.rectangle(sc([0, 852, 1024, 884]), fill=WOOD_D)
    for x in range(60, 1024, 170):
        d.line(sc([x, 900, x + 90, 900]), fill=WOOD_D, width=5 * S)

    # --- the loaf, held high and far too big for its baker ---
    d.polygon(loaf_points(512, 300, 330, 185, -7), fill=CRUST, outline=CRUST_D, width=10 * S)
    d.polygon(loaf_points(478, 282, 272, 140, -7), fill=CRUMB)
    # scored slashes, following the tilt, one sliding off the droopy end
    for i, (x, y, ln) in enumerate(((330, 250, 120), (470, 218, 140), (612, 232, 110), (724, 300, 70))):
        d.line(sc([x, y, x + ln, y - 34]), fill=FLOUR, width=17 * S)
        d.line(sc([x, y + 8, x + ln, y - 26]), fill=CRUST_D, width=6 * S)
    # flour handprint slapped on the crust
    d.ellipse(sc([560, 330, 632, 402]), fill=(255, 252, 244, 215))
    for fx, fy in ((566, 306), (592, 296), (618, 302), (640, 320)):
        d.ellipse(sc([fx, fy, fx + 22, fy + 40]), fill=(255, 252, 244, 215))
    # one extra dough lobe drooping off the low end, about to flop over
    d.ellipse(sc([700, 356, 846, 492]), fill=CRUST, outline=CRUST_D, width=9 * S)
    d.ellipse(sc([726, 378, 822, 468]), fill=CRUMB)
    d.line(sc([742, 420, 806, 398]), fill=FLOUR, width=13 * S)
    # steam curls
    for x in (360, 512, 660):
        pts = [(x + 26 * math.sin(t / 38.0), 128 - t) for t in range(0, 96, 6)]
        d.line([(px * S, py * S) for px, py in pts], fill=(255, 255, 255, 200), width=11 * S)

    # --- robot arms stretched up under the loaf ---
    for side in (-1, 1):
        shoulder = (512 + side * 128, 700)
        hand = (512 + side * 238, 468)
        d.line([shoulder[0] * S, shoulder[1] * S, hand[0] * S, hand[1] * S],
               fill=TEAL_D, width=44 * S)
        d.ellipse(sc([hand[0] - 42, hand[1] - 42, hand[0] + 42, hand[1] + 42]),
                  fill=MINT, outline=TEAL_D, width=7 * S)
        for f in (-1, 0, 1):  # three stubby fingers gripping the crust
            d.line(sc([hand[0] + f * 24, hand[1] - 30, hand[0] + f * 34, hand[1] - 72]),
                   fill=MINT, width=17 * S)

    # --- body with apron ---
    d.rounded_rectangle(sc([392, 660, 632, 880]), 70 * S, fill=TEAL, outline=TEAL_D, width=8 * S)
    d.rounded_rectangle(sc([440, 700, 584, 880]), 36 * S, fill=FLOUR)
    d.rectangle(sc([440, 700, 584, 736]), fill=CORAL)
    # proper little heart badge on the apron pocket
    d.ellipse(sc([484, 782, 516, 814]), fill=CORAL)
    d.ellipse(sc([508, 782, 540, 814]), fill=CORAL)
    d.polygon([(488 * S, 802 * S), (536 * S, 802 * S), (512 * S, 842 * S)], fill=CORAL)
    # little feet on tiptoe, straining under the weight
    for side in (-1, 1):
        d.rounded_rectangle(sc([512 + side * 92 - 52, 880, 512 + side * 92 + 52, 922]),
                            24 * S, fill=INK)
    # wobble / strain marks at the knees
    for x, y in ((356, 820), (668, 820), (340, 760), (684, 760)):
        d.arc(sc([x - 26, y - 26, x + 26, y + 26]), 300, 60, fill=CORAL, width=8 * S)

    # --- head: big, earnest, eyes up at the loaf ---
    d.rounded_rectangle(sc([352, 452, 672, 700]), 96 * S, fill=MINT, outline=TEAL_D, width=9 * S)
    d.rounded_rectangle(sc([384, 486, 640, 668]), 72 * S, fill=(240, 250, 246))
    for side in (-1, 1):  # ear dials
        d.ellipse(sc([512 + side * 168 - 34, 548, 512 + side * 168 + 34, 616]),
                  fill=CORAL, outline=TEAL_D, width=7 * S)
    # tilted chef hat, sliding off
    hat = Image.new("RGBA", (340 * S, 220 * S), (0, 0, 0, 0))
    hd = ImageDraw.Draw(hat)
    for box in ([30, 60, 180, 180], [110, 20, 260, 170], [190, 66, 320, 186]):
        hd.ellipse([v * S for v in box], fill=FLOUR, outline=(214, 205, 190), width=6 * S)
    hd.rounded_rectangle([52 * S, 140 * S, 300 * S, 206 * S], 26 * S,
                         fill=FLOUR, outline=(214, 205, 190), width=6 * S)
    img.paste(hat.rotate(-16, resample=Image.BICUBIC, expand=True), (330 * S, 330 * S), hat.rotate(-16, resample=Image.BICUBIC, expand=True))
    d = ImageDraw.Draw(img, "RGBA")
    # eyes looking up, proud and slightly panicked
    for side in (-1, 1):
        ex = 512 + side * 74
        d.ellipse(sc([ex - 46, 520, ex + 46, 612]), fill=(255, 255, 255), outline=INK, width=6 * S)
        d.ellipse(sc([ex - 20, 522, ex + 20, 568]), fill=INK)
        d.ellipse(sc([ex - 8, 528, ex + 8, 544]), fill=(255, 255, 255))
        d.arc(sc([ex - 52, 492, ex + 52, 552]), 200, 330, fill=INK, width=10 * S)  # raised brow
    # open delighted mouth + rosy cheeks
    d.pieslice(sc([468, 596, 556, 680]), 0, 180, fill=INK)
    d.pieslice(sc([488, 632, 536, 672]), 0, 180, fill=CORAL)
    for side in (-1, 1):
        d.ellipse(sc([512 + side * 128 - 34, 606, 512 + side * 128 + 34, 650]),
                  fill=(248, 150, 140, 190))

    # sweat drops flying off: this loaf is heavier than it looks
    for x, y, flip in ((300, 520, -1), (724, 520, 1), (322, 612, -1)):
        d.polygon([(x * S, (y - 34) * S), ((x - 18) * S, (y + 16) * S),
                   ((x + 18) * S, (y + 16) * S)], fill=(110, 190, 235))
        d.ellipse(sc([x - 18, y - 2, x + 18, y + 34]), fill=(110, 190, 235))

    # --- flour dust everywhere: on the robot, in the air, on the counter ---
    rng = random.Random(20261217)
    for _ in range(150):
        x, y = rng.uniform(180, 850), rng.uniform(380, 900)
        r = rng.uniform(3, 11)
        d.ellipse(sc([x - r, y - r, x + r, y + r]), fill=(255, 252, 244, rng.randint(120, 235)))
    for _ in range(26):  # bigger smears on head and apron
        x, y = rng.uniform(380, 650), rng.uniform(470, 860)
        r = rng.uniform(10, 26)
        d.ellipse(sc([x - r, y - r * 0.6, x + r, y + r * 0.6]), fill=(255, 252, 244, 165))
    d.ellipse(sc([250, 884, 470, 930]), fill=(255, 252, 244, 200))  # spilled flour pile
    d.ellipse(sc([600, 892, 790, 928]), fill=(255, 252, 244, 170))
    # rolling pin abandoned on the counter
    d.rounded_rectangle(sc([96, 918, 330, 962]), 22 * S, fill=CRUMB, outline=WOOD_D, width=6 * S)
    d.rounded_rectangle(sc([60, 930, 100, 950]), 10 * S, fill=WOOD_D)
    d.rounded_rectangle(sc([326, 930, 366, 950]), 10 * S, fill=WOOD_D)

    return img.resize((1024, 1024), Image.LANCZOS)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, "entry.png")
        draw().save(path, "PNG", optimize=True)
    except OSError:
        draw().save("entry.png", "PNG", optimize=True)


if __name__ == "__main__":
    main()
