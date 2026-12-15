#!/usr/bin/env python3
"""Deny Everything: a golden retriever, an exploded sofa cushion, no regrets.

Pure-stdlib editorial-cartoon renderer.  The scene is drawn fresh from
vector shapes (polygons, ellipses, beziers and thick strokes) on a 2x
supersampled canvas, box-downsampled to 1024x1024 and written as a PNG.
No image assets, no network, no third-party packages: the same bytes
come out on every run.
"""

import math
import os
import struct
import zlib

SIZE = 1024          # final picture is SIZE x SIZE
SS = 2               # supersampling factor for clean cartoon edges
W = SIZE * SS        # working canvas width/height

# ---------------------------------------------------------------- palette
INK = (43, 26, 18)            # warm near-black outline
WALL_TOP = (24, 42, 74)       # deep navy wall: white fluff pops on it
WALL_BOT = (35, 84, 96)
FLOOR = (122, 72, 42)
FLOOR_DARK = (96, 54, 30)
RUG = (190, 74, 62)
RUG_RING = (232, 178, 106)
SOFA = (13, 116, 128)         # punchy teal sofa
SOFA_LIGHT = (24, 148, 156)
SOFA_DARK = (8, 78, 92)
SOFA_DEEP = (5, 52, 64)       # inside the burst cushion
FOAM = (250, 238, 205)        # exposed cushion foam edge
GOLD = (232, 164, 62)         # golden retriever coat
GOLD_LIGHT = (247, 196, 96)
GOLD_DARK = (196, 122, 36)
GOLD_DEEP = (158, 92, 26)
CREAM = (252, 231, 188)       # muzzle, chest ruff, feathering
FLUFF = (255, 253, 248)
FLUFF_SHADE = (196, 214, 228)
NOSE = (38, 28, 30)
WHITE = (255, 255, 255)


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


