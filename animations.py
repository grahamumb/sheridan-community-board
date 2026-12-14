"""Just-for-fun animations for the 64x32 panel.

Every animation is a pure function ``draw(canvas, t)`` of the time ``t`` (seconds, 0..DURATION)
since it started: no state, seeded randomness. That keeps them deterministic, testable, and
cheap on a Pi 3. They only use ``canvas.SetPixel`` / ``canvas.Fill``.
"""

import math
import random

W, H = 64, 32
DURATION = 20.0


def put(c, x, y, rgb):
    x, y = int(round(x)), int(round(y))
    if 0 <= x < W and 0 <= y < H:
        c.SetPixel(x, y, int(rgb[0]), int(rgb[1]), int(rgb[2]))


def dim(rgb, k):
    k = max(0.0, min(1.0, k))
    return (int(rgb[0] * k), int(rgb[1] * k), int(rgb[2] * k))


def ease_out(p):
    p = max(0.0, min(1.0, p))
    return 1 - (1 - p) ** 3


def ease_in(p):
    p = max(0.0, min(1.0, p))
    return p**3


# --- 1. Train pulls in on the elevated structure ----------------------------

SKY = (0, 0, 10)
STEEL = (0, 110, 45)
RAIL = (110, 110, 110)
TIE = (60, 35, 20)
TRAIN_BODY = (175, 175, 185)
TRAIN_ROOF = (120, 120, 130)
TRAIN_STRIPE = (200, 15, 40)
WINDOW = (15, 25, 60)
DOOR_SHUT = (140, 140, 150)
DOOR_OPEN = (255, 190, 90)  # warm interior light
HEADLIGHT = (255, 255, 200)
TAILLIGHT = (255, 0, 0)

CAR_LEN, CAR_GAP, CARS = 18, 2, 3
TRAIN_LEN = CARS * CAR_LEN + (CARS - 1) * CAR_GAP  # 58
STOP_LEFT = (W - TRAIN_LEN) // 2  # 3
DOORS = (4, 12)  # door x offsets within a car (2 px wide each)

_rng = random.Random(7)
_STARS = [(_rng.randrange(W), _rng.randrange(0, 9), _rng.random() * 6) for _ in range(14)]
_BUILDINGS = []
_x = 0
while _x < W:
    w, h = _rng.randint(5, 10), _rng.randint(6, 13)
    lights = {
        (_x + i, 22 - j) for i in range(1, w - 1, 2) for j in range(2, h, 2) if _rng.random() < 0.3
    }
    _BUILDINGS.append((_x, w, h, lights))
    _x += w + _rng.randint(0, 2)


def _train_left(t):
    """Left edge x of the train: arrive 0-6 s, stand 6-13 s, depart 13-19 s."""
    start = -TRAIN_LEN - 1
    if t < 6:
        return start + (STOP_LEFT - start) * ease_out(t / 6)
    if t < 13:
        return STOP_LEFT
    return STOP_LEFT + (W + 1 - STOP_LEFT) * ease_in((t - 13) / 6)


def draw_train(c, t):
    c.Fill(*SKY)
    for x, y, ph in _STARS:
        put(c, x, y, dim((255, 255, 255), 0.35 + 0.35 * math.sin(t * 2 + ph)))
    for bx, bw, bh, lights in _BUILDINGS:  # distant skyline
        for x in range(bx, bx + bw):
            for y in range(23 - bh, 23):
                put(c, x, y, (12, 12, 28))
        for x, y in lights:
            put(c, x, y, (90, 70, 20))

    # elevated structure: ties, rail, girder, columns, X-bracing
    for x in range(W):
        put(c, x, 23, RAIL)
        put(c, x, 24, TIE if x % 2 else RAIL)
        put(c, x, 25, STEEL)
    for col in range(2, W, 16):
        for y in range(26, H):
            put(c, col, y, STEEL)
            put(c, col + 1, y, STEEL)
        for i in range(6):  # bracing between this column and the next
            put(c, col + 2 + i * 2, 26 + i, dim(STEEL, 0.6))
            put(c, col + 13 - i * 2, 26 + i, dim(STEEL, 0.6))

    left = int(round(_train_left(t)))
    doors_open = 7.0 <= t < 12.0
    for k in range(CARS):
        x0 = left + k * (CAR_LEN + CAR_GAP)
        for dx in range(CAR_LEN):
            x = x0 + dx
            if not 0 <= x < W:
                continue
            put(c, x, 14, TRAIN_ROOF)
            for y in range(15, 22):
                put(c, x, y, TRAIN_BODY)
            put(c, x, 19, TRAIN_STRIPE)
            put(c, x, 22, (40, 40, 40) if dx % 6 not in (2, 3) else (0, 0, 0))  # wheels
            if dx % 3 != 0 and 1 <= dx <= CAR_LEN - 2:
                put(c, x, 16, WINDOW)
                put(c, x, 17, WINDOW)
            if any(d <= dx <= d + 1 for d in DOORS):
                for y in range(16, 22):
                    put(c, x, y, DOOR_OPEN if doors_open else DOOR_SHUT)
        if k < CARS - 1:  # coupler
            put(c, x0 + CAR_LEN, 20, (60, 60, 60))
            put(c, x0 + CAR_LEN + 1, 20, (60, 60, 60))
    put(c, left + TRAIN_LEN - 1, 20, HEADLIGHT)  # front (moving right)
    put(c, left + TRAIN_LEN - 1, 15, HEADLIGHT)
    put(c, left, 20, TAILLIGHT)


