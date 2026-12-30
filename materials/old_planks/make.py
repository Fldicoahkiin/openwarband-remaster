#!/usr/bin/env python3
"""Draws old, weathered boards. Run from the root of the repository: python materials/old_planks/make.py [pixels]"""

import pathlib
import sys
import tomllib

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools"))
from surface import Sheet, mix, save, smooth

with (pathlib.Path(__file__).parent / "material.toml").open("rb") as file: FORM = tomllib.load(file)
METRES, BOARDS = FORM["metres"], FORM["boards"]


def color(*rgb): return np.array(rgb, np.float32) / 255


FRESH, LATE, GREY = color(150, 125, 94), color(88, 67, 47), color(139, 131, 118)
DIRT, KNOT, IRON, RUST = color(50, 41, 32), color(66, 45, 30), color(58, 54, 52), color(92, 56, 35)


def draw(size):
    sheet = Sheet(size, METRES, 7)
    random = np.random.default_rng(11)
    pixel = METRES / size
    noise = sheet.noise
    shape = (size, size)
    warp, fine_warp = noise(0.10, 0.9), noise(0.018, 0.35)
    fibre = 0.6 * noise(0.0016, 0.10) + 0.4 * noise(0.0035, 0.35)
    pores = noise(0.0012, 0.018)
    streaks, hairs = noise(0.010, 0.55, 0.45), noise(0.0022, 0.05)
    hewn, blotch, grime, sway = noise(0.16, 0.10), noise(0.10, 0.75, 0.35), noise(0.04, 0.16, 0.35), noise(0.5, 0.9)
    edge_noise = noise(0.03, 0.05, 0.6)

    late, knots, crack, nail, stain, edge, tone = (np.zeros(shape, np.float32) for _ in range(7))
    base, warmth = np.zeros(shape, np.float32), np.zeros(shape, np.float32)
    for left, right, joint in BOARDS:
        cols = slice(round(left / pixel), round(right / pixel))
        wide = right - left
        x = (sheet.x[cols] - (left + right) / 2)[None, :]
        along = ((sheet.x - joint) % METRES)[:, None]
        turn = tuple(random.integers(0, size, 2))

        def own(field): return np.roll(field[:, np.arange(cols.start - turn[1], cols.stop - turn[1]) % size], turn[0], 0)

        # Growth rings of a trunk that is not quite straight, cut along its length.
        bend = np.interp(along[:, 0], np.linspace(0, METRES, 7), random.normal(0, 0.018, 7))[:, None]
        bend = sheet_smooth(bend, size // 12)
        deep = sheet_smooth(np.interp(along[:, 0], np.linspace(0, METRES, 6), random.uniform(0.004, 0.05, 6))[:, None], size // 10)
        rings = np.sqrt((x - random.uniform(-0.3, 0.3) * wide - bend) ** 2 + deep ** 2) / random.uniform(0.0045, 0.0075)
        rings = rings + 0.55 * own(warp) + 0.13 * own(fine_warp)
        dark = np.zeros((size, cols.stop - cols.start), np.float32)
        for _ in range(random.integers(1, 4)):
            at_x, at, radius = random.uniform(-0.36, 0.36) * wide, random.uniform(0.15, METRES - 0.15), random.uniform(0.006, 0.015)
            far = np.sqrt((x - at_x) ** 2 + ((along - at) / 1.35) ** 2 + (0.0012 * own(edge_noise)) ** 2) / radius
            rings = rings + 4.5 * np.exp(-(far / 2.6) ** 2)
            inside = smooth(1.12, 0.86, far)
            dark = np.maximum(dark, inside * (0.72 + 0.28 * np.sin(far * radius / 0.0011)))
            dark = np.maximum(dark, 0.5 * np.exp(-((far - 1.05) / 0.16) ** 2))
        part = rings % 1
        late[:, cols] = part ** 2.2 * smooth(1.0, 0.86, part) * np.clip(0.80 + 0.40 * own(streaks), 0.15, 1.3)
        knots[:, cols] = dark

        # Splits run with the grain, most of them from the ends of a board.
        for _ in range(random.integers(7, 13)):
            length = random.uniform(0.07, 0.55)
            start = random.choice([0.0, METRES - length, random.uniform(0, METRES - length)])
            rows = np.nonzero((along[:, 0] >= start) & (along[:, 0] <= start + length))[0]
            t = (along[rows, 0] - start) / length
            path = random.uniform(-0.44, 0.44) * wide + bend[rows, 0] * 0.6 + 0.0011 * own(edge_noise)[rows, 5]
            taper = (1 - t) if start == 0 else t if start == METRES - length else np.sin(np.pi * t)
            half = random.uniform(0.0004, 0.0013) * taper ** 0.6
            window = np.arange(-6, 7) if size < 2048 else np.arange(-10, 11)
            spots = np.round((path + wide / 2) / pixel).astype(int)[:, None] + window
            gap = np.abs((spots + 0.5) * pixel - wide / 2 - path[:, None])
            value = smooth(half[:, None] + pixel, half[:, None] * 0.4, gap) * np.minimum(1, half[:, None] / 0.0004)
            inside = (spots >= 0) & (spots < cols.stop - cols.start)
            rr, cc = np.broadcast_to(rows[:, None], spots.shape)[inside], spots[inside] + cols.start
            crack[rr, cc] = np.maximum(crack[rr, cc], value[inside])

        # Two hand-made nails hold each end.
        for at in (0.034, METRES - 0.034):
            for side in (-1, 1):
                nx, ny = side * wide * random.uniform(0.28, 0.34), at + random.uniform(-0.006, 0.006)
                angle = random.uniform(0, 1.5)
                u, v = (x - nx) * np.cos(angle) + (along - ny) * np.sin(angle), (along - ny) * np.cos(angle) - (x - nx) * np.sin(angle)
                head = (np.abs(u) ** 3 + np.abs(v) ** 3) ** (1 / 3) / random.uniform(0.0048, 0.0062)
                nail[:, cols] = np.maximum(nail[:, cols], smooth(1.08, 0.80, head) * (1 - 0.35 * np.clip(head, 0, 1) ** 2))
                spread = np.exp(-((x - nx) / 0.007) ** 2 - ((along - ny) / (0.05 + 0.02 * own(edge_noise)[:, :1])) ** 2)
                stain[:, cols] = np.maximum(stain[:, cols], spread * 0.8)

        side = wide / 2 - np.abs(x) - 0.0022 - 0.0009 * own(edge_noise)
        ends = np.minimum(along, METRES - along) - 0.0018 - 0.0008 * own(edge_noise)
        edge[:, cols] = np.minimum(side, ends)
        base[:, cols] = random.uniform(-0.0012, 0.0012) - 0.0014 * (x / wide * 2) ** 2
        tone[:, cols], warmth[:, cols] = random.normal(0, 0.075), random.normal(0, 0.5)

    gone = smooth(0.0006, -0.0006, edge)
    # Weather opens countless hair cracks between the fibres.
    checks = smooth(1.35, 2.3, hairs + 0.45 * streaks) * (1 - knots)
    crack = np.maximum(crack * (1 - nail), 0)
    worn = np.clip(0.5 + 0.20 * blotch - 0.4 * smooth(0.0, 0.02, edge) + 0.35 * hewn, 0, 1)
    round_off = -0.0030 * (1 - np.clip(edge / 0.005, 0, 1)) ** 2
    height = (base + round_off + 0.00042 * hewn + 0.00028 * late + 0.00016 * fibre - 0.00010 * smooth(0.9, 2.4, pores)
              - 0.0026 * crack - 0.00035 * checks + 0.0004 * knots + 0.0021 * nail)
    height = height * (1 - gone) - 0.0095 * gone

    grey = np.clip(0.55 + 0.17 * blotch + 0.10 * sway + 0.13 * fibre + 0.10 * streaks, 0, 1)
    picture = mix(FRESH, LATE, np.clip(late * 0.68 + 0.16 * fibre + 0.07 * streaks + 0.10, 0, 1))
    picture = mix(picture, GREY * (0.80 + 0.28 * (1 - late))[..., None], grey * 0.62)
    picture = mix(picture, KNOT, knots * 0.80)
    picture = picture * (1 + tone + 0.065 * fibre + 0.045 * streaks + 0.03 * sway)[..., None]
    picture = picture * (1 + warmth[..., None] * np.array([0.030, 0.0, -0.045], np.float32))
    filth = np.clip(0.12 + 0.10 * grime + 0.26 * smooth(0.014, 0.001, edge) + 0.18 * smooth(0.9, 2.4, pores), 0, 0.85)
    picture = mix(picture, DIRT, filth)
    picture = mix(picture, picture * 1.16 + 0.015, worn * smooth(0.010, 0.002, np.abs(edge - 0.005)) * 0.7)
    picture = mix(picture, RUST, stain * 0.42 * (1 - nail))
    picture = mix(picture, DIRT * 0.72, np.maximum(np.maximum(crack * 0.85, checks * 0.42), gone * 0.9))
    picture = mix(picture, mix(IRON, RUST, np.clip(0.4 + 0.35 * grime, 0, 1)), smooth(0.1, 0.4, nail))

    rough = 0.80 + 0.04 * fibre + 0.06 * late - 0.15 * worn + 0.12 * filth + 0.03 * streaks + 0.10 * checks
    rough = np.where(nail > 0.2, 0.62 + 0.08 * grime, rough)
    rough = np.clip(np.maximum(rough, gone * 0.95), 0.42, 0.98)
    save("old_planks", picture, sheet.normal(height), sheet.occlusion(height, 0.9), rough, 0, height)


def sheet_smooth(line, reach):
    """Takes the corners out of a line that repeats."""
    kernel = np.hanning(reach + 2)
    kernel /= kernel.sum()
    wrapped = np.concatenate([line[-reach:, 0], line[:, 0], line[:reach, 0]])
    return np.convolve(wrapped, kernel, "same")[reach:-reach, None].astype(np.float32)


if __name__ == "__main__": draw(int(sys.argv[1]) if len(sys.argv) > 1 else 4096)