# ---------------------------------------------------------------- canvas
class Canvas:
    """RGB raster with span fills; all public coords are in 1024 space."""

    def __init__(self):
        self.rows = [bytearray(W * 3) for _ in range(W)]

    def span(self, y, x0, x1, color, alpha=255):
        if y < 0 or y >= W:
            return
        x0 = max(0, int(x0))
        x1 = min(W - 1, int(x1))
        if x1 < x0:
            return
        row = self.rows[y]
        if alpha >= 255:
            row[x0 * 3:(x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)
        else:
            ia = 255 - alpha
            r, g, b = color
            for x in range(x0, x1 + 1):
                i = x * 3
                row[i] = (r * alpha + row[i] * ia) // 255
                row[i + 1] = (g * alpha + row[i + 1] * ia) // 255
                row[i + 2] = (b * alpha + row[i + 2] * ia) // 255

    def polygon(self, pts, color, alpha=255, grad=None):
        """Scanline even-odd fill.  grad=(top_color, bottom_color) optional."""
        p = [(x * SS, y * SS) for x, y in pts]
        ys = [q[1] for q in p]
        y_lo, y_hi = max(0, int(min(ys))), min(W - 1, int(max(ys)))
        n = len(p)
        for y in range(y_lo, y_hi + 1):
            yc = y + 0.5
            hits = []
            for i in range(n):
                x1, y1 = p[i]
                x2, y2 = p[(i + 1) % n]
                if (y1 <= yc < y2) or (y2 <= yc < y1):
                    hits.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
            if len(hits) < 2:
                continue
            hits.sort()
            c = color
            if grad is not None:
                t = (y - y_lo) / max(1, y_hi - y_lo)
                c = mix(grad[0], grad[1], t)
            for i in range(0, len(hits) - 1, 2):
                self.span(y, hits[i], hits[i + 1], c, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255, grad=None):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        y_lo = max(0, int(cy - ry))
        y_hi = min(W - 1, int(cy + ry))
        for y in range(y_lo, y_hi + 1):
            t = (y + 0.5 - cy) / ry
            if abs(t) >= 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            c = color
            if grad is not None:
                c = mix(grad[0], grad[1], (y - y_lo) / max(1, y_hi - y_lo))
            self.span(y, cx - dx, cx + dx, c, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def stroke(self, pts, width, color, alpha=255, closed=False):
        """Thick polyline: one capsule polygon per segment plus round
        joints.  Capsules (not stamped circles) keep translucent strokes
        even instead of dotted where stamps would overlap."""
        seq = list(pts) + ([pts[0]] if closed else [])
        r = width / 2.0
        for (x1, y1), (x2, y2) in zip(seq, seq[1:]):
            dx, dy = x2 - x1, y2 - y1
            length = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / length * r, dx / length * r
            self.polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                          (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)],
                         color, alpha)
        step = 1 if alpha >= 255 else max(1, len(seq) // 16)
        for x, y in seq[::step]:
            self.circle(x, y, r, color, alpha)
        self.circle(seq[-1][0], seq[-1][1], r, color, alpha)

    def shape(self, pts, color, outline=INK, ow=7, alpha=255, grad=None):
        self.polygon(pts, color, alpha, grad)
        if outline is not None:
            self.stroke(pts, ow, outline, closed=True)

    def blob(self, cx, cy, rx, ry, color, outline=INK, ow=7, grad=None):
        if outline is not None:
            self.ellipse(cx, cy, rx + ow / 2, ry + ow / 2, outline)
        self.ellipse(cx, cy, rx, ry, color, grad=grad)


# ---------------------------------------------------------------- shapes
def bez(p0, p1, p2, p3, n=24):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        pts.append((
            u ** 3 * p0[0] + 3 * u * u * t * p1[0]
            + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
            u ** 3 * p0[1] + 3 * u * u * t * p1[1]
            + 3 * u * t * t * p2[1] + t ** 3 * p3[1]))
    return pts


def rounded_rect(x0, y0, x1, y1, r, n=10):
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0),
                       (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def rot_ellipse_pts(cx, cy, rx, ry, deg, n=36):
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    return [(cx + rx * math.cos(t) * ca - ry * math.sin(t) * sa,
             cy + rx * math.cos(t) * sa + ry * math.sin(t) * ca)
            for t in (2 * math.pi * i / n for i in range(n))]


def puff(cv, cx, cy, r, seed=0):
    """One cloud of cushion stuffing: shaded base, white lobes on top."""
    lobes = [(-0.62, 0.18, 0.55), (-0.25, -0.22, 0.66), (0.22, -0.30, 0.72),
             (0.62, 0.10, 0.58), (0.0, 0.22, 0.70), (-0.45, -0.05, 0.5),
             (0.45, -0.08, 0.52)]
    for dx, dy, s in lobes:                       # soft blue-grey shadow
        cv.circle(cx + dx * r, cy + dy * r + r * 0.16, s * r, FLUFF_SHADE)
    for dx, dy, s in lobes:
        cv.circle(cx + dx * r, cy + dy * r, s * r, FLUFF)
    # (seed kept for call-site variety; shading lobes carry the texture)
    _ = seed


# ---------------------------------------------------------------- scene
def draw_room(cv):
    for y in range(W):                            # wall gradient
        t = y / W
        c = mix(WALL_TOP, WALL_BOT, min(1.0, t * 1.25))
        cv.span(y, 0, W - 1, c)
    # skirting + floor
    cv.polygon([(0, 806), (1024, 806), (1024, 1024), (0, 1024)], FLOOR,
               grad=(FLOOR, FLOOR_DARK))
    cv.stroke([(0, 806), (1024, 806)], 8, INK)
    for x in range(-200, 1200, 170):              # floor boards
        cv.stroke([(x, 1024), (x + 90, 810)], 4, FLOOR_DARK)
    for y in (872, 938):
        cv.stroke([(0, y), (1024, y)], 3, FLOOR_DARK, alpha=140)
    # crooked picture frame: something clearly went bang in here
    frame = [(96, 96), (286, 70), (306, 238), (116, 264)]
    cv.shape(frame, (240, 214, 170), ow=10)
    inner = [(122, 116), (268, 94), (284, 222), (138, 242)]
    cv.shape(inner, (150, 196, 205), ow=4)
    cv.polygon([(138, 242), (196, 150), (238, 206), (262, 168), (284, 222)],
               (70, 120, 110))
    cv.circle(248, 128, 17, (245, 190, 80))
    # small round clock, also knocked askew, upper right
    cv.blob(862, 150, 62, 62, (243, 236, 218), ow=9)
    cv.stroke([(862, 150), (862, 108)], 7, INK)
    cv.stroke([(862, 150), (894, 164)], 7, INK)
    cv.circle(862, 150, 7, RUG)
    # rug
    cv.ellipse(512, 912, 448, 104, INK)
    cv.ellipse(512, 908, 442, 100, RUG)
    cv.ellipse(512, 908, 372, 76, RUG_RING)
    cv.ellipse(512, 908, 340, 66, RUG)


def draw_sofa(cv):
    cv.ellipse(512, 856, 452, 62, (0, 0, 0), alpha=70)      # contact shadow
    # backrest
    cv.shape(rounded_rect(122, 272, 902, 690, 64), SOFA, ow=9,
             grad=(SOFA_LIGHT, SOFA_DARK))
    # two back cushions peeking out either side of the dog
    for x0, x1 in ((156, 448), (576, 868)):
        cv.shape(rounded_rect(x0, 306, x1, 612, 44), SOFA_LIGHT, ow=6,
                 grad=(mix(SOFA_LIGHT, WHITE, 0.12), SOFA))
        cv.stroke(rounded_rect(x0 + 26, 332, x1 - 26, 586, 34), 5,
                  SOFA_DARK, closed=True)                    # cushion piping
        for bx in (x0 + 74, (x0 + x1) // 2, x1 - 74):       # buttons
            for by in (392, 500):
                cv.circle(bx, by, 9, SOFA_DARK)
                cv.circle(bx - 2, by - 2, 3, SOFA_LIGHT)
    cv.stroke(bez((160, 640), (340, 612), (684, 612), (864, 640), 28),
              5, SOFA_DARK)
    # seat base front
    cv.shape(rounded_rect(148, 664, 876, 846, 34), SOFA_DARK, ow=9,
             grad=(SOFA, SOFA_DEEP))
    cv.stroke([(196, 806), (828, 806)], 4, SOFA_DEEP, alpha=160)
    # legs
    for x in (196, 788):
        cv.shape([(x, 838), (x + 40, 838), (x + 32, 892), (x + 6, 892)],
                 (74, 44, 26), ow=6)
    # armrests: plain rounded fronts (an ellipse top read as a drum)
    for x0, x1 in ((62, 248), (776, 962)):
        cv.shape(rounded_rect(x0, 462, x1, 816, 54), SOFA, ow=9,
                 grad=(SOFA_LIGHT, SOFA_DARK))
        cv.stroke(bez((x0 + 16, 536), ((x0 + x1) // 2, 560),
                      ((x0 + x1) // 2, 560), (x1 - 16, 536), 16), 6, SOFA_DARK)
        cv.stroke([(x0 + 24, 574), (x1 - 24, 574)], 4, SOFA_DARK)
        cv.stroke(rounded_rect(x0 + 34, 584, x1 - 34, 776, 30), 5,
                  SOFA_DARK, closed=True)
        for i in range(7):                                   # fabric hatch
            hx = x0 + 44 + i * 16
            cv.stroke([(hx, 728), (hx + 8, 754)], 3, SOFA_DARK, alpha=110)


def draw_burst_cushion(cv):
    """Dark crater the dog sits in, behind the body."""
    cv.blob(512, 720, 352, 112, SOFA_DEEP, ow=8)
    cv.ellipse(512, 710, 308, 88, (4, 38, 48))


def draw_torn_flaps(cv):
    """The two halves of the seat cushion, peeled open either side of the
    dog and drawn over the haunches so the tear can never hide."""
    # left half, hinged at the armrest, jagged foam edge facing the dog
    left = [(196, 622), (318, 592), (384, 632), (356, 668), (390, 700),
            (352, 732), (382, 766), (300, 800), (204, 786), (178, 700)]
    cv.shape(left, SOFA_LIGHT, ow=8, grad=(SOFA_LIGHT, SOFA))
    cv.stroke(rounded_rect(214, 626, 330, 766, 26), 5, SOFA_DARK, closed=True)
    # stuffing spilling out of the tear, overlapping the fabric edge
    puff(cv, 372, 656, 40, 51)
    puff(cv, 356, 736, 44, 52)
    # right half, torn differently
    right = [(828, 622), (706, 592), (640, 632), (668, 670), (634, 704),
             (672, 736), (642, 770), (724, 800), (820, 786), (846, 700)]
    cv.shape(right, SOFA_LIGHT, ow=8, grad=(SOFA_LIGHT, SOFA))
    cv.stroke(rounded_rect(694, 626, 810, 766, 26), 5, SOFA_DARK, closed=True)
    puff(cv, 652, 660, 40, 53)
    puff(cv, 668, 740, 44, 54)
    # piping + burst stitching along both torn seams
    for side in (-1, 1):
        for i in range(4):
            x = 512 + side * (196 + i * 36)
            y = 612 + i * 6
            cv.stroke([(x, y), (x + side * 18, y + 7)], 6, FOAM)
        # an escaped spring boinging out of each half
        bx = 512 + side * 292
        spring = [(bx + (24 if i % 2 else -24) * side, 596 + i * 16)
                  for i in range(6)]
        cv.stroke(spring, 7, (150, 158, 166))
        cv.stroke(spring, 3, (224, 230, 236))
    # (airborne fabric scraps read as bowties behind the ears: cut)


def draw_tail(cv):
    """Tail swept around the front and lying on the rug, feathered and
    cream-tipped: the classic golden plume at rest in the wreckage.
    (Upright versions read as a shoe, then a banana.)"""
    plume = (bez((642, 806), (752, 736), (856, 716), (920, 762), 24)
             + [(884, 806), (902, 848), (842, 838), (848, 884), (782, 862),
                (776, 900), (714, 868), (700, 896), (660, 866)]
             + bez((660, 866), (632, 846), (630, 824), (642, 806), 10))
    cv.shape(plume, GOLD_DARK, ow=8, grad=(GOLD, GOLD_DEEP))
    # long wavy feather strokes running the length of the plume
    for i, lift in enumerate((0, 26, 52)):
        cv.stroke(bez((676, 812 + lift), (772, 762 + lift),
                      (852, 758 + lift), (904 - i * 10, 796 + lift), 18),
                  8, CREAM if i == 2 else GOLD_LIGHT)


def draw_dog_body(cv):
    # pear-shaped sitting body, wide haunches, proud chest
    body = (bez((408, 452), (330, 540), (296, 668), (322, 776), 26)
            + bez((322, 776), (420, 824), (604, 824), (702, 776), 26)
            + bez((702, 776), (728, 668), (694, 540), (616, 452), 26)
            + bez((616, 452), (560, 420), (464, 420), (408, 452), 18))
    cv.shape(body, GOLD, ow=9, grad=(GOLD_LIGHT, GOLD_DARK))
    # haunches low and wide, hind paws splayed at the base
    for cx in (348, 676):
        cv.blob(cx, 736, 92, 88, GOLD, ow=7, grad=(GOLD, GOLD_DARK))
        cv.stroke(bez((cx - 56, 688), (cx - 68, 752), (cx - 34, 802),
                      (cx + 24, 812), 18), 6, GOLD_DEEP, alpha=170)
    # cream feathering behind the front legs, a golden hallmark
    for x0, side in ((546, 1),):
        fringe = [(x0 + 35 + side * 30, 620), (x0 + 35 + side * 62, 690),
                  (x0 + 35 + side * 34, 706), (x0 + 35 + side * 58, 762),
                  (x0 + 35 + side * 28, 800), (x0 + 35, 760),
                  (x0 + 35, 660)]
        cv.shape(fringe, CREAM, ow=5)
    # right front leg planted; the left is raised in denial (drawn later,
    # over the torn flap, by draw_raised_paw)
    for x0 in (546,):
        cv.shape(rounded_rect(x0, 584, x0 + 70, 816, 32), GOLD, ow=7,
                 grad=(GOLD_LIGHT, GOLD))
        cv.blob(x0 + 35, 810, 55, 34, GOLD_LIGHT, ow=7)
        for dx in (-20, 0, 20):
            cv.stroke([(x0 + 35 + dx, 792), (x0 + 35 + dx, 816)], 5, GOLD_DEEP)
    # broad cream chest ruff over the leg tops, scalloped lower edge;
    # it ends high so it can never read as a shirt or tie
    ruff = (bez((402, 486), (440, 434), (584, 434), (622, 486), 16)
            + bez((622, 486), (634, 562), (604, 626), (556, 652), 18)
            + [(530, 622), (512, 656), (494, 622), (468, 652)]
            + bez((468, 652), (420, 626), (390, 562), (402, 486), 18))
    cv.shape(ruff, CREAM, ow=5, grad=(WHITE, CREAM))
    for dx in (-52, 52):
        cv.stroke(bez((512 + dx, 528), (502 + dx, 570), (520 + dx, 602),
                      (512 + dx, 626), 12), 5, mix(CREAM, GOLD_DARK, 0.4))
    # hind paws peeking out beside the front legs
    for cx, deg in ((330, -18), (694, 18)):
        cv.shape(rot_ellipse_pts(cx, 822, 62, 30, deg), GOLD_LIGHT, ow=7)
        for dx in (-24, 0, 24):
            cv.stroke([(cx + dx, 806), (cx + dx, 828)], 5, GOLD_DEEP)
    # a few soft coat strokes on each shoulder, solid colour (translucent
    # strokes over gold read as scratches)
    for side in (-1, 1):
        for i in range(3):
            x = 512 + side * (128 + i * 22)
            cv.stroke(bez((x, 548 + i * 26), (x + side * 16, 588 + i * 26),
                          (x + side * 14, 628 + i * 22), (x, 660 + i * 18), 12),
                      6, mix(GOLD, GOLD_DEEP, 0.55))


def draw_raised_paw(cv):
    """Left front leg bent up in a dismissive wave: 'nope, not me.'
    Paw pad faces the viewer so the gesture reads at thumbnail size."""
    arm = bez((452, 606), (398, 676), (362, 690), (342, 632), 20)
    cv.stroke(arm, 88, INK)
    cv.stroke(arm, 72, GOLD)
    cv.stroke(bez((446, 622), (404, 672), (376, 682), (360, 640), 16),
              34, GOLD_LIGHT)
    # paw with toe beans
    cv.blob(336, 596, 50, 56, GOLD_LIGHT, ow=8)
    cv.ellipse(336, 616, 24, 19, (146, 84, 70))
    for dx, dy in ((-30, -22), (-10, -34), (12, -34), (31, -20)):
        cv.ellipse(336 + dx, 596 + dy, 10, 13, (146, 84, 70))


def draw_head(cv):
    # floppy feathered ears: wide, rounded, hanging beside the cheeks
    for side in (-1, 1):
        cx = 512 + side * 176
        ear = (bez((cx - side * 52, 226), (cx + side * 66, 248),
                   (cx + side * 96, 372), (cx + side * 52, 498), 26)
               + [(cx + side * 14, 462), (cx - side * 12, 510),
                  (cx - side * 36, 460), (cx - side * 64, 492)]
               + bez((cx - side * 64, 492), (cx - side * 78, 380),
                     (cx - side * 84, 282), (cx - side * 52, 226), 22))
        cv.shape(ear, GOLD_DARK, ow=8, grad=(GOLD, GOLD_DEEP))
        for i in range(4):                   # wavy ear feathering
            x = cx + side * (36 - i * 20)
            cv.stroke(bez((x, 322 + i * 10), (x + side * 18, 392),
                          (x - side * 8, 452), (x + side * 6, 492), 14),
                      6, GOLD_DEEP, alpha=150)
    # skull: broad cheeks, chin held high
    head = (bez((512, 176), (640, 176), (706, 262), (698, 372), 26)
            + bez((698, 372), (692, 472), (620, 540), (512, 546), 22)
            + bez((512, 546), (404, 540), (332, 472), (326, 372), 22)
            + bez((326, 372), (318, 262), (384, 176), (512, 176), 26))
    cv.shape(head, GOLD, ow=9, grad=(GOLD_LIGHT, GOLD))
    # cheek feathering: two soft strokes per side, nothing scratchy
    for side in (-1, 1):
        for i in range(2):
            y = 436 + i * 38
            x = 512 + side * (146 - i * 14)
            cv.stroke(bez((x, y), (x - side * 28, y + 16),
                          (x - side * 40, y + 36), (x - side * 36, y + 54),
                          10), 6, mix(GOLD, GOLD_DEEP, 0.5))
    # soft centre parting on the forehead (tuft/hair strokes read as a
    # crown, then as worms, in earlier versions: keep it barely-there)
    cv.stroke(bez((512, 196), (500, 226), (500, 248), (512, 266), 12),
              5, GOLD_DARK, alpha=120)
    # muzzle
    cv.blob(512, 452, 112, 78, CREAM, ow=7, grad=(WHITE, CREAM))
    cv.ellipse(512, 492, 62, 34, mix(CREAM, GOLD, 0.35))
    # nose: big, glossy, innocent
    nose = (bez((462, 404), (462, 372), (562, 372), (562, 404), 18)
            + bez((562, 404), (562, 442), (540, 458), (512, 458), 14)
            + bez((512, 458), (484, 458), (462, 442), (462, 404), 14))
    cv.shape(nose, NOSE, ow=6)
    cv.ellipse(490, 398, 17, 10, WHITE, alpha=200)
    cv.circle(534, 424, 6, WHITE, alpha=120)
    # the denial mouth: flat line, tiny smirk lifting at one corner
    cv.stroke([(512, 458), (512, 478)], 6, INK)
    cv.stroke(bez((438, 484), (486, 492), (548, 490), (588, 472), 20),
              8, INK)
    cv.stroke(bez((588, 472), (598, 462), (602, 452), (600, 442), 8), 7, INK)
    # eyes glancing sideways, lids half lowered: pure "wasn't me"
    for cx, brow_lift in ((424, 0), (600, 14)):
        cv.blob(cx, 336, 40, 32, WHITE, ow=6)
        cv.circle(cx - 17, 332, 17, INK)             # pupils look away
        cv.circle(cx - 22, 325, 6, WHITE)
        lid = [(cx - 44, 322), (cx - 20, 300), (cx + 24, 300), (cx + 44, 322),
               (cx + 20, 314), (cx - 20, 314)]
        cv.polygon(lid, GOLD)
        cv.stroke(bez((cx - 44, 322), (cx - 14, 306), (cx + 22, 306),
                      (cx + 44, 320), 16), 8, INK)
        # raised brow, one higher than the other
        cv.stroke(bez((cx - 46, 282 - brow_lift), (cx - 12, 262 - brow_lift),
                      (cx + 28, 262 - brow_lift), (cx + 48, 280 - brow_lift),
                      16), 11, GOLD_DEEP)
    # one smug cheek crease on the smirk side
    cv.stroke(bez((652, 448), (672, 472), (674, 498), (662, 518), 12),
              6, mix(GOLD, GOLD_DEEP, 0.6))


def draw_scene(cv):
    draw_room(cv)
    # explosion halo: puffs bursting out behind the sofa, kept off the face
    for cx, cy, r, s in ((138, 348, 62, 1), (252, 252, 50, 2),
                         (776, 246, 54, 5), (892, 348, 64, 6),
                         (96, 540, 50, 7), (932, 540, 50, 8)):
        puff(cv, cx, cy, r, s)
    draw_sofa(cv)
    draw_burst_cushion(cv)
    draw_dog_body(cv)
    draw_torn_flaps(cv)
    draw_raised_paw(cv)
    draw_head(cv)
    # drifts against the armrests and spilling forward, seat still visible
    puff(cv, 512, 800, 62, 18)               # mound the dog sits in
    for cx, cy, r, s in ((188, 820, 74, 11), (312, 862, 58, 12),
                         (836, 812, 66, 13)):
        puff(cv, cx, cy, r, s)
    # front paws re-asserted over the drift: the dog sits IN the fluff
    for cx in (581,):
        cv.blob(cx, 814, 55, 33, GOLD_LIGHT, ow=7)
        for dx in (-20, 0, 20):
            cv.stroke([(cx + dx, 796), (cx + dx, 818)], 5, GOLD_DEEP)
    draw_tail(cv)                            # plume lying over the drift
    # floating puffs and stray bits, mid-air evidence
    for cx, cy, r, s in ((392, 118, 30, 21), (640, 112, 32, 22),
                         (150, 656, 38, 25), (884, 648, 40, 26)):
        puff(cv, cx, cy, r, s)
    for cx, cy, r, s in ((238, 556, 22, 63), (806, 540, 26, 64),
                         (128, 420, 22, 65)):
        puff(cv, cx, cy, r, s)               # small airborne bits, asymmetric
    # incriminating bits stuck to the suspect
    puff(cv, 592, 176, 28, 31)               # on the head
    puff(cv, 318, 486, 26, 32)               # on the ear
    puff(cv, 636, 792, 27, 33)               # stuck to the front paw
    # floor trail leading away, as if it walked off by itself
    for cx, cy, r, s in ((168, 918, 44, 41), (306, 954, 34, 42),
                         (862, 928, 42, 43), (512, 966, 38, 45)):
        puff(cv, cx, cy, r, s)


# ---------------------------------------------------------------- output
def downsample(cv):
    """Box-average the 2x canvas down to SIZE x SIZE RGB bytes."""
    out = bytearray(SIZE * SIZE * 3)
    rows = cv.rows
    for y in range(SIZE):
        r0, r1 = rows[2 * y], rows[2 * y + 1]
        base = y * SIZE * 3
        for x in range(SIZE):
            i = 6 * x
            o = base + 3 * x
            out[o] = (r0[i] + r0[i + 3] + r1[i] + r1[i + 3]) >> 2
            out[o + 1] = (r0[i + 1] + r0[i + 4] + r1[i + 1] + r1[i + 4]) >> 2
            out[o + 2] = (r0[i + 2] + r0[i + 5] + r1[i + 2] + r1[i + 5]) >> 2
    return bytes(out)


def png_bytes(rgb):
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)                                   # filter: none
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    # Inputs are not needed for this picture; read the directory only
    # defensively so a harness-provided /input never breaks the run.
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    if os.path.isdir(input_dir):
        os.listdir(input_dir)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    cv = Canvas()
    draw_scene(cv)
    data = png_bytes(downsample(cv))
    with open(os.path.join(out_dir, "entry.png"), "wb") as fh:
        fh.write(data)


if __name__ == "__main__":
    main()