# --- 2. Hyperspace warp -------------------------------------------------------

_wr = random.Random(11)
_WARP = [(_wr.random() * math.tau, 0.25 + _wr.random() * 0.5, _wr.random()) for _ in range(70)]


def draw_warp(c, t):
    for ang, speed, off in _WARP:
        ph = (t * speed + off) % 1.0
        ca, sa = math.cos(ang), math.sin(ang)
        tint = (255, 60, 80) if off < 0.3 else (255, 255, 255)
        for trail in range(3):  # streak toward the centre
            p = ph - trail * 0.03
            if p <= 0:
                break
            r = 1.5 * math.exp(4.0 * p)
            put(c, 32 + ca * r, 16 + sa * r * 0.7, dim(tint, (p**1.5) * (1 - trail * 0.35)))
    glow = 0.5 + 0.5 * math.sin(t * 5)
    for dx, dy in ((0, 0), (-1, 0), (0, -1), (-1, -1)):
        put(c, 32 + dx, 16 + dy, dim((255, 120, 150), 0.3 + 0.4 * glow))


# --- 3. Plasma (lookup tables so it's cheap on a Pi 3) ------------------------

_SIN = [int(64 + 63 * math.sin(i * math.tau / 256)) for i in range(256)]


def _palette(i):
    a = i * math.tau / 256
    return (
        int(127 + 127 * math.sin(a)),
        int(30 + 30 * math.sin(a * 2 + 2)),
        int(110 + 110 * math.sin(a + 4)),
    )


_PAL = [_palette(i) for i in range(256)]
_PA = [int(x * 256 / (math.tau * 9)) for x in range(W)]
_PB = [int(y * 256 / (math.tau * 6)) for y in range(H)]
_PC = [int(s * 256 / (math.tau * 12)) for s in range(W + H)]
_PD = [
    [int(math.hypot(x - 32, (y - 16) * 1.6) * 256 / (math.tau * 5)) for y in range(H)]
    for x in range(W)
]


def draw_plasma(c, t):
    t1, t2, t3, t4, tp = int(t * 60), int(t * 85), int(t * 40), int(t * 110), int(t * 30)
    S, P = _SIN, _PAL
    for x in range(W):
        sa, dcol = S[(_PA[x] + t1) & 255], _PD[x]
        for y in range(H):
            v = sa + S[(_PB[y] - t2) & 255] + S[(_PC[x + y] + t3) & 255] + S[(dcol[y] - t4) & 255]
            r, g, b = P[(v + tp) & 255]
            c.SetPixel(x, y, r, g, b)


# --- 4. Fireworks -------------------------------------------------------------

_fr = random.Random(5)
_COLORS = [
    (255, 40, 60),
    (255, 200, 40),
    (80, 160, 255),
    (200, 80, 255),
    (60, 255, 120),
    (255, 255, 255),
]
_ROCKETS = []
for _i in range(26):
    launch = _i * 0.75 + _fr.random() * 0.3 - 0.4
    x, apex = _fr.randint(8, W - 9), _fr.randint(5, 13)
    parts = [
        (a + _fr.random() * 0.3, 7 + _fr.random() * 9)
        for a in (k * math.tau / 22 for k in range(22))
    ]
    _ROCKETS.append((launch, x, apex, _fr.choice(_COLORS), parts))
RISE, BURST, GRAVITY = 0.9, 1.8, 14.0


def draw_fireworks(c, t):
    for x in range(W):  # dark city line at the bottom
        for y in range(H - 2 - (x * 7 % 5 == 0) - (x % 11 < 4) * 2, H):
            put(c, x, y, (15, 10, 25))
    for launch, x, apex, col, parts in _ROCKETS:
        dt = t - launch
        if dt < 0 or dt > RISE + BURST:
            continue
        if dt < RISE:  # rocket climbing with a short sparkly tail
            y = H - 1 - (H - 1 - apex) * ease_out(dt / RISE)
            put(c, x, y, (255, 230, 180))
            put(c, x, y + 1, (140, 90, 30))
            put(c, x, y + 2, (60, 30, 10))
            continue
        b = dt - RISE
        fade = (1 - b / BURST) ** 1.5
        for ang, spd in parts:
            px = x + math.cos(ang) * spd * b
            py = apex + math.sin(ang) * spd * b * 0.8 + 0.5 * GRAVITY * b * b * 0.5
            sparkle = 0.6 + 0.4 * math.sin(ang * 13 + t * 25)
            put(c, px, py, dim(col, fade * sparkle))
        if b < 0.12:  # flash
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    put(c, x + dx, apex + dy, (255, 255, 255))


ANIMATIONS = [
    ("train", draw_train),
    ("warp", draw_warp),
    ("plasma", draw_plasma),
    ("fireworks", draw_fireworks),
]
