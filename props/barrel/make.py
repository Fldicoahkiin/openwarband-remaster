"""Builds barrel.glb: an oak cask with iron hoops, as it stands in taverns and cellars.
Run from the root of the repository: blender -b --python-exit-code 1 -P props/barrel/make.py"""

import math
import pathlib
import random
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools"))
import kit

# The original reaches from (-0.459, -0.476, -0.520) to (0.457, 0.441, 0.487).
X, Y, LOW, HIGH = 0.001, -0.017, -0.520, 0.487
MIDDLE, HALF = (LOW + HIGH) / 2, (HIGH - LOW) / 2
STAVES, THICK, CHIME = 22, 0.024, 0.042
WOOD, IRON = "old_planks", "wrought_iron"


def radius(z):
    """How far the outside of the staves is from the middle."""
    return 0.452 - 0.119 * abs((z - MIDDLE) / HALF) ** 1.9


def around(angle, far, z): return X + far * math.cos(angle), Y + far * math.sin(angle), z


def staves(level):
    """Staves meet in a groove, which is left out from further away."""
    rng = random.Random(4)
    shares = [rng.uniform(0.82, 1.2) for _ in range(STAVES)]
    rows = (15, 8)[level]
    angle = 0.0
    for number, share in enumerate(shares):
        wide = 2 * math.pi * share / sum(shares)
        lift, tall = rng.uniform(-0.0014, 0.0014), rng.uniform(-0.0035, 0.0)
        left, right, end = kit.board(WOOD, rng.randrange(8))
        flat = wide * 0.452
        spare = max(0.0, right - left - flat - 0.030)
        aside, down = left + 0.015 + rng.uniform(0, spare), end + rng.uniform(0.07, 0.78)
        groove = 0.0032 / flat
        across = [(0, -0.0040), (groove, lift - 0.0006), (0.5, lift + 0.0004), (1 - groove, lift - 0.0006), (1, -0.0040)] if level == 0 else [(0, 0), (0.5, 0.0008), (1, 0)]
        net, uvs = [], []

        def row(z, inset, along):
            net.append([around(angle + wide * t, radius(z) + (bump if not inset else 0) - inset, z) for t, bump in across])
            uvs.append([(aside + t * flat, down + along) for t, _ in across])

        low, high = LOW - tall, HIGH + tall
        row(low + CHIME, THICK, -CHIME - THICK)
        row(low + 0.004, THICK * 0.9, -THICK)
        for i in range(rows + 1):
            z = low + (high - low) * i / rows
            row(z, 0, z - low)
        row(high - 0.004, THICK * 0.9, high - low + THICK)
        row(high - CHIME, THICK, high - low + THICK + CHIME)
        yield kit.grid(f"stave{number}", net, WOOD, uvs, sharp=35)
        angle += wide


def head(z, up, level):
    """Five boards with their edges hidden behind the staves."""
    rng = random.Random(8 if up > 0 else 9)
    size = radius(z) - THICK + 0.004
    turn = rng.uniform(0, math.pi)
    cuts = [-size, *(size * v + rng.uniform(-0.012, 0.012) for v in (-0.62, -0.21, 0.2, 0.6)), size]
    if level == 2: cuts = [-size, 0, size]
    for number, (a, b) in enumerate(zip(cuts, cuts[1:])):
        rise = rng.uniform(-0.0015, 0.0015)
        inner = 2 if level == 0 else 1 if level == 1 else 2
        steps = [a + (b - a) * i / (inner + 1) for i in range(1, inner + 1)]
        xs = [(a, -0.004), (a + 0.003, rise), *((x, rise) for x in steps), (b - 0.003, rise), (b, -0.004)] if level == 0 else [(x, 0) for x in (a, *steps, b)]
        left, _, end = kit.board(WOOD, rng.randrange(8))
        down = end + rng.uniform(0.1, 1.1)
        net, uvs = [], []
        for side in (-1, 1):
            line = []
            for x, bump in xs:
                y = side * math.sqrt(max(size * size - x * x, 0))
                line.append((X + x * math.cos(turn) - y * math.sin(turn), Y + x * math.sin(turn) + y * math.cos(turn), z + bump * up))
            net.append(line)
            uvs.append([(left + 0.016 + x - a, down + size + side * math.sqrt(max(size * size - x * x, 0))) for x, _ in xs])
        yield kit.grid(f"head{number}", net if up > 0 else net[::-1], WOOD, uvs if up > 0 else uvs[::-1], sharp=30)


