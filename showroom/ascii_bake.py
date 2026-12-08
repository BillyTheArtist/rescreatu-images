#!/usr/bin/env python3
"""THE LETTERING, as a still.

Tattoo's portrait is baked frame by frame because it is alive. The showroom
cannot do that: there are sixty-odd creatures on three pages and they are
the site's own images. So the same pipeline runs once per creature and
comes out as a transparent WebP - value-driven ramp, the Night inks with a
hue push from the art, a dim dot body for the blacks, a little bloom and
the scanline. The lettering carries the picture; there is no bitmap of the
art underneath it at all.

Imported by build_showroom.py. Reads R/ink/build_ink.py for the palette and
the ramp function and writes nothing there.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "ink"))
import build_ink as B                                    # noqa: E402

CELL_W, CELL_H = B.CELL_W, B.CELL_H
FONT_PX = B.FONT_PX
RAMP = B.PV_RAMP

# the v9 portrait's own numbers, the ones Billy signed off on
RAMP_CURVE = 0.90
RAMP_BIAS = 0.18
RAMP_COL_C = 0.60
INK_FLOOR = 0.46
INK_CURVE = 0.80
HUE_PUSH = 0.92
HUE_PUSH_LO = 0.88
INK_GAIN = 1.00
INK_GAIN_LO = 0.96
MUTE_END = 0.62
GP_TERM = 1.0
GP_FILL = 0.03
GP_GLOW = 0.385
GP_BLOOMK = 0.55
GP_BLOOM_T = 0.62
GP_HAZE = 0.10
GP_SCAN = 0.26
LETTER_BLUR = 0.62
# the faint wash of the real art under the lettering, as on Tattoo: it is
# what makes the shapes cohere at thumbnail size without ever carrying the
# picture itself
ART_K = 0.07
ART_SOFT = 1.3
ART_HOLD = 0.75

_ATLAS = None


def atlas():
    """One bitmap per ramp character, so the whole creature is a gather."""
    global _ATLAS
    if _ATLAS is None:
        fo = ImageFont.truetype(B.mono_ttf([]), FONT_PX)
        a = np.zeros((len(RAMP), CELL_H, CELL_W), np.float32)
        for i, ch in enumerate(RAMP):
            im = Image.new("L", (CELL_W, CELL_H), 0)
            ImageDraw.Draw(im).text((CELL_W / 2.0, CELL_H / 2.0), ch, 255,
                                    font=fo, anchor="mm")
            a[i] = np.asarray(im).astype(np.float32) / 255.0
        _ATLAS = a
    return _ATLAS


def _smoothstep(e0, e1, x):
    t = np.clip((x - e0) / max(1e-6, e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def letter_image(src_path, target_w, mute=True, gain=1.0):
    """Letter one RGBA image. Returns an RGBA PIL image, background clear."""
    im = Image.open(src_path).convert("RGBA")
    bb = im.getbbox()
    if bb:
        im = im.crop(bb)
    cols = max(8, int(round(target_w / float(CELL_W))))
    rows = max(8, int(round(im.height * (cols * CELL_W) / float(im.width)
                            / CELL_H)))
    sm = im.resize((cols, rows), Image.LANCZOS)
    arr = np.asarray(sm).astype(np.float32) / 255.0
    rgb, al = arr[..., :3], arr[..., 3]
    on = al > 0.35
    if not on.any():
        on = al > 0.05
    if not on.any():
        return None

    val = rgb.max(axis=2)
    mn = rgb.min(axis=2)
    sat = np.where(val > 1e-4, (val - mn) / np.maximum(val, 1e-4), 0.0)

    lo = float(np.percentile(val[on], 2))
    hi = float(np.percentile(val[on], 98))
    vm = np.clip((val - lo) / max(1e-3, hi - lo), 0, 1)

    ri = np.clip(np.round((vm ** RAMP_CURVE) * (len(RAMP) - 1)), 0,
                 len(RAMP) - 1).astype(np.int32)
    ri = np.where(on, np.maximum(ri, 1), 0).astype(np.int32)
    v0 = (ri / float(len(RAMP) - 1)).astype(np.float32)
    bright = np.where(on, INK_FLOOR + (1 - INK_FLOOR) * vm ** INK_CURVE, 0.0)

    rc = B.ramp_col(np.clip(RAMP_BIAS + (1 - RAMP_BIAS) * vm ** RAMP_COL_C,
                            0, 1)).astype(np.float32)

    # the brightness and hue ease down the body, exactly as Tattoo's does
    ir = np.nonzero(on.any(axis=1))[0]
    r0, r1 = int(ir[0]), int(ir[-1])
    yf = (np.arange(rows) - r0) / max(1.0, float(r1 - r0))
    mu = _smoothstep(0.0, MUTE_END, np.clip(yf, 0, 1))[:, None]
    if not mute:
        mu = mu * 0.0
    hp = HUE_PUSH + (HUE_PUSH_LO - HUE_PUSH) * mu
    gn = (INK_GAIN + (INK_GAIN_LO - INK_GAIN) * mu) * gain

    hdir = rgb / np.maximum(1e-4, val[..., None])
    push = (np.clip((sat - 0.10) * 2.6, 0, 1) * hp)[..., None]
    rc = rc * (1 - push) + rc * hdir * push
    rc = np.clip(rc / np.maximum(1.0, rc.max(axis=2, keepdims=True)), 0, 1)
    bright = bright * gn

    # ---- up to pixels -----------------------------------------------------
    ph, pw = rows * CELL_H, cols * CELL_W
    g = atlas()[ri].transpose(0, 2, 1, 3).reshape(ph, pw).astype(np.float32)

    def up(a):
        return np.repeat(np.repeat(a, CELL_H, 0), CELL_W, 1)

    v0p, brp = up(v0), up(bright)
    rcp = up(rc)
    onf = np.asarray(Image.fromarray((up(on.astype(np.float32)) * 255)
                                     .astype(np.uint8), "L")
                     .filter(ImageFilter.GaussianBlur(CELL_W * 0.9))
                     ).astype(np.float32) / 255.0

    yrow = np.arange(ph, dtype=np.float32)
    scan = (1 - GP_SCAN * (0.5 + 0.5 * np.cos(
        yrow * 2 * math.pi / max(2.0, CELL_H * 0.5))))[:, None]

    inkv = v0p * g + GP_TERM * (0.12 + 0.95 * g) + GP_FILL * (0.05 + 0.30 * v0p)
    inkv = inkv * brp * scan * onf
    letter = rcp * inkv[..., None]

    L = np.array([0.2126, 0.7152, 0.0722], np.float32)
    lum = np.maximum(letter @ L, 1e-4)
    cut = letter * (np.maximum(0.0, lum - GP_BLOOM_T) / lum)[..., None]
    bi = np.asarray(Image.fromarray(np.clip(cut * 255, 0, 255).astype(np.uint8),
                                    "RGB")
                    .resize((max(1, pw // 8), max(1, ph // 8)), Image.BOX)
                    .filter(ImageFilter.GaussianBlur(2.2))
                    .resize((pw, ph), Image.BILINEAR)).astype(np.float32) / 255.
    letter = letter + rcp * ((bi @ L) * GP_GLOW * GP_BLOOMK
                             * (0.30 + 0.70 * g))[..., None]
    letter = letter + bi * GP_HAZE

    lb = np.asarray(Image.fromarray(np.clip(letter * 255, 0, 255)
                                    .astype(np.uint8), "RGB")
                    .filter(ImageFilter.GaussianBlur(LETTER_BLUR))
                    ).astype(np.float32)
    # THE ART, VERY FAINT AND SMOOTHED, and held back wherever the lettering
    # is already bright, so it never becomes the picture
    art = np.asarray(im.convert("RGB").resize((pw, ph), Image.LANCZOS)
                     .filter(ImageFilter.GaussianBlur(CELL_W * ART_SOFT))
                     ).astype(np.float32)
    bll = np.clip((lb / 255.0) @ L, 0, 1)
    out = np.clip(lb + art * (ART_K * onf * (1.0 - ART_HOLD * bll))[..., None],
                  0, 255)
    # THE BACKGROUND GOES AWAY, not to black: these sit on a moving room, so
    # a black plate would be a solid un-lettered slab. Alpha follows the ink.
    # the dark creatures keep a DIM DOT BODY - the floor rides the glyph
    # coverage, so it is dots that survive, never a solid plate
    a = np.clip((out @ L) / 255.0 * 3.4 + 0.45 * g * onf, 0, 1) * onf
    rgba = np.dstack([out, np.clip(a * 255, 0, 255)]).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")
