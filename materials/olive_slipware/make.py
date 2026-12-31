"""Draw the cup's slipware atlas. From the repository root run
python materials/olive_slipware/make.py and python tools/originals.py olive_slipware.
"""

import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools"))
from surface import Sheet, mix, save, smooth


def rgb(r, g, b):
    return np.array([r, g, b], np.float32) / 255


def draw():
    sheet = Sheet(1024, 0.46, 173)
    noise = sheet.noise
    x, y = sheet.x[None, :] * 1000, sheet.x[:, None] * 1000
    turn = x / 460 * (2 * np.pi)
    cloud = noise(0.038, 0.055)
    flow = noise(0.012, 0.061, 0.65)
    clay = noise(0.005, 0.003, 0.55)
    grit = noise(0.0011)
    # Atlas distances in mm. The interior floor has a round UV island below the strip.
    floor = (y > 383) & (x > 175) & (x < 261)
    under = (y > 383) & (x > 35) & (x < 115)
    well, base = 23.134, 379.910  # Ends of the unrolled profile in mm.
    h = np.where(floor, well + np.hypot(x - 218, y - 420) - 33, y)
    h = np.where(under, base + 33 - np.hypot(x - 75, y - 420), h)

    # Match each disc to the strip in a common polar frame across the cut.
    theta = np.where(floor, np.arctan2(218 - x, 420 - y), turn)
    theta = np.where(under, np.arctan2(75 - x, y - 420), theta)
    wobble = smooth(0, 8, np.minimum(h - well + 33, base + 33 - h))
    free = smooth(1.0, 9.0, np.minimum(abs(h - well), abs(h - base)))
    radial = np.sin(theta * 3 + 0.8 + h * 0.12) * 0.63 + np.sin(theta * 5 - h * 0.19) * 0.34
    cloud = cloud * free + radial * (1 - free)
    flow *= free
    clay *= 0.42 + 0.58 * free
    track = h + wobble * (0.57 * np.sin(theta + 1) + 0.38 * np.sin(theta * 3)) + 0.12 * cloud + 0.05 * clay
    wheel = 0.55 * np.sin(track * 1.42 + 0.48 * cloud) + 0.29 * np.sin(track * 2.15)
    wheel += 0.42 * noise(0.037, 0.0028) * free * ~(under | floor)

    # The dipped edge runs farther down the belly in a few places.
    edge = 310 + 4.8 * np.sin(turn * 2) + 1.9 * cloud + 0.9 * flow + 0.34 * clay
    wet = edge - h
    for place, width, length in [(77, 3, 11), (183, 4, 21), (193, 2, 13), (272, 3.2, 14), (398, 4, 17)]:
        # A narrow tongue widens at the edge and ends in a bead of glaze.
        dx = x - place + 0.42 * flow + 0.12 * clay
        z = h - 310 - 4.8 * np.sin(turn * 2)
        bead = np.exp(-((z - length) / width) ** 2)
        reach = width * (0.82 + 0.31 * bead + 0.7 * np.exp(-(z / 4.8) ** 2))
        distance = np.hypot(dx, np.maximum(0, z - length))
        wet = np.maximum(wet, reach - distance)
    glaze = smooth(-1.1, 1.4, wet)
    pool = np.exp(-((wet - 1.8) / 2.8) ** 2)

    # Slip squeezed from a horn onto the leather-hard pot.
    def trail(at, width):
        distance = abs(track - at)
        return smooth(width + 0.54, width - 0.50, distance + 0.13 * grit + 0.12 * clay)

    amplitude = 6.15 + 0.65 * np.sin(5 * turn - 1) + 0.32 * cloud
    phase = 12 * turn + 0.56 * np.sin(3 * turn) + 0.18 * np.cos(7 * turn)
    wave = 233 + amplitude * np.sin(phase)
    slip = np.maximum(trail(222, 1.15), trail(244, 1.2))
    slip = np.maximum(slip, trail(wave, 1.43 + 0.26 * cloud + 0.23 * np.cos(12 * turn)))

    dot_x = 6.1 * np.cos(phase) + 0.24 * clay
    dot_y = track - 233 + 4.5 * np.sin(phase) + 0.21 * cloud
    dots = smooth(2.2, 1.28, np.hypot(dot_x, dot_y) + 0.23 * cloud + 0.1 * grit)
    slip = np.maximum(slip, dots)

    lip = np.exp(-((track - 186) / 4.6) ** 2)
    foot = np.exp(-((h - 368.5) / 3.3) ** 2)
    speck = smooth(1.84, 2.75, noise(0.0021) + 0.22 * grit)
    speck *= smooth(0.0, 0.68, free)
    pores = smooth(1.25, 2.5, grit)
    # High spots are rubbed smooth. Small pits at the drinking edge expose the clay.
    grip = np.exp(-((h - 278) / 21) ** 2) * smooth(-0.55, 1.45, cloud + 0.4 * flow)
    loss = smooth(1.4, 2.45, noise(0.0035, 0.002) + 0.36 * grit) * (lip ** 2 + foot)
    glaze *= 1 - loss
    grooves = trail(218, 0.59) + trail(248, 0.62)
    grain = (0.043 * clay + 0.032 * grit - 0.085 * pores) * (1 - 0.67 * glaze)
    relief = 0.064 * wheel + 0.08 * cloud + grain + 0.19 * glaze + 0.24 * pool
    relief += 0.22 * sheet.blur(slip, 0.00052) - 0.085 * speck
    relief -= 0.16 * sheet.blur(grooves, 0.00040) + 0.21 * loss
    relief += 0.08 * dots
    height = relief * 0.001

    kiln = 0.48 + 0.13 * cloud + 0.08 * flow + 0.055 * clay
    body = mix(rgb(103, 55, 36), rgb(179, 125, 85), kiln)
    body = mix(body, rgb(175, 122, 83), 0.75 * foot)
    depth = 0.56 + 0.12 * cloud + 0.082 * flow + 0.043 * wheel - 0.24 * pool
    glass = mix(rgb(39, 47, 27), rgb(114, 124, 62), depth - 0.28 * grooves)
    glass = mix(glass, rgb(187, 128, 57), (0.64 + 0.11 * cloud) * lip)
    color = mix(body, glass, glaze)
    color = mix(color, rgb(209, 177, 104), slip * (0.84 + 0.06 * cloud))
    color = mix(color, rgb(55, 32, 19), 0.73 * speck)
    color = mix(color, rgb(176, 120, 76), loss)
    color += (0.015 * grit + 0.01 * clay - 0.03 * pores)[..., None]

    rough = 0.77 - 0.46 * glaze + 0.028 * cloud + 0.03 * grit + 0.05 * speck
    rough += 0.04 * slip - 0.11 * foot - 0.04 * lip - 0.092 * grip - 0.06 * pool
    save("olive_slipware", color, sheet.normal(height), sheet.occlusion(height, 2.1),
         np.clip(rough, 0.18, 0.95), 0, height)


if __name__ == "__main__":
    draw()