def hoop(z, width, level, seed):
    """A band of iron whose end lies on its beginning, held by two rivets."""
    rng = random.Random(seed)
    start, thick = rng.uniform(0, 2 * math.pi), 0.0036
    sides = (44, 36)[level]
    lap = 0.13 / radius(z) if level == 0 else 0.0
    tilt, lean = rng.uniform(-0.0025, 0.0025), rng.uniform(0, 6)
    place = rng.uniform(0, 1)
    bevel = 0.0011
    outline = [(0, -0.002), (0, thick - bevel), (bevel, thick), (width - bevel, thick), (width, thick - bevel), (width, -0.002)] if level == 0 else [(0, -0.002), (0, thick), (width, thick), (width, -0.002)]
    count = sides + (2 if level == 0 else 0)
    columns = []
    for i in range(count + 1):
        angle = start + (2 * math.pi + lap) * i / count
        over = thick * max(0, min(1, (angle - start - 2 * math.pi + 0.10) / 0.10)) if level == 0 else 0
        wave = tilt * math.sin(angle + lean) + (0.0008 * math.sin(3 * angle + lean) if level == 0 else 0)
        columns.append([around(angle, radius(z + up - width / 2) + out + over, z + wave + up - width / 2) for up, out in outline])
    ring = [0.0]
    for a, b in zip(outline, outline[1:]): ring.append(ring[-1] + math.dist(a, b))
    arc = 2 * math.pi * radius(z)
    net = [[column[r] for column in columns] for r in range(len(outline))]
    yield kit.grid("hoop", net, IRON, [[(place + arc * i / count, place + ring[r]) for i in range(count + 1)] for r in range(len(outline))], sharp=50)
    if level == 0:
        end = around(start + lap, radius(z) + thick * 2, z)
        cut = [columns[-1][r] for r in range(len(outline))]
        yield kit.mesh("cut", cut, [tuple(range(len(cut)))[::-1]], IRON, [[(place + r * 0.004, place) for r in reversed(range(len(cut)))]])
        for part in (0.28, 0.72): yield rivet(start + lap * part, z + tilt * math.sin(start + lean), radius(z) + thick * 2 - 0.0004, rng)


def rivet(angle, z, far, rng):
    size, rows, place = rng.uniform(0.0068, 0.0080), [(1.0, 0.0), (0.92, 0.42), (0.55, 0.72)], rng.uniform(0, 1)
    net, uvs = [], []
    for wide, high in rows:
        line = [(math.cos(a) * size * wide, math.sin(a) * size * wide) for a in (2 * math.pi * i / 9 for i in range(10))]
        net.append([around(angle + x / far, far + high * size * 0.75, z + y) for x, y in line])
        uvs.append([(place + x, place + y) for x, y in line])
    net.append([around(angle, far + size * 0.60, z)] * 10)
    uvs.append([(place, place)] * 10)
    return kit.grid("rivet", net, IRON, uvs, sharp=60)


def bung(level):
    """The plug through which the cask is filled."""
    angle, size, far = math.radians(-68), 0.026, radius(MIDDLE)
    net, uvs = [], []
    for wide, high in ((1.0, -0.004), (0.96, 0.013), (0.84, 0.0165), (0.0, 0.0165)):
        line = [(math.cos(a) * size * wide, math.sin(a) * size * wide) for a in (2 * math.pi * i / 14 for i in range(15))]
        net.append([around(angle + x / far, far + high, MIDDLE + y) for x, y in line])
        uvs.append([(0.36 + x + high, 0.55 + y) for x, y in line])
    yield kit.grid("bung", net, WOOD, uvs, sharp=40)


HOOPS = ((0.448, 0.046), (0.330, 0.040), (0.128, 0.040), (-0.158, 0.040), (-0.362, 0.040), (-0.480, 0.046))


def shell(sides=18):
    """The cask from far away: one round wall, on which the hoops are only painted."""
    turns = [2 * math.pi * i / sides for i in range(sides + 1)]
    cuts = sorted([LOW, HIGH, *(z + side * width / 2 for z, width in HOOPS for side in (-1, 1))])
    left, _, end = kit.board(WOOD, 4)
    for number, (a, b) in enumerate(zip(cuts, cuts[1:])):
        iron = any(z - width / 2 - 1e-6 <= a < z + width / 2 - 1e-6 for z, width in HOOPS)
        net = [[around(t, radius(z) + 0.0036 * iron, z) for t in turns] for z in (a, b)]
        yield kit.grid("wall", net, IRON if iron else WOOD, [[(left + 0.02 + 0.2 * abs(i % 4 - 2) / 2, end + 0.1 + z - LOW) for i in range(sides + 1)] for z in (a, b)], sharp=60)
    for edge, inner in ((HIGH, HIGH - CHIME), (LOW, LOW + CHIME)):
        net = [[around(t, radius(z) - inset, z) for t in turns] for z, inset in ((edge, 0), (edge, THICK), (inner, THICK))]
        uvs = [[(left + 0.02 + 0.2 * abs(i % 4 - 2) / 2, end + 0.1 + far) for i in range(sides + 1)] for far in (0, THICK, THICK + CHIME)]
        yield kit.grid("rim", net if edge == HIGH else net[::-1], WOOD, uvs if edge == HIGH else uvs[::-1], sharp=50)


def build(level):
    yield from staves(level) if level < 2 else shell()
    yield from head(HIGH - CHIME + 0.006, 1, level)
    yield from head(LOW + CHIME - 0.006, -1, level)
    if level < 2:
        for seed, (z, width) in enumerate(HOOPS): yield from hoop(z, width, level, seed)
    if level == 0: yield from bung(level)


kit.save("barrel", build)
