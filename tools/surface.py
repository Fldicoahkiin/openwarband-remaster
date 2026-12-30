"""Building blocks for textures made by a script: noise that repeats without a seam, and the pictures that follow from
one height map. Rows go down the picture, columns to the right, and heights are metres."""

import pathlib

import numpy as np
from PIL import Image

HOME = pathlib.Path(__file__).resolve().parent.parent


class Sheet:
    """A square of `metres` by `metres` with `size` pixels on each side."""

    def __init__(self, size, metres, seed):
        self.size, self.metres, self.random = size, metres, np.random.default_rng(seed)
        self.x = (np.arange(size, dtype=np.float32) + 0.5) * metres / size

    def noise(self, across, down=None, soft=1.0):
        """Smooth noise with spots about this many metres wide and high. Average 0, spread 1.
        A `soft` below 1 adds finer detail, above 1 leaves only the big shapes."""
        down = down or across
        fx = np.fft.rfftfreq(self.size, self.metres / self.size).astype(np.float32) * across
        fy = np.fft.fftfreq(self.size, self.metres / self.size).astype(np.float32)[:, None] * down
        far = np.sqrt(fx * fx + fy * fy)
        shape = far * np.exp(-far * far * 2) if soft >= 1 else np.where(far > 0.3, np.maximum(far, 0.3) ** -(1 + 2 * soft), 0)
        out = np.fft.irfft2(np.fft.rfft2(self.random.standard_normal((self.size, self.size), np.float32)) * shape, (self.size, self.size)).astype(np.float32)
        return (out - out.mean()) / out.std()

    def blur(self, picture, metres):
        fx = np.fft.rfftfreq(self.size, self.metres / self.size).astype(np.float32)
        fy = np.fft.fftfreq(self.size, self.metres / self.size).astype(np.float32)[:, None]
        return np.fft.irfft2(np.fft.rfft2(picture.astype(np.float32)) * np.exp(-2 * (np.pi * metres) ** 2 * (fx * fx + fy * fy)), picture.shape).astype(np.float32)

    def normal(self, height):
        """The slope as a normal map: red to the right, green up."""
        step = 2 * self.metres / self.size
        right = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / step
        up = (np.roll(height, 1, 0) - np.roll(height, -1, 0)) / step
        long = np.sqrt(right * right + up * up + 1)
        return np.stack([-right / long, -up / long, 1 / long], -1) * 0.5 + 0.5

    def occlusion(self, height, strength=1.0):
        """How much of the sky the hollows see, from 0 to 1."""
        out = np.ones_like(height)
        for reach in (0.002, 0.006, 0.02):
            out *= 1 - np.clip((self.blur(height, reach) - height) / reach * strength, 0, 0.6)
        return out


def smooth(low, high, value):
    t = np.clip((value - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, amount):
    amount = np.asarray(amount, np.float32)
    return a + (b - a) * (amount[..., None] if amount.ndim == 2 else amount)


def save(name, color, normal, occlusion, roughness, metal, height=None):
    """Writes originals/<name>/*.png in full size. Then run: python tools/originals.py <name>"""
    folder = HOME / "originals" / name
    folder.mkdir(parents=True, exist_ok=True)
    grain = np.random.default_rng(0).random(roughness.shape, np.float32)[..., None] - 0.5
    pictures = {"color": color, "normal": normal, "orm": np.stack([occlusion, roughness, np.broadcast_to(np.float32(metal), roughness.shape)], -1)}
    for kind, picture in pictures.items():
        Image.fromarray(np.clip(picture * 255 + grain * (kind != "orm") + 0.5, 0, 255).astype(np.uint8)).save(folder / f"{kind}.png")
    if height is not None:
        low, high = float(height.min()), float(height.max())
        Image.fromarray(np.round((height - low) / (high - low) * 65535).astype(np.uint16)).save(folder / "height.png")
        print(f"height.png: black to white is {(high - low) * 1000:.1f} mm")
