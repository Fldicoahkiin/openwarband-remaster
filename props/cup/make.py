"""Throw a small slipware beaker. From the root: blender -b --python-exit-code 1 -P props/cup/make.py"""

import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools"))
import kit

# Radius and height in mm, from the recess under the foot to the floor inside.
# The support ring is at z = -0.131 m. The throwing axis is 18.5 mm in front of the origin.
PROFILE = [
    (33, 3.4), (38, 3), (40, 0.55), (41.5, 0), (45, 0), (46.5, 1.5), (47, 5), (46.5, 7),
    (44, 10), (43.6, 14), (45, 21), (49, 32), (55, 48), (61, 66), (65.5, 84), (68, 101),
    (68.6, 111), (69.8, 114), (69, 117), (69.2, 132), (68.7, 140), (69.8, 142), (68.5, 145),
    (68.6, 151), (71.5, 157), (73.8, 162), (73.7, 166.5), (72, 169.7), (69, 170.6),
    (66, 169.3), (64.7, 167), (64, 162), (61.7, 151), (62, 126), (61.5, 103), (59.5, 84),
    (54.5, 66), (47.5, 48), (40, 28), (37, 20), (33, 16),
]
RINGS = (
    tuple(i for i in range(len(PROFILE)) if i not in {2, 8, 12, 19, 31, 37}),
    (0, 3, 4, 6, 9, 11, 13, 15, 17, 20, 21, 23, 25, 27, 28, 30, 32, 34, 36, 38, 40),
    (0, 4, 6, 9, 13, 17, 23, 25, 27, 29, 32, 34, 40),
)
SIDES = (42, 24, 16)
MATERIAL = "olive_slipware"
ATLAS, LIP = 460, 28


def point(radius, height, angle):
    """A slight wobble left by the wheel, shared by both sides of the wall."""
    t = height / 171
    ripple = 0.43 * math.cos(2 * angle + t) + 0.32 * math.sin(3 * angle - 2 * t)
    ripple += 0.17 * math.cos(7 * angle + 3 * t) + 0.08 * math.sin(11 * angle)
    r = radius + (0.48 + 0.52 * t) * ripple
    x = r * math.cos(angle) + 0.46 * math.sin(5 * t)
    y = r * math.sin(angle) - 18.5 + 0.33 * math.sin(3.6 * t)
    z = height - 131 + t * (0.51 * math.sin(3 * angle) + 0.26 * math.sin(5 * angle - t))
    return x / 1000, y / 1000, z / 1000


def build(level):
    """One closed surface. Reuse the full profile's arc lengths at each level of detail."""
    arc = [0]
    for a, b in zip(PROFILE, PROFILE[1:]):
        arc.append(arc[-1] + math.dist(a, b))
    v = [(186 + arc[LIP] - arc[index]) / ATLAS for index in RINGS[level]]
    n = SIDES[level]
    angles = [math.tau * i / n + math.pi / 2 for i in range(n)]
    vertices = [point(*PROFILE[index], a) for index in RINGS[level] for a in angles]
    faces, uv = [], []
    for j in range(len(v) - 1):
        for i in range(n):
            a, b = j * n + i, j * n + (i + 1) % n
            faces.append((a, b, b + n, a + n))
            left, right = i / n, (i + 1) / n
            uv.append([(left, v[j]), (right, v[j]), (right, v[j + 1]), (left, v[j + 1])])

    # Circular islands avoid a pinched pole. Winding reverses underneath the foot.
    for ring, centre_x, centre_z, direction in [(0, 75, 3.4, -1), (len(v) - 1, 218, 16, 1)]:
        centre = len(vertices)
        vertices.append((0, -0.0185, (centre_z - 131) / 1000))
        disc = [((centre_x + 33 * math.cos(a)) / ATLAS, (420 - 33 * math.sin(a) * direction) / ATLAS)
                for a in angles]
        for i in range(n):
            k = (i + direction) % n
            faces.append((centre, ring * n + i, ring * n + k))
            uv.append([(centre_x / ATLAS, 420 / ATLAS), disc[i], disc[k]])
    return [kit.mesh("beaker", vertices, faces, MATERIAL, uv, sharp=75)]


kit.save("cup", build)
