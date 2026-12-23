"""Bake profile.css's per-pet blend layers into plain transparent images.

Old stack, per pet:   room x mask (multiply)  then  screen(portrait)
  out = I + B*M*(1-I)
One normal image with premultiplied colour I and alpha 1-M*(1-I) gives the same
result, so the browser needs no mix-blend-mode. The name strips were screen
only (M = 1). Needs: pip install numpy pillow
"""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image

A = Path(__file__).parent / "assets"


def load(p):
    return np.asarray(Image.open(p).convert("RGB"), dtype=np.float32) / 255


def bake(i, m, out):
    a = 1 - m * (1 - i.max(axis=2))
    rgb = np.where(a[..., None] > 0, i / np.maximum(a, 1e-6)[..., None], 0)
    px = np.dstack([rgb, a]).clip(0, 1)
    Image.fromarray((px * 255 + .5).astype(np.uint8), "RGBA").save(
        out, quality=75, alpha_quality=60, method=6)


def one(mask):
    n = mask.name[:-len("-p.webp")]
    bake(load(A / f"{n}.webp"), load(mask).mean(axis=2), A / f"{n}-c.webp")
    bake(load(A / f"{n}-n.webp"), 1.0, A / f"{n}-nc.webp")
    return n


if __name__ == "__main__":
    with ThreadPoolExecutor(6) as ex:
        done = list(ex.map(one, sorted(A.glob("*-p.webp"))))
    print(len(done), "pets baked")
