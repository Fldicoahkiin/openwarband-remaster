#!/usr/bin/env python3
"""Draws dark, hand-forged iron with rust in its hollows, for bands, hinges and nails.
Run from the root of the repository: python materials/wrought_iron/make.py [pixels]"""

import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools"))
from surface import Sheet, mix, save, smooth

METRES = 1.0


def color(*rgb): return np.array(rgb, np.float32) / 255


SCALE, BARE = color(74, 70, 68), color(138, 130, 122)
RUST, OLD_RUST, DUST = color(104, 68, 47), color(64, 47, 39), color(98, 86, 72)


def draw(size):
    sheet = Sheet(size, METRES, 23)
    random = np.random.default_rng(5)
    noise = sheet.noise

    # Each blow of the hammer leaves a shallow dish; where they meet, the edge stays high.
    blows = random.uniform(0, METRES, (900, 2)).astype(np.float32)
    near = np.full((size, size), 9, np.float32)
    second = near.copy()
    reach = round(0.075 * size)
    for x, y in blows:
        cols, rows = (np.arange(-reach, reach) + round(v / METRES * size) for v in (x, y))
        far = np.hypot((cols + 0.5) * METRES / size - x, ((rows + 0.5) * METRES / size - y)[:, None]).astype(np.float32)
        spot = np.ix_(rows % size, cols % size)
        old, second_old = near[spot], second[spot]
        near[spot] = np.minimum(old, far)
        second[spot] = np.where(far < old, old, np.minimum(second_old, far))
    ridge = smooth(0.010, 0.0, second - near)
    dish = (near / 0.02) ** 2 * 0.5

    broad, patch, speck, grit = noise(0.16, soft=0.3), noise(0.05, soft=0.2), noise(0.010, soft=0.15), noise(0.0018)
    pits = smooth(1.5, 2.6, noise(0.006, soft=0.4) + 0.6 * patch)
    rust = smooth(0.1, 2.3, 0.70 * patch + 0.45 * broad + 0.55 * speck + 0.7 * pits - 0.35 * ridge + 0.15 * grit)
    bare = smooth(0.2, 2.2, ridge + 0.35 * speck - 0.5 * patch - 0.3 * broad) * (1 - rust)

    height = 0.00055 * dish + 0.00012 * ridge + 0.00006 * patch - 0.00045 * pits + rust * (0.00005 + 0.00004 * grit) + 0.00001 * grit
    picture = mix(SCALE, BARE, bare * 0.45)
    picture = mix(picture, mix(OLD_RUST, RUST, np.clip(0.42 + 0.28 * speck + 0.12 * grit, 0, 1)), rust * 0.88)
    picture = mix(picture, OLD_RUST * 0.62, pits * 0.6)
    picture = mix(picture, DUST, np.clip(0.10 + 0.06 * broad, 0, 0.3) * (1 - bare))
    picture = picture * (1 + 0.05 * broad + 0.03 * grit)[..., None]
    rough = np.clip(0.50 - 0.14 * bare + 0.36 * rust + 0.05 * speck + 0.03 * grit + 0.04 * broad, 0.28, 0.96)
    metal = np.clip(1 - 1.05 * smooth(0.25, 0.75, rust), 0, 1)
    save("wrought_iron", picture, sheet.normal(height), sheet.occlusion(height, 1.2), rough, metal, height)


if __name__ == "__main__": draw(int(sys.argv[1]) if len(sys.argv) > 1 else 2048)
