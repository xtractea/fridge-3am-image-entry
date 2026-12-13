#!/usr/bin/env python3
"""The Fridge at 3 A.M. -- one deterministic image, drawn from scratch.

Pure standard library (no Pillow in the grader sandbox): a tiny scanline
rasteriser paints the scene at 2x and box-downsamples it to a 1024x1024 PNG
at $MAKEFUN_OUTPUT_DIR/entry.png (default /output/entry.png). Offline, no
randomness, no clock: every run produces byte-identical output.

The joke, in one frame: the fridge light snaps on and catches the food
mid-meeting -- the milk on guard duty, the cheese chairing with its agenda,
and the cake slice (one bite already missing) pretending it was never
touched. Every pair of eyes is on the viewer.
"""

import math
import os
import struct
import zlib

SIZE = 1024          # final image is SIZE x SIZE
SS = 2               # supersampling factor for anti-aliased edges
W = SIZE * SS


class Canvas:
    """An RGB pixel buffer with scanline shape fills, in 1024-space."""

    def __init__(self):
        self.buf = bytearray(W * W * 3)

    def span(self, y, x0, x1, colour):
        if y < 0 or y >= W:
            return
        x0 = max(0, x0)
        x1 = min(W, x1)
        if x1 <= x0:
            return
        start = (y * W + x0) * 3
        self.buf[start:start + (x1 - x0) * 3] = bytes(colour) * (x1 - x0)

    def rect(self, x, y, w, h, colour):
        for row in range(int(y * SS), int((y + h) * SS)):
            self.span(row, int(x * SS), int((x + w) * SS), colour)

    def ellipse(self, cx, cy, rx, ry, colour):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        for dy in range(-int(ry), int(ry) + 1):
            dx = int(rx * math.sqrt(max(0.0, 1.0 - (dy / ry) ** 2)))
            self.span(int(cy) + dy, int(cx) - dx, int(cx) + dx, colour)

    def circle(self, cx, cy, r, colour):
        self.ellipse(cx, cy, r, r, colour)

    def polygon(self, points, colour):
        pts = [(x * SS, y * SS) for x, y in points]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            hits = []
            for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
                if (y0 <= y < y1) or (y1 <= y < y0):
                    hits.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            hits.sort()
            for i in range(0, len(hits) - 1, 2):
                self.span(y, int(hits[i]), int(hits[i + 1]), colour)

    def line(self, x0, y0, x1, y1, width, colour):
        steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * SS))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                        width / 2, colour)

    def rounded(self, x, y, w, h, r, colour):
        self.rect(x + r, y, w - 2 * r, h, colour)
        self.rect(x, y + r, w, h - 2 * r, colour)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.circle(cx, cy, r, colour)

    def png_bytes(self):
        """Box-downsample SSx and encode a truecolour PNG."""
        raw = bytearray()
        src, stride = self.buf, W * 3
        for y in range(SIZE):
            raw.append(0)  # filter: none
            top = (y * SS) * stride
            for x in range(SIZE):
                o = top + x * SS * 3
                for ch in range(3):
                    total = (src[o + ch] + src[o + 3 + ch]
                             + src[o + stride + ch] + src[o + stride + 3 + ch])
                    raw.append(total // 4)

        def chunk(kind, data):
            body = kind + data
            return (struct.pack(">I", len(data)) + body
                    + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

        ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
                + chunk(b"IEND", b""))


# Palette: cold fridge blues against warm food colours.
INK = (16, 28, 42)
NIGHT = (7, 17, 31)
WALL = (23, 56, 74)
WALL_DEEP = (13, 36, 54)
STEEL = (150, 184, 200)
STEEL_DARK = (84, 118, 138)
LAMP = (255, 236, 170)
CREAM = (250, 243, 222)
WHITE = (255, 255, 255)


def eyes(c, cx, cy, gap=26, r=17, look=(0, 0)):
    """Two startled eyes, pupils aimed at the viewer (or `look`)."""
    for side in (-1, 1):
        ex = cx + side * gap
        c.circle(ex, cy, r, WHITE)
        c.circle(ex, cy, r, WHITE)
        c.circle(ex + look[0], cy + look[1], r * 0.48, INK)
        c.circle(ex + look[0] - 3, cy + look[1] - 4, r * 0.16, WHITE)


def mouth_o(c, cx, cy, r=10):
    c.ellipse(cx, cy, r, r * 1.25, (90, 40, 44))


def backdrop(c):
    c.rect(0, 0, SIZE, SIZE, NIGHT)
    # Fridge cavity with a soft vertical fall-off.
    for i in range(880):
        t = i / 880
        colour = tuple(int(WALL[j] + (WALL_DEEP[j] - WALL[j]) * t)
                       for j in range(3))
        c.rect(92, 72 + i, 840, 1, colour)
    # Side walls in perspective.
    c.polygon([(92, 72), (168, 150), (168, 880), (92, 952)], (10, 30, 46))
    c.polygon([(932, 72), (856, 150), (856, 880), (932, 952)], (10, 30, 46))
    c.polygon([(92, 72), (932, 72), (856, 150), (168, 150)], (18, 46, 64))
    # The lamp that just snapped on, and its cone of light.
    c.ellipse(512, 128, 190, 46, (44, 92, 112))
    c.polygon([(440, 140), (584, 140), (800, 742), (224, 742)],
              (35, 78, 98))
    c.rounded(432, 104, 160, 34, 16, LAMP)
    c.rounded(448, 112, 128, 18, 9, (255, 250, 214))
    # Top shelf with sleepy jars in silhouette.
    for x, w, h, col in ((210, 64, 118, (38, 84, 96)), (292, 52, 92, (52, 66, 88)),
                         (676, 58, 108, (44, 78, 84)), (752, 66, 86, (58, 62, 92))):
        c.rounded(x, 338 - h, w, h, 12, col)
        c.rect(x + 8, 338 - h - 14, w - 16, 16, STEEL_DARK)
    c.rect(168, 338, 688, 14, STEEL)
    c.rect(168, 352, 688, 6, STEEL_DARK)
    # Main shelf the meeting stands on, crisper drawers below.
    c.ellipse(512, 748, 330, 34, (52, 104, 122))
    c.rect(150, 736, 724, 18, STEEL)
    c.rect(150, 754, 724, 8, STEEL_DARK)
    for x in (196, 532):
        c.rounded(x, 792, 296, 132, 18, (19, 48, 66))
        c.rounded(x + 96, 812, 104, 14, 7, STEEL_DARK)
    # Wall clock on the top shelf, hands frozen at exactly 3:00.
    c.circle(512, 262, 58, STEEL_DARK)
    c.circle(512, 262, 50, CREAM)
    for dx, dy in ((0, -40), (40, 0), (0, 40), (-40, 0)):
        c.circle(512 + dx, 262 + dy, 5, INK)
    c.line(512, 262, 512, 226, 8, INK)   # minute hand: straight up
    c.line(512, 262, 540, 262, 10, INK)  # hour hand: on the 3
    c.circle(512, 262, 7, (206, 40, 66))
    # Cold mist pooling on the main shelf and a few frost sparkles.
    for x, y, rx in ((300, 730, 130), (560, 724, 160), (760, 732, 120)):
        c.ellipse(x, y, rx, 13, (64, 116, 134))
    for x, y in ((238, 196), (806, 214), (372, 452), (700, 430), (512, 392)):
        c.line(x - 9, y, x + 9, y, 4, (170, 214, 228))
        c.line(x, y - 9, x, y + 9, 4, (170, 214, 228))
    # Outer frame / door edge.
    c.rect(0, 0, SIZE, 40, (4, 10, 20))
    c.rect(0, 984, SIZE, 40, (4, 10, 20))
    c.rect(0, 0, 40, SIZE, (4, 10, 20))
    c.rect(984, 0, 40, SIZE, (4, 10, 20))


def shadow(c, cx, rx):
    c.ellipse(cx, 742, rx, 15, (16, 44, 60))


def milk_guard(c):
    """Left: the milk carton on guard duty, sunglasses on, arms akimbo."""
    shadow(c, 258, 92)
    c.polygon([(196, 452), (258, 396), (320, 452)], (214, 228, 238))
    c.polygon([(258, 396), (320, 452), (320, 470), (258, 420)], (176, 198, 214))
    c.rect(196, 452, 124, 284, CREAM)
    c.rect(296, 452, 24, 284, (226, 216, 192))
    c.circle(258, 636, 40, (84, 150, 196))
    c.circle(258, 636, 30, (120, 186, 226))
    # Sunglasses: the guard takes the job very seriously.
    c.rounded(206, 492, 46, 30, 12, INK)
    c.rounded(264, 492, 46, 30, 12, INK)
    c.rect(248, 502, 20, 8, INK)
    c.line(214, 500, 238, 514, 6, (120, 170, 205))
    mouth_o(c, 258, 556, 9)
    # Arms akimbo, little feet planted wide.
    c.line(200, 580, 158, 640, 17, CREAM)
    c.line(158, 640, 196, 668, 17, CREAM)
    c.line(316, 580, 358, 640, 17, CREAM)
    c.line(358, 640, 320, 668, 17, CREAM)
    c.ellipse(222, 742, 30, 12, INK)
    c.ellipse(294, 742, 30, 12, INK)


def cheese_chair(c):
    """Centre-left: the cheese wedge chairing the meeting, agenda in hand."""
    shadow(c, 440, 104)
    c.polygon([(344, 736), (344, 586), (548, 736)], (246, 190, 64))
    c.polygon([(344, 586), (548, 736), (548, 700), (344, 552)], (252, 214, 110))
    for x, y, r in ((392, 676, 24), (452, 706, 17), (410, 622, 13), (492, 722, 11)):
        c.circle(x, y, r, (224, 156, 44))
        c.circle(x - 4, y - 5, r * 0.55, (238, 172, 54))
    eyes(c, 404, 640, gap=24, r=16)
    c.line(366, 612, 392, 604, 7, (160, 104, 30))  # brows up: meeting adjourned
    c.line(416, 604, 442, 612, 7, (160, 104, 30))
    mouth_o(c, 404, 676, 9)
    # Agenda sheet held up mid-sentence.
    c.polygon([(478, 556), (548, 576), (536, 660), (466, 640)], WHITE)
    for i in range(4):
        y = 584 + i * 17
        c.line(484, y, 532 - i * 6, y + 12, 5, (150, 170, 190))
    c.line(452, 640, 492, 616, 15, (246, 190, 64))
    c.ellipse(392, 744, 28, 11, INK)
    c.ellipse(486, 744, 28, 11, INK)


def pickle_witness(c):
    """Centre: the pickle, caught mid-wave, saying nothing."""
    shadow(c, 592, 58)
    c.rounded(550, 462, 84, 274, 42, (74, 148, 74))
    c.rounded(550, 462, 30, 274, 15, (96, 172, 92))
    for x, y in ((574, 512), (606, 560), (578, 640), (612, 688), (592, 486)):
        c.circle(x, y, 7, (56, 122, 58))
    eyes(c, 592, 546, gap=21, r=15)
    mouth_o(c, 592, 582, 8)
    # One arm frozen mid-wave, the other pointing at the cake.
    c.line(626, 584, 666, 502, 15, (74, 148, 74))
    c.circle(670, 496, 13, (96, 172, 92))
    c.line(556, 622, 512, 656, 15, (74, 148, 74))
    c.ellipse(574, 744, 24, 10, INK)
    c.ellipse(614, 744, 24, 10, INK)


def egg_bystander(c):
    """Front centre: the egg, who saw everything and wishes it hadn't."""
    shadow(c, 500, 48)
    c.ellipse(500, 684, 44, 56, (252, 248, 238))
    c.ellipse(484, 662, 16, 26, WHITE)
    # Hairline crack from the shock.
    c.line(478, 640, 492, 654, 4, (196, 184, 160))
    c.line(492, 654, 484, 668, 4, (196, 184, 160))
    eyes(c, 500, 686, gap=18, r=13)
    mouth_o(c, 500, 714, 7)
    c.line(462, 700, 430, 676, 12, (252, 248, 238))
    c.line(538, 700, 568, 676, 12, (252, 248, 238))
    c.ellipse(482, 746, 20, 9, INK)
    c.ellipse(520, 746, 20, 9, INK)


def cake_suspect(c):
    """Right: the cake slice with a bite missing, acting innocent."""
    shadow(c, 736, 118)
    # Sponge wedge with jam layers.
    c.polygon([(628, 736), (628, 600), (852, 736)], (250, 224, 168))
    c.polygon([(628, 664), (764, 736), (700, 736), (628, 700)], (232, 96, 120))
    c.polygon([(628, 600), (852, 736), (852, 700), (628, 566)], (255, 244, 230))
    # Frosting drips along the top edge.
    for t in (0.08, 0.3, 0.52, 0.74, 0.92):
        x = 628 + (852 - 628) * t
        y = 566 + (700 - 566) * t
        c.circle(x, y + 10, 17, (255, 244, 230))
    # The bite: three scoops out of the tall corner.
    for x, y, r in ((628, 602, 25), (650, 582, 19)):
        c.circle(x, y, r, (35, 78, 98))
    # Cherry on top, tilted like a guilty hat.
    c.line(706, 578, 734, 532, 7, (92, 58, 40))
    c.circle(700, 590, 27, (206, 40, 66))
    c.circle(690, 580, 9, (255, 150, 160))
    # One bead of sweat: the act is not holding up.
    c.ellipse(790, 612, 8, 13, (150, 210, 235))
    c.polygon([(782, 606), (798, 606), (790, 588)], (150, 210, 235))
    # Eyes sliding sideways toward the bite. Not suspicious at all.
    eyes(c, 726, 656, gap=25, r=16, look=(-6, -2))
    c.line(714, 694, 742, 690, 7, (90, 40, 44))
    c.line(668, 700, 622, 664, 15, (250, 224, 168))
    c.line(806, 712, 848, 676, 15, (250, 224, 168))
    # Tiptoe feet and a crumb trail.
    c.ellipse(684, 746, 27, 11, INK)
    c.ellipse(782, 740, 27, 11, INK)
    for x, y, r in ((606, 728, 7), (580, 738, 5), (556, 730, 4)):
        c.circle(x, y, r, (238, 200, 140))


def paint():
    c = Canvas()
    backdrop(c)
    milk_guard(c)
    pickle_witness(c)
    cheese_chair(c)
    egg_bystander(c)
    cake_suspect(c)
    return c


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as fh:
        fh.write(paint().png_bytes())
    print("wrote", path, f"{SIZE}x{SIZE}")


if __name__ == "__main__":
    main()
