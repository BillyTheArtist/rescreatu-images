#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
INK - a custom Rescreatu pet page for Tattoo (pet id 3519849, owner Vol).

v2. THE WALL IS NOT SYNTHESISED ANY MORE.

v1 drew its own background: tribal outlines lifted from Tattoo's wings and
inked across a glyph grid. Billy, on seeing it: "Not sure what the ASCII is
supposed to be drawing ... it looks like nonsense and bad", and "you do not
have the full archaic ascii aesthetic vision including textures and blur and
noise. These elements are imperative." So this build invents no environment
at all. The wall is one of the SIX REAL ROOM LOOPS captured from
blizzicky.com and already shipping in ../lite/rooms - the renderer that made
them is the one that owns the look, and nothing here second-guesses it.

    --room geode        THE GEODE, and the default. Of the six it is the
                        darkest and the most structural: a crystal web
                        radiating off a point, which is the same reading as
                        Tattoo's six-blade wing fan. garden belongs to the
                        profile and is not offered here as the default.
                        sky | water | cathedral | void | geode all build.

What this build does make is the PORTRAIT, and it now makes it to the room's
own treatment rather than as crisp modern pixels on top of one. Measured off
room-geode.mp4, frames 20 and 40 (see TREATMENT below): soft edges, a lifted
black floor, live grain in the darks, almost no saturation, no hard scanline.
The portrait is baked through the same chain - bloom, blur, grain, lifted
blacks, desaturation - at the room's own glyph scale, so a cell of the
portrait is the same size on screen as a cell of the room behind it. Over
the whole page go the three layers the heavy build used: a jumping grain
tile, a soft scanline, and a vignette, and every piece of browser text wears
a blur and a bloom so nothing on the page is crisp.

No JavaScript. Not a <script>, not an inline handler, not a url that could
become one. The paste is plain HTML from the same small vocabulary the
profile build proved the host keeps, and it is checked against an allow-list
before it is written. `title` is never emitted: the host mangles it.

    <venv>/bin/python build_ink.py [--ref REF] [--room KIND] [--check DIR]
                                   [--sheet PATH]

tattoo.html is the text to paste into the pet page box; tattoo.css is served
beside it from the CDN and all of its own urls are relative. preview.html is
the same page with every url local, for `python3 -m http.server` in this
folder.
"""

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# --------------------------------------------------------------------------- #
# where things come from and go                                               #
# --------------------------------------------------------------------------- #

CDN_REPO = "https://cdn.jsdelivr.net/gh/BillyTheArtist/rescreatu-images"
CDN_DIR = "/ink/"
REF = "main"                                   # --ref REF

PREFIX = "https://www.rescreatu.com"
PET_ID = "3519849"
PET_NAME = "Tattoo"
PET_OWNER = "Vol"
PET_COLOR = "black"
PET_IMG = "https://media.rescreatu.com/pets/33/black/adult.png"

# ---- THE THREE BLANK SHEET VALUES. One edit each when Billy has them. ----
SPECIES_VALUE = "OMNI"
HATCHED_VALUE = "2020-11-18"
# AGE IS A COUNT OF DAYS AND IT MOVES. These two anchor it: the number Billy
# read off the profile and the day he read it. Everything else - the paste's
# fallback, ink/age.css and the daily workflow - counts from here, so a
# missed run self-corrects instead of drifting.
AGE_BASE = 1793
AGE_BASE_DATE = "2026-12-07"
AGE_VALUE = "%d DAYS" % AGE_BASE
# The second stylesheet is deliberately NOT pinned to REF: the workflow
# rewrites it in place on main every day and purges the jsDelivr cache.
AGE_CSS_URL = CDN_REPO + "@main" + CDN_DIR + "age.css"

# ---- THE CORNER MARK'S TWO LINKS. Destinations still to be chosen. -------
MARK_LINK_LABEL = "SHOWROOM"
MARK_LINK_HREF = PREFIX + "/gallery/?u=91195"
# Vol's profile, the URL Billy sent.
PROFILE_HREF = PREFIX + "/profile.php?username=" + PET_OWNER
# ---- THE WAY OUT, now a plain link off the page instead of a CSS toggle --
LEAVE_LABEL = "LEAVE PAGE"
LEAVE_HREF = PREFIX + "/reiflem/bank/"
PET_SRC = os.path.join(ROOT, "lite", "pets", "33", "black", "adult.png")

ROOMS_DIR = os.path.join(ROOT, "lite", "rooms")
KINDS = ["sky", "water", "cathedral", "garden", "void", "geode"]
# ONE LINE TO CHANGE THE WORLD. --room overrides it; everything downstream,
# the paste, the stylesheet and the poster, follows from this name.
ROOM = "geode"
ROOM_LABEL = {"sky": "OPEN SKY", "water": "DEEP WATER", "cathedral": "RELIQUARY",
              "garden": "OVERGROWTH", "void": "THE VOID", "geode": "GEODE"}

# The site's own navigation, so the overlay never strands the reader.
SLOTS = [("HATCHERY", PREFIX + "/hatchery/"),
         ("INVENTORY", PREFIX + "/inventory/"),
         ("EXPLORE", PREFIX + "/explore/"),
         ("SHOPS", PREFIX + "/shops/"),
         ("MERCHANT", PREFIX + "/usershops/"),
         ("RANCHER", PREFIX + "/ranchershop/")]

FONT_WOFF = "fonts/ibm-plex-mono-latin-400-normal.woff2"
FONT_WOFF5 = "fonts/ibm-plex-mono-latin-500-normal.woff2"
LITE_FONTS = os.path.join(ROOT, "lite", "fonts")

FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"

CHECK = None        # --check DIR: where the build drops the stills it reads

# --------------------------------------------------------------------------- #
# TREATMENT - measured off the real loop, not guessed                         #
# --------------------------------------------------------------------------- #
#
# room-geode.mp4, frames 20 and 40 at 1920x1080, measured with PIL/numpy:
#
#   luma            min 0   p01 5-6   median 22-23   p99 96-97   max 250
#   black floor     2.1-2.8% of pixels under 8; 21-24% under 16.  The blacks
#                   are LIFTED - the frame bottoms out around 5, not 0.
#   edge sharpness  mean |dx| 3.94-4.00, p99 28-29.  Crisp 1-px glyph text
#                   runs several times that; the room is softly focused.
#   row banding     even rows / odd rows = 0.9998-1.0008.  THERE IS NO
#                   TWO-ROW SCANLINE.  The horizontal texture in the poster
#                   is the glyph rows themselves; row-mean autocorrelation
#                   is +0.94 at lag 1 and still +0.46 at lag 4, i.e. a soft
#                   vertical fall-off, not alternating lines.
#   grain           high-frequency residual against a 1.6 px blur: std 6.61
#                   over the frame, std 3.63-3.73 in the dark areas alone.
#   color          mean RGB 27.0 / 25.8 / 25.7, a faint warm cast;
#                   mean (max-min)/max saturation 0.089-0.094.
#   vignette        corners / center = 1.085-1.099 on this scene, i.e. the
#                   room has no vignette of its own worth copying - what
#                   little there is comes from the scene. The page's own
#                   vignette is therefore gentle.
#
# Every number below is one of those, or set to hit one of those.
#
# v5, Billy in a browser on v4: "it might be slightly too blurred as well.
# This should definitely still have some blur/texture, but stand out by
# having LESS than the rest of the page making it seem sharper." So the
# portrait keeps a soft focus; it is just a smaller one. 1.15 -> 0.80.
T_BLUR = 0.95        # px, the portrait's own soft focus
T_BLOOM_R = 5.0      # px, the halation radius on bright glyphs
T_BLOOM_K = 0.52     # how much of the blurred bright pass is screened back
T_GRAIN = 4.2        # std of the baked grain
T_FLOOR = 6.0        # the lifted black floor
T_GAIN = 0.94        # headroom for the floor
T_DESAT = 0.22       # how far the portrait is pulled toward its own luma
GRAIN_TILE = 256     # the live grain tile, as the heavy build made it
# v5: "the noise is too impactful and needs to be muted because it is super
# wild and moving a lot and feels in my face". The portfolio's grain is a
# STATIC print texture; this build had it stepping sixteen times a second,
# which is television snow. Four whole-tile steps across twelve seconds is
# a third of a step a second - 48x slower - and the opacity goes to a third.
GRAIN_STEPS = 4      # whole-tile steps in the whole cycle
GRAIN_CYCLE_S = 12   # ...which is this long, so 1/3 of a step a second
GRAIN_OPACITY = 0.14 # was .42

# The name art, exactly the profile build's style A.
NAME_FACE = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
NAME_ROWS = 10
NAME_AR = 0.6
NAME_BODY = "@"
NAME_EDGE = "#"
NAME_T_BODY = 0.45
NAME_T_EDGE = 0.18
NAME_TRACK = 0.08
NAME_WIDE = 0.52
NAME_CAP = 13

# v6. Billy: "the subtle addition of these kind of greens you see in the
# screenshot of the banner styling of my art piece could be a really cool
# rich addition to Tattoo's page... in a more muted way as to not take
# away from the dark vibe". The page's small type is LOOKS.A's own ink
# (L4543, [0.58, 0.86, 0.72]) dimmed, not a green: at these values it
# reads as a cold bone that has been in the same room as the phosphor.
INK = "#060809"
BONE = "#dfe7df"
DIM = "#78907f"
LINE = "#232c27"
RED = None               # sampled from the PNG at build time
GOLD = None              # sampled from the PNG at build time

# --------------------------------------------------------------------------- #
# the portrait                                                                #
# --------------------------------------------------------------------------- #
#
# THE GLYPH CELL IS THE ROOM'S. The rooms are 1920 wide and are shown with
# object-fit:cover, so on a 2560 screen a room glyph lands about 9.3 x 14.7
# screen pixels. The portrait is drawn at 9 x 14 and shown at its own size,
# so a stranger comparing the two is comparing the same cell.
P_CELL_H = 14
P_CELL_W = 9
P_ROWS = 86              # 86 * 14 = 1204 px tall: the hero at 78vh of 1440
PORTRAIT_RAMP = " .:-=+*#%@"


def cdn_base(ref=None):
    return CDN_REPO + "@" + (ref or REF) + CDN_DIR


def hexs(rgb):
    return "#%02x%02x%02x" % tuple(int(max(0, min(255, c))) for c in rgb)


def unhex(s):
    s = s.lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


# --------------------------------------------------------------------------- #
# the font, unwrapped at build time only                                      #
# --------------------------------------------------------------------------- #

def mono_ttf(warn):
    """IBM Plex Mono as a TTF Pillow will open. The repo ships the woff2 the
    page itself wears; fontTools unwraps it to a temporary file so no second
    copy of the face is ever committed."""
    src = os.path.join(HERE, FONT_WOFF)
    if not os.path.isfile(src):
        src = os.path.join(LITE_FONTS, os.path.basename(FONT_WOFF))
    if not os.path.isfile(src):
        warn.append("no IBM Plex Mono woff2 - falling back to a system mono")
        for p in ("/System/Library/Fonts/Menlo.ttc",
                  "/System/Library/Fonts/Monaco.ttf"):
            if os.path.isfile(p):
                return p
        return None
    import tempfile
    from fontTools.ttLib import TTFont
    f = TTFont(src)
    f.flavor = None
    tmp = tempfile.NamedTemporaryFile(suffix=".ttf", delete=False)
    tmp.close()
    f.save(tmp.name)
    return tmp.name


def name_ttf(warn):
    if os.path.isfile(NAME_FACE):
        return NAME_FACE
    warn.append("%s is not on this machine - the name art falls back to the "
                "mono face" % NAME_FACE)
    return mono_ttf(warn)


# --------------------------------------------------------------------------- #
# TATTOO, as build-time ASCII art (profile build, style A)                    #
# --------------------------------------------------------------------------- #

def name_art(text, ttf):
    """(heavy rows, light rows, columns) - the dense cells and the edge cells
    as two layers of one grid, so the page can put a dimmer tone on the edge
    with a second pseudo-element and no second element."""
    from PIL import Image, ImageDraw, ImageFont
    text = text.upper()
    px = 360
    font = ImageFont.truetype(ttf, px)
    im = Image.new("L", (px * max(1, len(text)) * 2 + 400, px * 3), 0)
    d = ImageDraw.Draw(im)
    x = 200.0
    for ch in text:
        d.text((x, px), ch, font=font, fill=255, anchor="ls")
        x += d.textlength(ch, font=font) + px * NAME_TRACK
    bb = im.getbbox()
    if not bb:
        return [], [], 0
    im = im.crop(bb)
    w, h = im.size
    cell_h = h / float(NAME_ROWS)
    cols = max(1, int(round(w / (cell_h * NAME_AR))))
    small = im.resize((cols, NAME_ROWS), Image.BOX)
    heavy, light = [], []
    for y in range(NAME_ROWS):
        hr, lr = [], []
        for x in range(cols):
            c = small.getpixel((x, y)) / 255.0
            hr.append(NAME_BODY if c >= NAME_T_BODY else " ")
            lr.append(NAME_EDGE if NAME_T_EDGE <= c < NAME_T_BODY else " ")
        heavy.append("".join(hr))
        light.append("".join(lr))
    return heavy, light, cols


def css_str(rows):
    """One CSS string, rows joined by a newline. \\00000a and not \\A: a
    six-digit escape does not eat the space that starts the next row."""
    return "\\00000a".join(r.replace("\\", "\\\\").replace('"', '\\"')
                           for r in rows)


# --------------------------------------------------------------------------- #
# the two colors, taken out of Tattoo's own art                              #
# --------------------------------------------------------------------------- #

def sample_palette(path):
    """The exact red and the exact gold, as the median of the pixels that are
    unarguably one or the other. Nothing here picks a color by eye."""
    import numpy as np
    from PIL import Image
    im = Image.open(path).convert("RGBA")
    a = np.asarray(im).astype(np.int16)
    rgb, al = a[..., :3], a[..., 3]
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    solid = al > 200
    reds = solid & (r > 90) & (r > g * 2 + 20) & (r > b * 2 + 20)
    golds = solid & (r > 150) & (g > 90) & (g < r - 25) & (b < g - 40)
    out = {}
    for key, m, fb in (("red", reds, (176, 24, 28)),
                       ("gold", golds, (214, 170, 42))):
        if int(m.sum()) < 40:
            out[key] = fb
            continue
        px = rgb[m]
        lum = px[:, 0] * .3 + px[:, 1] * .59 + px[:, 2] * .11
        keep = px[lum >= np.quantile(lum, 0.55)]
        out[key] = tuple(int(v) for v in np.median(keep, axis=0))
    return out["red"], out["gold"], int(reds.sum()), int(golds.sum())


# --------------------------------------------------------------------------- #
# the glyph atlas - every character once, as a mask                           #
# --------------------------------------------------------------------------- #

def atlas(chars, ttf, cw, ch, size):
    """(N, ch, cw) uint8 masks, one per character, drawn once and then only
    ever multiplied by a color."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype(ttf, size)
    out = np.zeros((len(chars), ch, cw), dtype=np.uint8)
    for i, c in enumerate(chars):
        im = Image.new("L", (cw, ch), 0)
        d = ImageDraw.Draw(im)
        d.text((cw * 0.5, int(ch * 0.78)), c, font=font, fill=255, anchor="ms")
        out[i] = np.asarray(im)
    return out


# --------------------------------------------------------------------------- #
# the wall - a real room, copied, never re-encoded                            #
# --------------------------------------------------------------------------- #

def take_room(assets, kind, warn):
    """Copy the room loop and its poster out of ../lite/rooms. These are true
    captures of blizzicky.com with the renderer's own texture, blur and noise
    in them; re-encoding would only throw some of that away, so the bytes are
    copied verbatim."""
    mp4 = os.path.join(ROOMS_DIR, "room-%s.mp4" % kind)
    pos = os.path.join(ROOMS_DIR, "poster-%s.webp" % kind)
    if not os.path.isfile(mp4):
        sys.exit("no room loop at %s" % mp4)
    for src, dst in ((mp4, "wall.mp4"), (pos, "poster-src.webp")):
        if os.path.isfile(src):
            shutil.copyfile(src, os.path.join(assets, dst))
    meta = {}
    rj = os.path.join(ROOMS_DIR, "rooms.json")
    if os.path.isfile(rj):
        meta = (json.load(open(rj)) or {}).get(kind, {})
    out = {"kind": kind, "label": ROOM_LABEL.get(kind, kind.upper()),
           "mp4_bytes": os.path.getsize(os.path.join(assets, "wall.mp4")),
           "poster_bytes": os.path.getsize(os.path.join(assets,
                                                          "poster-src.webp")),
           "px": meta.get("px"), "fps": meta.get("fps"),
           "frames": meta.get("frames"), "loop": meta.get("loop")}
    try:
        q = subprocess.run(
            [FFMPEG.replace("ffmpeg", "ffprobe"), "-v", "error",
             "-show_entries", "stream=width,height,nb_frames,r_frame_rate",
             "-show_entries", "format=duration", "-of", "json",
             os.path.join(assets, "wall.mp4")],
            capture_output=True, text=True, check=True)
        j = json.loads(q.stdout)
        st = (j.get("streams") or [{}])[0]
        out["px"] = [st.get("width"), st.get("height")]
        out["frames"] = int(st.get("nb_frames") or 0)
        out["dur_s"] = round(float(j.get("format", {}).get("duration", 0)), 3)
        rr = (st.get("r_frame_rate") or "0/1").split("/")
        out["fps"] = round(float(rr[0]) / float(rr[1] or 1), 3)
    except Exception as exc:
        warn.append("could not probe the room loop (%s)" % exc)
    return out


# --------------------------------------------------------------------------- #
# the treatment, applied to anything this build draws                         #
# --------------------------------------------------------------------------- #

def treat(rgb, alpha, seed=0, bloom=True, grain=True, desat=None,
          bloom_k=None, bloom_r=None):
    """Put a thing this build drew into the room's world.

    bloom -> blur -> grain -> lifted blacks -> desaturate, in that order,
    because that is the order a camera does it: halation happens in the
    lens, grain in the film, the floor in the print.
    """
    import numpy as np
    from PIL import Image, ImageFilter
    f = rgb.astype(np.float32)

    if bloom:
        # HALATION ON THE BRIGHT GLYPHS. Only what is already bright blooms,
        # so the dark body does not turn into fog.
        lum = f[..., 0] * .3 + f[..., 1] * .59 + f[..., 2] * .11
        hot = np.clip((lum - 60.0) / 110.0, 0, 1)[..., None] * f
        hb = np.asarray(Image.fromarray(
            np.clip(hot, 0, 255).astype(np.uint8), "RGB")
            .filter(ImageFilter.GaussianBlur(bloom_r or T_BLOOM_R))
            ).astype(np.float32)
        # screen, not add: a bloom that clips is a bloom that looks digital
        f = 255.0 - (255.0 - f) * (255.0 - hb * (bloom_k or T_BLOOM_K)) / 255.0

    im = Image.fromarray(np.clip(f, 0, 255).astype(np.uint8), "RGB") \
              .filter(ImageFilter.GaussianBlur(T_BLUR))
    f = np.asarray(im).astype(np.float32)
    if alpha is not None:
        alpha = np.asarray(Image.fromarray(alpha, "L")
                           .filter(ImageFilter.GaussianBlur(T_BLUR * 0.9)))

    if grain:
        rng = np.random.default_rng(7000 + seed)
        f = f + rng.normal(0.0, T_GRAIN, f.shape[:2])[..., None]

    # the lifted black floor, measured at p01 = 5-6 on the room
    f = f * T_GAIN + T_FLOOR
    # the room sits at 0.09 saturation; the portrait keeps its red and gold
    # but is pulled part of the way there
    lum = (f[..., 0] * .3 + f[..., 1] * .59 + f[..., 2] * .11)[..., None]
    ds = T_DESAT if desat is None else desat
    f = f * (1.0 - ds) + lum * ds
    return np.clip(f, 0, 255).astype(np.uint8), alpha


def paper_tile(path, size=512, seed=29):
    """THE STATIC PAPER (texPressure / texFibre / texToner, L14733-14895) at
    the night opacities in AMB_POOL (L15575: pressure .30, fibre .27, toner
    .33). Three textures, one tile: they are all static, they all multiply,
    and premultiplying them here costs one layer on the page instead of
    three. Skipped on Billy's standing rejections: the big halftone dots,
    the stain cracks and the raindrops.

    Nothing in it is animated. The GRAIN is the live layer; this is the
    sheet the page is printed on, and a sheet does not move.
    """
    import numpy as np
    from PIL import Image, ImageFilter
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)

    # PRESSURE: low-frequency unevenness, where the plate bore down harder
    low = rng.normal(0, 1, (size // 16, size // 16))
    pressure = np.asarray(Image.fromarray(
        ((low - low.min()) / max(1e-6, float(low.max() - low.min())) * 255).astype(np.uint8), "L")
        .resize((size, size), Image.BICUBIC)
        .filter(ImageFilter.GaussianBlur(7))).astype(np.float32) / 255.0

    # FIBRE: the sheet's own grain, drawn out along one axis
    fib = rng.normal(0, 1, (size, size))
    fib = np.asarray(Image.fromarray(
        np.clip(fib * 60 + 128, 0, 255).astype(np.uint8), "L")
        .filter(ImageFilter.GaussianBlur(0.6))).astype(np.float32) / 255.0
    fib = 0.5 + (fib - 0.5) * (0.6 + 0.4 * np.sin(yy * 0.9 + xx * 0.11))

    # TONER: speckled hold and drop-out at cell scale
    ton = rng.random((size, size))
    ton = np.asarray(Image.fromarray(
        (np.clip(ton, 0, 1) * 255).astype(np.uint8), "L")
        .filter(ImageFilter.GaussianBlur(1.4))).astype(np.float32) / 255.0

    k = (1.0 - 0.30 * (1 - pressure)) \
        * (1.0 - 0.27 * (1 - fib)) \
        * (1.0 - 0.33 * (1 - ton))
    k = np.clip(k, 0, 1)
    # a multiply layer, as black with a per-pixel alpha
    a = np.clip((1.0 - k) * 255 * 0.80, 0, 255).astype(np.uint8)
    z = np.zeros((size, size), dtype=np.uint8)
    Image.fromarray(np.dstack([z, z, z, a]), "RGBA").save(
        path, "WEBP", quality=70, alpha_quality=80, method=6)
    return {"tile": size, "bytes": os.path.getsize(path)}


def grain_tile(path, size=GRAIN_TILE, steps=GRAIN_STEPS, seed=11):
    """The live grain, as the heavy build made it: one tile, half its specks
    lighter and half darker so the wall's own level does not move, laid over
    everything and jumped by whole pixels sixteen times a second. Baked into
    a still it reads as half of itself, which is why it is not baked."""
    import numpy as np
    from PIL import Image
    rng = np.random.default_rng(seed)
    n = rng.normal(0.0, 1.0, (size, size))
    n = np.clip(n, -3, 3) / 3.0
    a = np.clip(np.abs(n) * 150.0, 0, 190).astype(np.uint8)
    v = np.where(n >= 0, 255, 0).astype(np.uint8)
    im = Image.fromarray(np.dstack([v, v, v, a]), "RGBA")
    im.save(path, "WEBP", quality=62, alpha_quality=72, method=6)
    offs = [(int(rng.integers(0, size)), int(rng.integers(0, size)))
            for _ in range(steps)]
    return {"tile": size, "offsets": offs, "bytes": os.path.getsize(path)}


# --------------------------------------------------------------------------- #
# THE LIVING PORTRAIT                                                         #
# --------------------------------------------------------------------------- #
#
# Billy: "I would like the ASCII art version of the pet you did to have fun
# little blinks, character shifting animations, glints, and name of the pet
# show up in the structure of the ASCII as a little easter egg. This is all
# similar to things done on blizzicky.com." Confirmed after: character-level
# flickers only, NO eye blink on the pet.
#
# None of this is invented. It is the SHOP BANNER's life, ported out of
# /Users/billy/Projects/blizzicky/look-test.html (read, never modified) and
# baked frame by frame, because the pet page allows no JavaScript:
#
#   btH1          L39267    frac(sin(n * 12.9898) * 43758.5453)
#   BT_PV_RAMP    L39476    ' .:-=+*#@'
#   btPvRampI     L40081    round(clamp(l ** pvGamma) * (len - 1))
#   BTD dials     L38291    flkP .009 flkT 2.30 flkFast .55 flkSlow 2.30
#                           flkHold .30 | titEvery 11 titJit 3 titHold 5
#                           titIn .55 titOut .40 titChT .07 titGap .22
#                           titInk .34 titPad 1 | curR 7.5 curFall .92
#                           curRag .34 curLobe .22 curThin .45 curIn .35
#                           curOut .90 curInk .16 curStep 1 curStepAt .60
#                           curHys .18
#   btLiveTick    L40220    the one pass: cursor, title, flicker, in that
#                           order, each cell deciding for itself
#   btTitleTick   L40138    one appearance per `titEvery`, hashed start
#   placement     L40154    hashed row, hashed column, clamped to fit
#   btTitleTh     L40171    a character's own threshold, left to right
#
# WHAT IS PORTED EXACTLY: the hash, the ramp, the ramp index, the flicker
# block (per-cell period, per-cell phase, per-slot probability derived from
# flkP, neighbor on the ramp and never a random glyph), the title's life
# curve, its per-character thresholds, its churn through the ramp, its ink
# lift, and the glint's ragged two-sine lobe, per-cell jitter, squared
# smoothstep falloff, hashed thinning and hysteretic ramp step.
#
# WHAT IS ADAPTED, and why:
#   * THE GLINT HAS NO POINTER. On the portfolio the patch follows the mouse
#     (btCurTick L40179). A baked loop has no mouse, so its center walks a
#     closed path over the portrait's own bright cells instead; everything
#     about the patch's SHAPE is the banner's.
#   * EVERY PERIOD IS MADE TO DIVIDE THE LOOP. The portfolio runs on an open
#     clock. A baked loop has to close, and ping-pong is wrong here because
#     it would un-type the name backwards. So each cell's flicker period is
#     snapped to LOOP_S / k for a whole k, slot indices are taken modulo k,
#     the title's appearance index is taken modulo the number of appearances
#     in the loop, and the lobe phases are snapped to whole turns. Frame 0
#     and frame N are then the same picture by construction.
#
# NOT DONE, on Billy's standing rejections: no box, border, outline or hard
# circle anywhere; no eye blink; no sparkle glyphs; nothing drawn over the
# artwork; no sentences, labels only.

PV_RAMP = " .:-=+*#@"          # L39476
PV_GAMMA = 2.1                 # the density curve
EDGE_GLYPHS = "-/|\\"          # binFrag L12003: edge cells letter as strokes
EDGE_AT = 0.150                # ...where the gradient is over this

# v6. The dial is L38296's 0.009, which is right for a room you walk
# through and wrong for a portrait you look at: Billy, "it's blinking way
# too much and not in a very satisfying way". 0.0025, and every swap
# cross-fades over two frames each way instead of cutting.
FLK_P = 0.006                  # L38296  share of cells off their glyph, ever
FLK_T = 2.30                   # L38300  mean period of a cell's own flicker
FLK_FAST = 0.55                # L38302  the two ends of the per-cell range
FLK_SLOW = 2.30                # L38303
FLK_HOLD = 0.35                # L38304  how long one cell holds the neighbor
FLK_XF = 1.0 / 6.0             # ...and the fade each way, two frames at 12

TIT_EVERY = 11.0               # L38308  seconds between appearances
TIT_JIT = 3.0                  # L38310  hashed stagger on each
TIT_HOLD = 5.0                 # L38311  how long it stands
TIT_IN = 0.55                  # L38312  per-character churn in
TIT_OUT = 0.40                 # L38313  ...and out, same order
TIT_CHT = 0.07                 # L38314  the churn tick
TIT_GAP = 0.22                 # L38315  how much of the run one char churns
TIT_INK = 0.34                 # L38316  the ink lift on a title cell
TIT_PAD = 1                    # L38317  clearance at each end of the row

CUR_R = 7.5                    # L38325  the glint, in CELL WIDTHS
CUR_FALL = 0.92                # L38327
CUR_RAG = 0.34                 # L38329
CUR_LOBE = 0.22                # L38332
CUR_THIN = 0.45                # L38335
CUR_IN = 0.35                  # L38350
CUR_OUT = 0.90                 # L38353
CUR_INK = 0.16                 # L38354
CUR_STEP = 1                   # L38355
CUR_STEP_AT = 0.60             # L38358
CUR_HYS = 0.18                 # L38359

# ORG L4110: the static imperfection, decided ONCE per cell and never again.
ORG_VARY = 0.78
ORG_JITTER = 0.26
ORG_GRIME = 0.34
ORG_GRIME_F = 0.052
ORG_WOBBLE = 0.18
ORG_WOBBLE_SHARE = 0.30
ORG_HALF = 0.03                # 3% of glyphs half-inked

GP_SCAN = 0.26                 # the glyph pass, L14279
GP_BLOOM = 0.55                # L14655, 1/8 res, threshold 0.62
GP_BLOOM_T = 0.62
GP_FRINGE = 0.30               # chromatic fringe, 0.30 * r^2 toward the edge
# v5. 4.4 took the far edges to |dx| 0.27 against the room's native 4.70:
# structure at the edges had stopped being legible. 2.8 with the field's
# weight capped at 0.78 leaves 22% of the sharp frame standing everywhere,
# so the periphery is soft but still reads as a room.
BLUR_MAX = 2.2                 # the blur field's heaviest, in px
BLUR_CAP = 0.62                # ...and the most of it any pixel can take
HUE_MIX = 0.55                 # L4621 uHueMix: a saturated cell letters 55%
                               # in its own hue, the rest in the ramp

# ---- v6: THE BANNER'S OWN PIPELINE ------------------------------------- #
# Every number here is read off look-test.html, with the line beside it.
PV_LO = 0.10                   # L38283  the plate's darkest value
PV_HI = 0.52                   # L38284  and its brightest
PV_SAT_MIN = 0.22              # L38286  the floor under a cell's saturation
PV_SAT_K = 2.6                 # L38288  and the push on what it has
# L4620, the Night palette: blue-black shadow, cold teal-green phosphor
# midtone, pale mint-white core. THIS is where Billy's greens come from.
RAMP_STOPS = [(0.20, 0.34, 0.52), (0.20, 0.64, 0.56),
              (0.46, 0.92, 0.70), (0.92, 1.00, 0.96)]
PAL_INK = (0.58, 0.86, 0.72)   # L4543 LOOKS.A tint, the page's own ink
GP_GLOW = 0.385                # L17810 L.glow 0.55 x PAL.glow 0.70
GP_BLOOMK = 0.55               # L17819 PAL.bloom
GP_FILL = 0.03                 # L17812 L.fill 0.10 x PAL.fill 0.30
GP_HAZE = 0.10                 # L4621  PAL.haze
GP_TERM = 1.0                  # the banner's own lettering carries full ink
# v7: 1.70 px on a 7 x 13 cell erases the character. 0.62 keeps the glow
# and leaves the shapes readable as characters at a 2x zoom.
LETTER_BLUR = 0.62             # px, the blur on the LETTERING only
LETTER_CHROMA = 0.40           # px of red/blue split in that blur
# BANART (L17265-17296): the real picture under the characters
# v7, after Billy saw v6 in a browser: "portrait looks truly bad, if
# you're going to include the actual art it needs to be VERY faint with
# the ascii design take center stage so the animations and such can come
# through and be noticeable."  The balance is inverted from v6.
ART_K = 0.05                   # v8, Billy: muted another notch.
ART_SOFT = 1.3                 # cells of blur on it, so it has no edges
PLATE_K = 0.10                 # the flat per-cell ground, nearly off
SCAN_BASE = 0.55               # how much of the scanline the plate and the
                               # art take, so the rows have dark gaps
GP_TRIM = 1.0                  # FULL INK on the characters. The picture is
                               # carried by `bright`, not by dimming glyphs.
RAMP_CURVE = 0.90              # the range map over the subject's own value
RAMP_BIAS = 0.18               # the ramp's floor, so darks letter teal-green
RAMP_COL_C = 0.60              # ...and the curve onto it, so the mane and
                               # the legs reach the pale mint-white stop
INK_FLOOR = 0.36               # the dimmest mark on the black body
INK_CURVE = 0.80               # and how ink climbs with the cell's value
# v9, Billy: "can you make it so it's brighter at the top and then slowly
# fades to the more muted version on the lower half?"  So the three mute
# dials are a GRADIENT down the figure's own bounding box, not constants:
# v7's strength at the crown, v8's by the middle, and muted from there on.
HUE_PUSH = 0.92                # a saturated cell letters in ITS OWN colour,
HUE_PUSH_LO = 0.75             # ...at the top of the figure, and this low
INK_DESAT = 0.0                # the pull back toward luma, top...
INK_DESAT_LO = 0.12            # ...and bottom
INK_GAIN = 1.00                # the ink's own gain, top...
INK_GAIN_LO = 0.90             # ...and bottom
MUTE_END = 0.50                # how far down the figure the fade finishes
ART_HOLD = 0.75                # uBanK.w: held back where a glyph is dense
ART_FEATHER = 3.0              # cells of feather at the silhouette edge
# the room, graded a little toward the same family, muted
ROOM_GREEN = 0.30

# ---- v5: the figure's own ground, and the light it throws --------------- #
# Billy: "Suppress/dim the room's web lines where they pass behind the
# figure (soft mask following the silhouette, feathered, no visible edge
# or box)". A SILHOUETTE mask, not the ellipse: the ellipse dug a hole the
# figure sat in, which is what made v3 look like a pit.
SIL_DILATE = 5                 # cells of growth before the feather
SIL_FEATHER = 34.0             # px, the feather - no edge anywhere
SIL_DIM = 0.48                 # how far the web goes down inside it
POOL_K = 0.22                  # the old ellipse, now only a whisper
SIL_SHARP = 0.26               # the unsharp that makes the figure the sharp
SIL_SHARP_R = 1.5              # thing on the page BY CONTRAST

# CAST LIGHT (SHINE, look-test.html L20118): "soft patches of the picture's
# own colours thrown beside and below it, never on it", ceiling 0.31,
# drifting on an 11 s and a 17 s sine. Here the two patches are Tattoo's
# own sampled red (nearest the wings) and gold (nearest the legs and
# markings), and they TINT the room's existing glyph light rather than
# adding fog: a pixel with no light in it gets no colour.
LEAK_MAX = 0.31                # L20121 max:0.31, not exceeded
LEAK_REACH = 0.52              # how far across the web it carries, in frame H
LEAK_KNEE = 0.07               # a pixel below this light takes no colour
LEAK_FULL = 0.29               # ...and at this much it takes all of it
LEAK_SPREAD = 0.50             # how the throw carries: big ** this
LEAK_BREATH = 0.38             # how much of the patch breathes
LEAK_TA = 11.0                 # SHN.driftT[0], snapped to divide the loop
LEAK_TB = 17.0                 # SHN.driftT[1], ditto

CELL_W = 7                     # buildAtlas L11546: 7 x 13 CSS px
CELL_H = 13
FONT_PX = int(round(13 * 0.92))
HERO_VH = 78
# OFF THE HUB. The geode's web radiates from a point on the right of the
# frame and its spokes crossed the figure exactly where it stood, so two
# structures competed and neither read. The hero stands left of center on
# the room's own dark ground; the pool and the blur field's clear spot
# follow it.
# v2: "a bit more left to let the name breathe more". 0.385 -> 0.335. At
# 1920x1080 the portrait box is 847 px wide and its leftmost inked cell sits
# 7 px in, so the tail/hair tips land at x=227 and nothing is clipped.
HERO_X = 0.36
CRF = 22                       # the bake's encode quality
LOOP_S = 22.0                  # two title appearances, in two places
FPS = 12
SHADOW_LIFT = 0.055            # cells under ~1/20 luminance print nothing, so
                               # a dark mass is lifted into the ramp instead


def h1(n):
    """btH1, L39267. The portfolio's whole source of randomness: stable per
    cell, decided once, never re-rolled. numpy-vectorized."""
    import numpy as np
    s = np.sin(np.asarray(n, dtype=np.float64) * 12.9898) * 43758.5453
    return s - np.floor(s)


def ramp_i(l):
    """btPvRampI, L40081."""
    import numpy as np
    return np.round(np.clip(l, 0, 1) ** PV_GAMMA * (len(PV_RAMP) - 1))


def title_th(j, length, n):
    """btTitleTh, L40171. Left to right, jittered, and the last settles
    exactly as the run reaches 1, so it empties in the order it filled."""
    jit = 0.12
    return (j / float(max(1, length))) * (1 - TIT_GAP - jit) \
        + float(h1(j * 4.41 + n * 2.77 + 0.9)) * jit


def hsl2rgb(h, s, l):
    """HSL to RGB, arrays, as hsl2rgb() in the portfolio."""
    import numpy as np
    c = (1 - np.abs(2 * l - 1)) * s
    hp = (h % 1.0) * 6.0
    x = c * (1 - np.abs(np.mod(hp, 2.0) - 1))
    z = np.zeros_like(c)
    i = np.clip(np.floor(hp).astype(np.int32), 0, 5)
    r = np.choose(i, [c, x, z, z, x, c])
    g = np.choose(i, [x, c, c, x, z, z])
    b = np.choose(i, [z, z, x, c, c, x])
    m = l - c * 0.5
    return np.clip(np.stack([r + m, g + m, b + m], axis=-1), 0, 1)


def rgb_hsl(rgb):
    """hue, HSL saturation and lightness of an rgb array in 0..1."""
    import numpy as np
    mx = rgb.max(-1); mn = rgb.min(-1); d = mx - mn
    l = (mx + mn) * 0.5
    s = np.where(d < 1e-6, 0.0, d / np.maximum(1e-6, 1 - np.abs(2 * l - 1)))
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    dd = np.maximum(d, 1e-6)
    h = np.zeros_like(mx)
    h = np.where(mx == b, (r - g) / dd + 4.0, h)
    h = np.where(mx == g, (b - r) / dd + 2.0, h)
    h = np.where(mx == r, np.mod((g - b) / dd, 6.0), h)
    h = np.where(d < 1e-6, 0.0, h)
    return (h / 6.0) % 1.0, np.clip(s, 0, 1), l


def smoothstep(a, b, x):
    import numpy as np
    t = np.clip((x - a) / max(1e-6, (b - a)), 0, 1)
    return t * t * (3 - 2 * t)


def ramp_col(x):
    """rampCol (L13396) on the Night palette's four stops (L4620):
    blue-black shadow, cold teal-green phosphor midtone, pale mint-white
    core. These are hues at matched weight, not a brightness ramp - the
    density already carries the brightness. This is where the greens in
    Billy's banner come from."""
    import numpy as np
    x = np.clip(x, 0, 1)[..., None]
    r0 = np.array(RAMP_STOPS[0], dtype=np.float32)
    r1 = np.array(RAMP_STOPS[1], dtype=np.float32)
    r2 = np.array(RAMP_STOPS[2], dtype=np.float32)
    r3 = np.array(RAMP_STOPS[3], dtype=np.float32)
    a = r0 + (r1 - r0) * smoothstep(0.00, 0.34, x)
    a = a + (r2 - a) * smoothstep(0.30, 0.74, x)
    a = a + (r3 - a) * smoothstep(0.70, 1.00, x)
    return a.astype(np.float32)


def portrait_field(ttf, warn, target_h):
    """THE BANNER, PORTED.

    Billy, on v5: "nah look how dark and shitty the portrait looks... Look
    how nice this kind of styling of the banner of my art piece looks... I
    want you to replicate it."

    v3-v5 were all the same mistake, made three different ways: the cells
    were CLASSIFIED (red / gold / bone / plain gray), their luminance was
    rank-equalized, and the three classes were driven to the top of the
    ramp. That prints big flat-colored blobs, and the art itself was never
    in the frame at all.

    The banner is not that. It is TWO LAYERS:

      the PLATE    btPvGround (L39995-40011): every cell painted in its own
                   hue at value 0.10 + 0.42 * L^2.1 and saturation
                   clamp((s - 0.22) * 2.6). The picture, already there,
                   under everything.
      the INK      rampCol (L13396) on the Night ramp (L4620), hue-pushed
                   toward the cell's own color by 0.55 (uHueMix, L4621)
                   wherever the cell is clearly colored. Saturated cells
                   letter in their own hue; gray and black ones letter in
                   the ramp's teal-green phosphor.
      ...and then  the REAL ARTWORK, sharp, added over both and HELD BACK
                   where the lettering is dense (BANART, L17265-17296).

    Nothing is classified and nothing is equalized. The one liberty is a
    single global exposure lift on the art before any of it, because
    Tattoo is a black animal and the banner's source pictures are not: it
    moves the median inked cell onto ramp index 3 and leaves every relative
    tone, hue and saturation exactly where it was.
    """
    import numpy as np
    from PIL import Image, ImageFilter

    src = Image.open(PET_SRC).convert("RGBA")
    sw, sh = src.size
    rows = max(8, int(round(target_h / float(CELL_H))))
    cols = int(round(rows * (sw / float(sh)) * (CELL_H / float(CELL_W))))
    pw, ph = cols * CELL_W, rows * CELL_H

    a0 = np.asarray(src).astype(np.float32) / 255.0
    rgb0, al0 = a0[..., :3], a0[..., 3]
    # Rec.709, as lum() is in the shader
    L0 = rgb0[..., 0] * .2126 + rgb0[..., 1] * .7152 + rgb0[..., 2] * .0722
    on0 = al0 > 0.22

    # v7. NO EXPOSURE LIFT. v6 had one and Billy's answer was that the
    # portrait "looks truly bad": the lift turned a black animal flat gray,
    # the art layer carried the picture as a blurry upscaled bitmap, and
    # the characters had gone. The art is left exactly as painted; what
    # changes is which GLYPH each cell gets and how bright its ink is.
    art = rgb0.astype(np.float32)

    # ---- one pixel per cell ---------------------------------------------
    sm = np.asarray(Image.fromarray((art * 255).astype(np.uint8), "RGB")
                    .resize((cols, rows), Image.BOX)).astype(np.float32) / 255.0
    alc = np.asarray(Image.fromarray((al0 * 255).astype(np.uint8), "L")
                     .resize((cols, rows), Image.BOX)).astype(np.float32) / 255.0
    Lc = sm[..., 0] * .2126 + sm[..., 1] * .7152 + sm[..., 2] * .0722
    on = alc > 0.22
    hue, sat, _ = rgb_hsl(sm)

    # ---- WHAT DRIVES A CELL, v7 -----------------------------------------
    # The banner's rows are distinct bright glyph marks, and the picture is
    # in HOW BRIGHT each mark is, not in a photograph behind them. So the
    # driver is VALUE - the cell's largest channel - and not Rec.709
    # luminance: a red wing at (0.86, 0.13, 0.11) has a luminance of 0.24
    # and would have been lettered as a dark cell, which is exactly how the
    # wings went dull. Its value is 0.86, and it letters bright red.
    val = sm.max(axis=2)
    if on.any():
        lo = float(np.percentile(val[on], 2))
        hi = float(np.percentile(val[on], 98))
    else:
        lo, hi = 0.0, 1.0
    vm = np.clip((val - lo) / max(1e-3, hi - lo), 0, 1).astype(np.float32)
    vm = np.where(on, vm, 0.0)

    # THE RAMP, SPREAD OVER THE FIGURE. btPvRampI's own 2.1 (L40081) is the
    # density curve for a lit room; on one black subject it puts almost
    # every cell on 0 and 1 and there is no structure to see. The curve is
    # 0.9 here, which is the range map the brief allowed, and it lands the
    # black body on '.' and ':', the mid tones on '=' and '+' and the mane,
    # wings and legs on '*', '#' and '@'.
    ri0 = np.clip(np.round((vm ** RAMP_CURVE) * (len(PV_RAMP) - 1)),
                  0, len(PV_RAMP) - 1).astype(np.int32)
    ri0 = np.where(on, np.maximum(ri0, 1), 0).astype(np.int32)
    v0 = (ri0 / float(len(PV_RAMP) - 1)).astype(np.float32)

    # AND HOW BRIGHT THE MARK IS. This is the other half of the picture:
    # a dark body cell is a DIM dot, a mane cell is a white one. Without
    # it every glyph burns at the same level and the figure is a flat
    # stencil - which is what the constant 0.12 of L14205 does on its own.
    bright = (INK_FLOOR + (1.0 - INK_FLOOR)
              * np.clip(vm, 0, 1) ** INK_CURVE).astype(np.float32)
    bright = np.where(on, bright, 0.0)

    # ---- the plate, btPvGround (L39995-40011), nearly off ---------------
    # Billy: "if you're going to include the actual art it needs to be VERY
    # faint with the ascii design take center stage". The plate is a flat
    # fill per cell, so it is the first thing that hides a glyph: it keeps
    # a tenth of its weight, just enough that the silhouette has a ground.
    lg = np.clip(Lc, 0, 1) ** PV_GAMMA
    pv = (PV_LO + (PV_HI - PV_LO) * lg).astype(np.float32)
    ps = np.clip((sat - PV_SAT_MIN) * PV_SAT_K, 0, 1).astype(np.float32)
    plate = hsl2rgb(hue, ps, pv).astype(np.float32) * PLATE_K
    plate = np.where(on[..., None], plate, 0.0).astype(np.float32)

    # ---- the ink color (L14311-14316), pushed hard ----------------------
    # The ramp is lifted off its bottom stop so the dark body letters in
    # the teal-green phosphor (stop 1) rather than the blue-black one.
    rc = ramp_col(np.clip(RAMP_BIAS + (1 - RAMP_BIAS)
                          * vm ** RAMP_COL_C, 0, 1))
    lsm = np.maximum(sm[..., 0] * .2126 + sm[..., 1] * .7152
                     + sm[..., 2] * .0722, 0.004)
    hdir = sm / lsm[..., None]
    # uHueMix is 0.55 on the portfolio's ROOM, where the lettering is the
    # room and the artwork hangs in it separately. Here the lettering IS
    # the artwork, so a saturated cell goes nearly all the way to its own
    # hue: the wings letter red, the legs gold, the mane bone.
    # THE FADE, measured down the FIGURE and not down the grid: the first
    # inked row is 0 and the last is 1, so the crown is lit whatever the
    # crop is. One smoothstep, so there is no band anywhere.
    ir = np.nonzero(on.any(axis=1))[0]
    r0_, r1_ = (int(ir[0]), int(ir[-1])) if len(ir) else (0, rows - 1)
    yf = (np.arange(rows, dtype=np.float32) - r0_) / max(1.0, r1_ - r0_)
    mu = smoothstep(0.0, MUTE_END, np.clip(yf, 0, 1))[:, None]
    hp_ = HUE_PUSH + (HUE_PUSH_LO - HUE_PUSH) * mu
    ds_ = INK_DESAT + (INK_DESAT_LO - INK_DESAT) * mu
    gn_ = INK_GAIN + (INK_GAIN_LO - INK_GAIN) * mu

    push = (np.clip((sat - 0.10) * 2.6, 0, 1) * hp_)[..., None]
    rc = (rc * (1 - push) + rc * hdir * push).astype(np.float32)
    rc = np.clip(rc / np.maximum(1.0, rc.max(axis=2, keepdims=True)), 0, 1)
    # v8, Billy: "the colors/art can be even slightly more muted I think".
    rl = (rc[..., 0] * .2126 + rc[..., 1] * .7152 + rc[..., 2] * .0722)
    d3 = ds_[..., None]
    rc = (rc * (1 - d3) + rl[..., None] * d3).astype(np.float32)
    bright = (bright * gn_).astype(np.float32)

    # ---- the artwork itself, a FAINT WASH and never a bitmap ------------
    # 200 px upscaled to 847 is a blocky bitmap, and that is what Billy saw.
    # It is blurred by more than a cell, so what is left is a breath of the
    # right color behind the characters and no edges of its own at all.
    art_px = np.asarray(Image.fromarray((art * 255).astype(np.uint8), "RGB")
                        .resize((pw, ph), Image.LANCZOS)
                        .filter(ImageFilter.GaussianBlur(CELL_W * ART_SOFT))
                        ).astype(np.float32) / 255.0
    al_px = np.asarray(Image.fromarray((al0 * 255).astype(np.uint8), "L")
                       .resize((pw, ph), Image.LANCZOS)).astype(np.float32) / 255.0
    # BANART's feather, ~3 cells, off the art's own alpha
    fe = np.asarray(Image.fromarray((al_px * 255).astype(np.uint8), "L")
                    .filter(ImageFilter.GaussianBlur(ART_FEATHER * CELL_W))
                    ).astype(np.float32) / 255.0
    feather = (np.clip((fe - 0.30) / 0.45, 0, 1) * np.clip(al_px * 1.6, 0, 1)
               ).astype(np.float32)

    idx = (np.arange(rows * cols).reshape(rows, cols)).astype(np.float64)
    # where the cast light onto the web comes from: the saturated warm cells
    warm = on & (sat > 0.30)
    hr = (hue < 0.055) | (hue > 0.945)
    hg = (hue >= 0.055) & (hue < 0.18)
    share = np.bincount(ri0[on], minlength=len(PV_RAMP))
    print("ramp         : " + "  ".join(
        "%r %.1f%%" % (PV_RAMP[i], 100.0 * share[i] / max(1, share.sum()))
        for i in range(len(PV_RAMP))))
    return {"rows": rows, "cols": cols, "pw": pw, "ph": ph, "bright": bright,
            "on": on, "idx": idx, "ri0": ri0, "v0": v0,
            "plate": plate, "rc": rc, "ink_art": art_px, "feather": feather,
            "lum": Lc.astype(np.float32),
            "is_red": warm & hr, "is_gold": warm & hg,
            "half": (h1(idx * 9.31 + 5.17) < ORG_HALF)}


def glint_path(t, f, loop):
    """The glint's center. The banner's patch follows the pointer; a baked
    loop has none, so it walks a CLOSED path over the portrait instead -
    two whole turns in x against three in y, which closes exactly at `loop`
    and never retraces a straight line."""
    import numpy as np
    u = 2.0 * math.pi * t / loop
    cx = f["cols"] * (0.50 + 0.26 * math.sin(u * 2.0 + 0.7))
    cy = f["rows"] * (0.46 + 0.24 * math.sin(u * 3.0 + 2.1))
    return cx, cy


def live_frame(f, t, loop, name, state, naps=2):
    """One frame of btLiveTick (L40220), for the whole grid at once.

    Returns (base glyph, swapped glyph, how far between them, ink).

    v6, Billy: "It's also blinking way too much and not in a very
    satisfying way." The real banner is calm for four reasons and only one
    of them was a dial: the picture is carried by the plate and the art
    layer, which never move; the lettering is blurred; the cells are tiny;
    and a swap is between NEIGHBORS on the ramp, which at this density is
    a small change. So flkP comes down from 0.009 to 0.0025 and every swap
    now CROSS-FADES over two frames each way instead of cutting. Nothing
    else about the port changes: the hash, the per-cell period, the
    per-cell phase, the per-slot probability and the neighbor rule are the
    portfolio's.
    """
    import numpy as np
    rows, cols = f["rows"], f["cols"]
    idx, on = f["idx"], f["on"]
    ri = f["ri0"].copy()
    ink = np.ones((rows, cols), dtype=np.float32)

    # ---- the glint (btCurTick + the cursor block, L40309-40345) ----------
    yK = CELL_H / float(CELL_W)
    cx, cy = glint_path(t, f, loop)
    yy, xx = np.mgrid[0:rows, 0:cols].astype(np.float32)
    dxw = xx - cx
    dyw = (yy - cy) * yK
    dw = np.sqrt(dxw * dxw + dyw * dyw)
    rr = CUR_R
    r0 = rr * (1 - CUR_FALL)
    w1 = 2 * math.pi * max(1, round(0.098 * loop / (2 * math.pi))) / loop
    w2 = 2 * math.pi * max(1, round(0.063 * loop / (2 * math.pi))) / loop
    ang = np.arctan2(dyw, dxw)
    lob = np.sin(ang * 2 + t * w1) * 0.62 + np.sin(ang * 3 - t * w2) * 0.38
    jit = h1(idx * 2.71 + 4.13).astype(np.float32) * 2 - 1
    de = dw * (1 + CUR_LOBE * lob + CUR_RAG * jit)
    tw = np.where(de <= r0, 1.0, 1.0 - (de - r0) / max(1e-4, rr - r0))
    tw = np.clip(tw, 0, 1)
    tw = tw * tw * (3 - 2 * tw)
    tw = tw * tw
    tw *= 1 - CUR_THIN * h1(idx * 5.37 + 1.79).astype(np.float32)
    tw = np.where(de < rr, tw, 0.0) * on

    dt = 1.0 / FPS
    aIn = 1 - math.exp(-dt / CUR_IN)
    aOut = 1 - math.exp(-dt / CUR_OUT)
    cr = state["r"]
    cr = cr + (tw - cr) * np.where(tw > cr, aIn, aOut)
    cr = np.where((cr < 0.0015) & (tw < 0.0015), 0.0, cr)
    state["r"] = np.minimum(cr, 1.0)
    cr = state["r"]
    step = state["s"]
    step = np.where(step > 0, np.where(cr < CUR_STEP_AT - CUR_HYS, 0, 1),
                    np.where(cr > CUR_STEP_AT, 1, 0))
    state["s"] = step
    lit = cr > 0.004
    ri = np.where(lit & (step > 0), ri + CUR_STEP, ri)
    ink = ink + CUR_INK * cr * lit

    # ---- the name in the ASCII (btTitleTick L40138, placement L40154) ----
    every = loop / float(max(1, naps))
    n_raw = int(math.floor(t / every))
    n = n_raw % max(1, naps)
    life = TIT_IN + TIT_HOLD + TIT_OUT
    start = n_raw * every + float(h1(n * 5.77 + 1.31)) * TIT_JIT
    s_ = name.upper()
    ln = len(s_)
    is_t = np.zeros((rows, cols), dtype=bool)
    inked_rows = np.nonzero(on.any(axis=1))[0]
    u = t - start
    if ln and len(inked_rows) and 0 <= u < life:
        ty = int(inked_rows[int(h1(n * 3.19 + 0.71) * len(inked_rows))
                            % len(inked_rows)])
        runs = np.nonzero(on[ty])[0]
        lo, hi = (int(runs[0]), int(runs[-1])) if len(runs) else (0, cols - 1)
        span = max(1, (hi - lo + 1) - ln - TIT_PAD * 2 + 1)
        tx = lo + TIT_PAD + int(h1(n * 9.41 + 2.23) * span)
        tx = max(0, min(cols - ln, tx))
        p = (u / TIT_IN) if u < TIT_IN else (
            1.0 if u < TIT_IN + TIT_HOLD
            else 1 - (u - TIT_IN - TIT_HOLD) / TIT_OUT)
        p = max(0.0, min(1.0, p))
        ch_tick = math.floor(t / TIT_CHT)
        for j, chr_ in enumerate(s_):
            if chr_ == " ":
                continue
            th = title_th(j, ln, n)
            xj = tx + j
            if xj < 0 or xj >= cols:
                continue
            if p >= th + TIT_GAP:
                ri[ty, xj] = LETTER_SLOT + LETTERS.index(chr_)
                ink[ty, xj] = 1.0 + TIT_INK
                is_t[ty, xj] = True
            elif p > th:
                w2_ = (p - th) / TIT_GAP
                ri[ty, xj] = 1 + int(float(h1(xj * 3.11 + ty * 7.31
                                              + ch_tick * 9.17))
                                     * (len(PV_RAMP) - 1.001))
                ink[ty, xj] = 1.0 + TIT_INK * w2_
                is_t[ty, xj] = True

    # ---- the flicker (L40382-40395), cross-faded -------------------------
    per = FLK_T * (FLK_FAST + (FLK_SLOW - FLK_FAST)
                   * h1(idx * 1.93 + 6.31).astype(np.float64))
    kper = np.maximum(1.0, np.round(loop / per))
    per = loop / kper
    hp = np.minimum(0.9, FLK_HOLD / per)
    u2 = t / per + h1(idx * 4.07 + 2.11).astype(np.float64)
    slot = np.floor(u2)
    frac = u2 - slot
    slot = np.mod(slot, kper)
    hit = h1(idx * 3.41 + slot * 11.73) < np.minimum(1.0, FLK_P / hp)
    off = h1(idx * 7.13 + slot * 3.77) * (1 - hp)
    live = hit & (frac >= off) & (frac < off + hp) & on & ~is_t
    # THE CROSS-FADE. xf is the fade in seconds as a share of this cell's
    # own period, so a cell with a long period fades over the same two
    # frames as a cell with a short one.
    xf = np.maximum(1e-6, FLK_XF / per)
    env = np.minimum((frac - off) / xf, (off + hp - frac) / xf)
    env = np.clip(np.minimum(env, 1.0), 0, 1)
    mix = np.where(live, env, 0.0).astype(np.float32)
    nb = np.where(h1(idx * 2.31 + slot * 5.09) < 0.5, -1, 1)
    rib = ri + np.where(live, nb, 0)

    top = LETTER_SLOT + max(1, LETTER_N) - 1
    ri = np.clip(ri, 0, top).astype(np.int32)
    rib = np.clip(rib, 0, top).astype(np.int32)
    ri = np.where(on, ri, 0)
    rib = np.where(on, rib, 0)
    ink = np.where(f["half"] & ~is_t, ink * 0.5, ink)
    return (ri.astype(np.int32), rib.astype(np.int32), mix,
            ink.astype(np.float32))



LETTERS = ""
LETTER_SLOT = 0
LETTER_N = 0
EDGE_SLOT = 0


def glyph_table(name):
    global LETTERS, LETTER_SLOT, LETTER_N, EDGE_SLOT
    LETTERS = "".join(sorted(set(name.upper())))
    EDGE_SLOT = len(PV_RAMP)
    LETTER_SLOT = EDGE_SLOT + len(EDGE_GLYPHS)
    LETTER_N = len(LETTERS)
    return list(PV_RAMP) + list(EDGE_GLYPHS) + list(LETTERS)


def glyph_pass(rgb, alpha):
    """The glyph pass (L14279) and the bloom (L14655), on what the cells
    just drew: scanline 0.26 at half a cell pitch, bloom 0.55 off a 1/8-res
    threshold at 0.62, chromatic fringe 0.30 * r^2 toward the edges. No CRT
    curvature, no vignette - the vignette belongs to the whole screen and
    the stylesheet already lays one over everything."""
    import numpy as np
    from PIL import Image, ImageFilter
    f = rgb.astype(np.float32)
    H_, W_ = f.shape[:2]

    # BLOOM, 1/8 res, threshold 0.62
    lum = (f[..., 0] * .3 + f[..., 1] * .59 + f[..., 2] * .11) / 255.0
    hot = np.clip((lum - GP_BLOOM_T) / max(1e-3, 1 - GP_BLOOM_T), 0, 1)[..., None] * f
    small = Image.fromarray(np.clip(hot, 0, 255).astype(np.uint8), "RGB") \
                 .resize((max(1, W_ // 8), max(1, H_ // 8)), Image.BOX) \
                 .filter(ImageFilter.GaussianBlur(2.2)) \
                 .resize((W_, H_), Image.BILINEAR)
    hb = np.asarray(small).astype(np.float32)
    f = 255.0 - (255.0 - f) * (255.0 - hb * GP_BLOOM) / 255.0

    # SCANLINE at half a cell pitch - a soft band on the glyph grid's own
    # rhythm, not a 1-px TV line
    row = np.arange(H_, dtype=np.float32)
    band = 1.0 - GP_SCAN * 0.5 * (1 + np.cos(row * 2 * math.pi
                                             / (CELL_H / 2.0)))
    f *= band[:, None, None]

    # CHROMATIC FRINGE, 0.30 * r^2 toward the edges: red and blue part by a
    # fraction of a pixel, which is what a lens does and a screen does not
    gy, gx = np.mgrid[0:H_, 0:W_].astype(np.float32)
    r2 = (((gx - W_ * .5) / (W_ * .5)) ** 2 + ((gy - H_ * .5) / (H_ * .5)) ** 2)
    sh = GP_FRINGE * r2
    if sh.max() > 0.08:
        im = Image.fromarray(np.clip(f, 0, 255).astype(np.uint8), "RGB")
        r_ = np.asarray(im.getchannel("R").transform(
            (W_, H_), Image.AFFINE, (1, 0, -0.9, 0, 1, 0),
            Image.BILINEAR)).astype(np.float32)
        b_ = np.asarray(im.getchannel("B").transform(
            (W_, H_), Image.AFFINE, (1, 0, 0.9, 0, 1, 0),
            Image.BILINEAR)).astype(np.float32)
        w = np.clip(sh, 0, 1)
        f[..., 0] = f[..., 0] * (1 - w) + r_ * w
        f[..., 2] = f[..., 2] * (1 - w) + b_ * w
    # SOFT FOCUS. Measured on room-geode.mp4: mean |dx| 3.94-4.00. Crisp
    # 12 px glyphs run twenty times that, which is exactly the "crisp modern
    # overlay" Billy rejected. The blur goes LAST, after the lettering, as
    # the composite does it (buildComposite L16612).
    im = Image.fromarray(np.clip(f, 0, 255).astype(np.uint8), "RGB") \
              .filter(ImageFilter.GaussianBlur(T_BLUR))
    f = np.asarray(im).astype(np.float32)
    if alpha is not None:
        alpha = np.asarray(Image.fromarray(alpha, "L")
                           .filter(ImageFilter.GaussianBlur(T_BLUR * 0.9)))
    return np.clip(f, 0, 255).astype(np.uint8), alpha


def room_frames(assets, warn):
    """The chosen room, decoded once. These are the renderer's own pixels;
    nothing here filters them."""
    import numpy as np
    from PIL import Image
    d = os.path.join(assets, "_room")
    if os.path.isdir(d):
        shutil.rmtree(d)
    os.makedirs(d)
    subprocess.run([FFMPEG, "-y", "-loglevel", "error",
                    "-i", os.path.join(assets, "wall.mp4"),
                    os.path.join(d, "r%04d.png")], check=True)
    fs = sorted(os.listdir(d))
    ims = [Image.open(os.path.join(d, f)).convert("RGB") for f in fs]
    for i in ims:
        i.load()
    shutil.rmtree(d)
    return ims


def build_wall(assets, ttf, warn):
    """THE PAGE'S ONE MOVING ASSET: Tattoo, alive, composited into the real
    room and encoded as a single H.264 loop.

    WHY ONE VIDEO AND NOT A TRANSPARENT PORTRAIT OVER THE ROOM. The brief's
    first choice was an animated WebP with alpha in an <img>, laid over the
    room video. It was built and measured: at 1197 x 1196, Pillow's animated
    WebP came out at 181 KB a frame even with minimize_size on, because the
    encoder is writing near-whole frames rather than differences. The loop
    needs 232 of them, which is about 42 MB against a 6-9 MB budget, and no
    quality setting closes a gap that size without wrecking the portrait.
    A single H.264 loop costs a fraction of that because the codec actually
    codes the difference between frames, and the difference here is a
    fraction of a per cent of the cells. It also makes the point Billy was
    making better than two layers could: the portrait IS the capture now,
    the same pixels through the same encoder, not a sprite sitting on one.
    The cost is that --room re-renders instead of swapping a file, which is
    about ninety seconds.

    THE LOOP CLOSES. The room is 58 frames; the bake is four laps of it, so
    the room wraps exactly. The name's period is the lap length over the
    number of appearances, so it lands twice, in two different hashed
    places, and frame N is frame 0 by construction. No ping-pong: ping-pong
    would un-type the name backwards.
    """
    import numpy as np
    from PIL import Image, ImageFilter

    rooms = room_frames(assets, warn)
    nr = len(rooms)
    W_, H_ = rooms[0].size
    laps = max(1, int(round(LOOP_S * FPS / float(nr))))
    nf = nr * laps
    loop_s = nf / float(FPS)
    naps = max(1, int(round(loop_s / TIT_EVERY)))
    print("wall bake    : %d room frames x %d laps = %d frames @ %d fps "
          "= %.2f s, name %d times every %.2f s"
          % (nr, laps, nf, FPS, loop_s, naps, loop_s / naps))

    chars = glyph_table(PET_NAME)
    f = portrait_field(ttf, warn, H_ * HERO_VH / 100.0)
    rows, cols = f["rows"], f["cols"]
    atl = atlas(chars, ttf, CELL_W, CELL_H, FONT_PX)
    pw, ph = cols * CELL_W, rows * CELL_H
    print("portrait     : %d x %d cells of %dx%d px -> %d x %d px, %d%% of "
          "the frame height" % (cols, rows, CELL_W, CELL_H, pw, ph,
                                round(100.0 * ph / H_)))

    gy, gx = np.mgrid[0:H_, 0:W_].astype(np.float32)
    px0, py0 = int(W_ * HERO_X) - pw // 2, int(H_ * .52 - ph / 2)

    # ---- THE SILHOUETTE MASK, v5 ---------------------------------------- #
    # Billy: "the geode's bright web lines crossing it compete with it...
    # suppress/dim the room's web lines where they pass behind the figure
    # (soft mask following the silhouette, feathered, no visible edge or
    # box)". So the ground is the ANIMAL'S OWN SHAPE grown a few cells and
    # feathered over 26 px, not the ellipse - an ellipse is a hard circle
    # by another name and it is on the rejected list.
    sc = (f["on"].astype(np.uint8) * 255)
    sc = np.asarray(Image.fromarray(sc, "L").filter(
        ImageFilter.MaxFilter(SIL_DILATE))).astype(np.uint8)
    sil = np.zeros((H_, W_), dtype=np.uint8)
    sil[py0:py0 + ph, px0:px0 + pw] = np.asarray(
        Image.fromarray(sc, "L").resize((pw, ph), Image.BILINEAR))
    tight = np.asarray(Image.fromarray(sil, "L").filter(
        ImageFilter.GaussianBlur(10.0))).astype(np.float32) / 255.0
    sil = np.asarray(Image.fromarray(sil, "L").filter(
        ImageFilter.GaussianBlur(SIL_FEATHER))).astype(np.float32) / 255.0
    sil = np.clip(sil * 1.45, 0, 1)
    sil = (sil * sil * (3 - 2 * sil)).astype(np.float32)
    tight = np.clip(tight * 1.6, 0, 1).astype(np.float32)

    # the old ellipse survives only as a whisper of ground under the feet
    pr = np.sqrt(((gx - W_ * HERO_X) / (H_ * .54)) ** 2 +
                 ((gy - H_ * .52) / (H_ * .50)) ** 2)
    pool = np.clip(1.0 - POOL_K * np.clip(1.0 - pr, 0, 1), 1.0 - POOL_K, 1.0)
    pool = (pool * (1.0 - SIL_DIM * sil))[..., None].astype(np.float32)

    # ...and the field it is blurred by. v5: capped at BLUR_CAP so a fifth
    # of the sharp frame stands everywhere and the far edges stay legible,
    # and opened right out wherever the silhouette is, so the figure is the
    # sharp thing on the page by contrast and not by being crisp.
    fr = np.sqrt(((gx - W_ * HERO_X) / (pw * 0.62)) ** 2 +
                 ((gy - H_ * .52) / (ph * 0.60)) ** 2)
    fw = np.clip((fr - 1.0) / 0.95, 0, 1)
    field = np.minimum(fw * fw * (3 - 2 * fw), BLUR_CAP)
    field = (field * (1.0 - np.clip(sil * 1.15, 0, 1)))[..., None] \
        .astype(np.float32)

    # ---- CAST LIGHT ONTO THE WEB (SHINE, L20118) ------------------------ #
    # "soft patches of the picture's own colours thrown beside and below
    # it, never on it", ceiling 0.31. Two throws: Tattoo's sampled red from
    # the wings, Tattoo's sampled gold from the legs and markings. They are
    # built once as static shapes and only breathe per frame.
    def throw(cells):
        m = np.zeros((H_, W_), dtype=np.uint8)
        m[py0:py0 + ph, px0:px0 + pw] = np.asarray(
            Image.fromarray((cells.astype(np.uint8) * 255), "L")
            .resize((pw, ph), Image.BILINEAR))
        r8 = max(2.0, H_ * LEAK_REACH / 8.0 / 2.2)
        big = np.asarray(Image.fromarray(m, "L")
                         .resize((W_ // 8, H_ // 8), Image.BOX)
                         .filter(ImageFilter.GaussianBlur(r8))
                         .resize((W_, H_), Image.BILINEAR)).astype(np.float32)
        return (big / max(1e-3, float(big.max()))) ** LEAK_SPREAD

    lk_r, lk_g = throw(f["is_red"]), throw(f["is_gold"])
    rng = np.random.default_rng(7)
    nz = (rng.random((max(2, H_ // 24), max(2, W_ // 24))) * 255).astype(np.uint8)
    nz = np.asarray(Image.fromarray(nz, "L").resize((W_, H_), Image.BICUBIC)
                    ).astype(np.float32) / 255.0
    nz = (0.60 + 0.40 * nz).astype(np.float32)      # soft and uneven
    off = (1.0 - tight).astype(np.float32)          # never ON the figure
    lk_r = (lk_r * nz * off).astype(np.float32)
    lk_g = (lk_g * nz * off).astype(np.float32)
    red255 = np.array(RED, dtype=np.float32)
    gold255 = np.array(GOLD, dtype=np.float32)
    # the two drift periods, snapped so they divide the loop exactly
    ta = loop_s / max(1.0, round(loop_s / LEAK_TA))
    tb = loop_s / max(1.0, round(loop_s / LEAK_TB))
    print("cast light   : red + gold onto the web, max %.2f, breathing on "
          "%.2f s and %.2f s" % (LEAK_MAX, ta, tb))

    # the direction the room's hue is pushed in: LOOKS.A's own ink (L4543)
    # at unit luminance, so the grade moves hue and never brightness
    gt = np.array(PAL_INK, dtype=np.float32)
    green_dir = (gt / float(gt[0] * .2126 + gt[1] * .7152 + gt[2] * .0722)
                 ).astype(np.float32)

    state = {"r": np.zeros((rows, cols), dtype=np.float32),
             "s": np.zeros((rows, cols), dtype=np.int8)}
    # SETTLE THE EASED STATE FIRST. The glint's response is a filter with
    # memory, so frame 0 of a cold run is not frame 0 of a running loop and
    # the seam would show. One silent lap fixes it.
    for i in range(nf):
        live_frame(f, i / float(FPS), loop_s, PET_NAME, state, naps)

    tmp = os.path.join(assets, "_bake")
    if os.path.isdir(tmp):
        shutil.rmtree(tmp)
    os.makedirs(tmp)
    # ---- v6: THE STATIC HALF OF THE BANNER, built once ------------------ #
    # The plate and the artwork never move. Only the lettering does, which
    # is most of why the real banner is calm to look at.
    def up(a):
        return np.repeat(np.repeat(a, CELL_H, axis=0), CELL_W, axis=1)

    # THE LETTERING'S OWN MASK. inkv carries a constant 0.12 (L14205), so
    # without this the whole portrait RECTANGLE glows faintly and the page
    # shows a soft box around the figure - which is the one thing Billy has
    # rejected in every round. One cell of blur so the mask has no step.
    onf = np.asarray(Image.fromarray(
        (up(f["on"].astype(np.float32)) * 255).astype(np.uint8), "L")
        .filter(ImageFilter.GaussianBlur(CELL_W * 0.9))).astype(np.float32) / 255.0
    v0_px = up(f["v0"]).astype(np.float32)
    bright_px = up(f["bright"]).astype(np.float32)
    rc_px = up(f["rc"]).astype(np.float32)
    plate_px = up(f["plate"]).astype(np.float32)
    art_px = f["ink_art"]
    fe_px = f["feather"][..., None]
    # the plate is one value a cell by construction, so it is given the
    # smallest blur that takes the block edges off without softening it
    plate_px = np.asarray(
        Image.fromarray(np.clip(plate_px * 255, 0, 255).astype(np.uint8),
                        "RGB").filter(ImageFilter.GaussianBlur(1.6))
        ).astype(np.float32) / 255.0
    # the scanline, L14279: uScan 0.26 at half the cell pitch
    yrow = np.arange(ph, dtype=np.float32)
    scan = (1.0 - GP_SCAN * (0.5 + 0.5 * np.cos(
        yrow * 2 * math.pi / max(2.0, CELL_H * 0.5))))[:, None]
    L709 = np.array([.2126, .7152, .0722], dtype=np.float32)

    def bloom_of(x):
        """L14663-14712: 1/8 res, cut at 0.62, 13-tap, back up."""
        l = np.maximum(x @ L709, 1e-4)
        cut = x * (np.maximum(0.0, l - GP_BLOOM_T) / l)[..., None]
        s = Image.fromarray(np.clip(cut * 255, 0, 255).astype(np.uint8), "RGB")
        s = s.resize((max(1, pw // 8), max(1, ph // 8)), Image.BOX) \
             .filter(ImageFilter.GaussianBlur(2.6)) \
             .resize((pw, ph), Image.BILINEAR)
        return np.asarray(s).astype(np.float32) / 255.0

    for i in range(nf):
        gia, gib, mixw, ink = live_frame(f, i / float(FPS), loop_s,
                                         PET_NAME, state, naps)
        # GLYPH COVERAGE, CROSS-FADED between the cell's own character and
        # the neighbor it is stepping to. Two gathers, one lerp.
        ga = atl[gia].transpose(0, 2, 1, 3).reshape(ph, pw).astype(np.float32)
        gb = atl[gib].transpose(0, 2, 1, 3).reshape(ph, pw).astype(np.float32)
        m = up(mixw)
        g = ((ga * (1 - m) + gb * m) / 255.0)

        # ---- HOW MUCH INK THIS PIXEL CARRIES (L14198-14207) ------------- #
        #   inkv  = chan * g                      the cell's own brightness
        #         + termGain * (0.12 + 0.95 * g)  the lettering's own ink,
        #                                         and its faint lit ground
        #         + bl * uGlow * uBloom * (0.30 + 0.70 * g)
        #         + uFill * (0.05 + 0.30 * v)
        # uGlow = L.glow 0.55 x PAL.glow 0.70, uBloom = PAL.bloom 0.55,
        # uFill = L.fill 0.10 x PAL.fill 0.30. The 0.12 is the reason the
        # gaps between strokes glow instead of going black.
        inkv = v0_px * g + GP_TERM * (0.12 + 0.95 * g) \
            + GP_FILL * (0.05 + 0.30 * v0_px)
        # THE PICTURE IS IN HOW BRIGHT EACH MARK IS. Without this every
        # glyph burns at the same level, the figure is a flat stencil and
        # the black body is as bright as the mane.
        inkv = inkv * up(ink) * bright_px
        inkv = inkv * scan * GP_TRIM * onf
        letter = rc_px * inkv[..., None]

        # the bloom is read off what is already down, then fed back in
        bl_img = bloom_of(np.clip(plate_px * fe_px + letter, 0, 4))
        bl = bl_img @ L709
        letter = letter + rc_px * (bl * GP_GLOW * GP_BLOOMK
                                   * (0.30 + 0.70 * g))[..., None]
        letter = letter + bl_img * GP_HAZE          # haze, PAL.haze 0.10

        # ---- the lettering is BLURRED, the picture is not --------------- #
        # Billy on the banner: "this blur on the banners looks like crap"
        # was about the ART. The characters are soft; what they lie on is
        # sharp. tapDisc's chroma split (L17114) is the half-pixel red and
        # blue parting inside that blur.
        lb = np.asarray(Image.fromarray(
            np.clip(letter * 255, 0, 255).astype(np.uint8), "RGB")
            .filter(ImageFilter.GaussianBlur(LETTER_BLUR))).astype(np.float32)
        lim = Image.fromarray(lb.astype(np.uint8), "RGB")
        lb[..., 0] = np.asarray(lim.getchannel("R").transform(
            (pw, ph), Image.AFFINE, (1, 0, -LETTER_CHROMA, 0, 1, 0),
            Image.BILINEAR)).astype(np.float32)
        lb[..., 2] = np.asarray(lim.getchannel("B").transform(
            (pw, ph), Image.AFFINE, (1, 0, LETTER_CHROMA, 0, 1, 0),
            Image.BILINEAR)).astype(np.float32)
        lb = lb / 255.0

        # ---- BANART (L17265-17296): the real picture UNDERNEATH --------- #
        # art.rgb * k * feather * (1 - 0.75 * lum(lettering)). Held back
        # where a character is dense, filling the gaps where it is not,
        # which is the whole of what reads as UNDERNEATH rather than over.
        # k is 0.36 in the original. Tattoo is a black animal on a black
        # room and 0.36 of it is nothing, so it is 0.52 here and nothing
        # else about the blend is changed.
        bll = np.clip(lb @ L709, 0, 1)
        artv = art_px * (ART_K * fe_px * (1.0 - ART_HOLD * bll)[..., None])
        # THE DARK GAPS BETWEEN THE ROWS. In Billy's banner the picture is
        # read THROUGH rows of glyphs and the rows have black between them.
        # The glyph's own 0.92 of a cell leaves one pixel in thirteen,
        # which is not it. The scanline is on the lettering by L14279; the
        # plate and the art take 55% of the same band, so the row rhythm
        # runs through the whole portrait and not only through the ink.
        sb = 1.0 - (1.0 - scan) * SCAN_BASE
        port = np.clip((plate_px * fe_px + artv) * sb[..., None] + lb, 0, 1)

        base = np.asarray(rooms[i % nr]).astype(np.float32)
        # ---- the room, graded toward the same family, muted ------------- #
        # Billy: "the subtle addition of these kind of greens... in a more
        # muted way as to not take away from the dark vibe". The room's
        # own lettering keeps its luminance; only its hue moves, toward
        # LOOKS.A's tint (L4543). Red and gold stay the pet's.
        yr = base @ np.array([.2126, .7152, .0722], dtype=np.float32)
        base = base * (1 - ROOM_GREEN) + \
            (yr[..., None] * green_dir[None, None, :]) * ROOM_GREEN
        base = base * pool

        sub = base[py0:py0 + ph, px0:px0 + pw]
        # SCREEN, not paste: a thing lettered in light is light ADDED to
        # the room, and the room's own texture stays visible through it.
        p255 = port * 255.0
        lit = 255.0 - (255.0 - sub) * (255.0 - p255) / 255.0
        base[py0:py0 + ph, px0:px0 + pw] = lit

        # ---- the cast light, v5 ----------------------------------------- #
        # It TINTS the light that is already in the room: a pixel's own
        # luminance is kept and only its hue moves, weighted by how lit the
        # pixel is, so the web's bright lines take the colour and the dark
        # field between them takes none. No fog, no new shapes, no edges.
        t_ = i / float(FPS)
        br = (1.0 - LEAK_BREATH) + LEAK_BREATH * (
            0.5 + 0.5 * math.sin(2 * math.pi * t_ / ta))
        bg = (1.0 - LEAK_BREATH) + LEAK_BREATH * (
            0.5 + 0.5 * math.sin(2 * math.pi * t_ / tb + 1.9))
        y = base[..., 0] * .3 + base[..., 1] * .59 + base[..., 2] * .11
        hotw = np.clip((y / 255.0 - LEAK_KNEE) / (LEAK_FULL - LEAK_KNEE),
                       0, 1)
        wr = lk_r * hotw * (LEAK_MAX * br)
        wg = lk_g * hotw * (LEAK_MAX * bg)
        tot = np.maximum(wr + wg, 1e-6)
        tint = (red255[None, None, :] * (wr / tot)[..., None] +
                gold255[None, None, :] * (wg / tot)[..., None])
        tl = np.maximum(tint[..., 0] * .3 + tint[..., 1] * .59 +
                        tint[..., 2] * .11, 1.0)
        tinted = np.clip(y[..., None] * (tint / tl[..., None]), 0, 255)
        w = np.clip(wr + wg, 0, LEAK_MAX)[..., None]
        base = base * (1 - w) + tinted * w

        # THE BLUR FIELD (buildComposite L16612): heavy at the periphery,
        # the subject kept clear, applied AFTER the lettering. This is the
        # door's field read the plain way - one clear spot sized to cover
        # the artwork, everything outside it falling off to BLUR_MAX.
        sharp = np.clip(base, 0, 255).astype(np.uint8)
        soft = np.asarray(Image.fromarray(sharp, "RGB")
                          .filter(ImageFilter.GaussianBlur(BLUR_MAX))
                          ).astype(np.float32)
        base = sharp.astype(np.float32) * (1 - field) + soft * field

        # ...and the one place that gets the opposite treatment. Billy:
        # "keep a little soft focus and texture on it, clearly less than
        # everything else, so it reads as the sharp thing by contrast."
        # A gentle unsharp inside the feathered silhouette only - it adds
        # no detail the lettering did not already draw, it just stops the
        # encode and the page's own blur from eating it.
        bs = np.clip(base, 0, 255).astype(np.uint8)
        us = np.asarray(Image.fromarray(bs, "RGB").filter(
            ImageFilter.GaussianBlur(SIL_SHARP_R))).astype(np.float32)
        base = base + (base - us) * (SIL_SHARP * sil)[..., None]
        Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB") \
             .save(os.path.join(tmp, "f%04d.png" % i))
        if i % 40 == 0:
            print("  frame %d/%d" % (i, nf))

    mp4 = os.path.join(assets, "wall-%s.mp4" % ROOM)
    subprocess.run(
        [FFMPEG, "-y", "-loglevel", "error", "-framerate", str(FPS),
         "-i", os.path.join(tmp, "f%04d.png"),
         "-c:v", "libx264", "-preset", "slow", "-crf", str(CRF),
         "-pix_fmt", "yuv420p", "-profile:v", "high",
         # ONE KEYFRAME: a loop that re-keys mid-way hitches on the wrap
         "-g", "100000", "-keyint_min", "100000", "-sc_threshold", "0",
         "-x264-params", "keyint=100000:min-keyint=100000:scenecut=0",
         "-movflags", "+faststart", "-r", str(FPS), mp4], check=True)
    poster = os.path.join(assets, "poster-%s.webp" % ROOM)
    Image.open(os.path.join(tmp, "f%04d.png" % 0)) \
         .resize((1280, 720), Image.LANCZOS) \
         .save(poster, "WEBP", quality=74, method=6)
    if CHECK:
        os.makedirs(CHECK, exist_ok=True)
        for tag, i in (("start", 0), ("mid", nf // 3), ("end", nf // 2)):
            shutil.copyfile(os.path.join(tmp, "f%04d.png" % i),
                            os.path.join(CHECK, "rf-%s.png" % tag))
    shutil.rmtree(tmp)
    # THE COPIED SOURCE ROOM IS A BUILD INTERMEDIATE, not an asset. It is
    # only here so the bake can decode the renderer's own pixels; shipping
    # it would put a megabyte of dead weight on the CDN.
    for junk in ("wall.mp4", "poster-src.webp"):
        q = os.path.join(assets, junk)
        if os.path.isfile(q):
            os.remove(q)
    return {"frames": nf, "fps": FPS, "loop_s": round(loop_s, 3),
            "laps": laps, "room_frames": nr, "naps": naps,
            "px": [W_, H_], "crf": CRF,
            "portrait_px": [pw, ph], "cells": [cols, rows],
            "mp4_bytes": os.path.getsize(mp4),
            "poster_bytes": os.path.getsize(poster)}


def hero_vs_room(path):
    """The one comparison that decides whether the hero reads: the inked
    cells INSIDE the portrait's box against the room OUTSIDE it, on the
    finished frame. Billy's test is 'a stranger would know there is a
    creature there', and that needs the subject above its surroundings."""
    import numpy as np
    from PIL import Image
    g = np.asarray(Image.open(path).convert("L")).astype(np.float32)
    H_, W_ = g.shape
    ph = int(H_ * HERO_VH / 100.0)
    pw = int(ph * 121 / 65.0)
    y0, x0 = int(H_ * .52 - ph / 2), int(W_ * HERO_X) - pw // 2
    box = g[max(0, y0):y0 + ph, max(0, x0):x0 + pw]
    out = g.copy(); out[max(0, y0):y0 + ph, max(0, x0):x0 + pw] = -1
    room = out[out >= 0]
    inked = box[box > np.percentile(box, 55)]
    print("  HERO vs ROOM: hero inked median %.1f p99 %.1f | room median %.1f "
          "p99 %.1f | hero/room median %.2fx"
          % (np.median(inked), np.percentile(inked, 99), np.median(room),
             np.percentile(room, 99),
             np.median(inked) / max(np.median(room), 1e-6)))


def measure(path_or_arr, label):
    """Say out loud what the thing this build made actually measures, in the
    same numbers the room was measured in, so the two can be compared."""
    import numpy as np
    from PIL import Image, ImageFilter
    im = (Image.open(path_or_arr) if isinstance(path_or_arr, str)
          else Image.fromarray(path_or_arr))
    # A TRANSPARENT IMAGE IS MOSTLY NOTHING, and measuring the nothing just
    # reports the page background. Only the cells that are actually drawn
    # are compared with the room.
    hit = None
    if im.mode == "RGBA":
        hit = np.asarray(im)[..., 3] > 32
        bg = Image.new("RGB", im.size, unhex(INK))
        bg.paste(im, (0, 0), im)
        im = bg
    im = im.convert("RGB")
    g = np.asarray(im.convert("L")).astype(np.float32)
    if hit is None:
        hit = np.ones(g.shape, dtype=bool)
    a = np.asarray(im).astype(np.float32)
    sm = np.asarray(im.convert("L").filter(
        ImageFilter.GaussianBlur(1.6))).astype(np.float32)
    dxf = np.abs(np.diff(g, axis=1))
    dx = dxf[hit[:, :-1]]
    sat = ((a.max(2) - a.min(2)) / np.maximum(a.max(2), 1))[hit]
    gh, hf = g[hit], (g - sm)[hit]
    print("  %-10s p01 %4.1f med %5.1f p99 %5.1f | dx %.2f | hf %.2f "
          "dark-hf %.2f | sat %.3f"
          % (label, np.percentile(gh, 1), np.median(gh), np.percentile(gh, 99),
             dx.mean(), hf.std(), hf[gh < 40].std() if (gh < 40).any() else 0.0,
             sat.mean()))


# --------------------------------------------------------------------------- #
# the contact sheet - six rooms, one picture                                  #
# --------------------------------------------------------------------------- #

# THE CONTACT SHEET IS GONE. Billy, on being shown one: options belong in
# the browser, not in a big image sheet. `--room KIND` bakes a room and
# writes preview-KIND.html beside it, and preview.html is whichever was
# built last, so the six live side by side at a URL each.


def composite_check(assets, art, ttf, vw, vh, tag, room):
    """The page as the browser will build it: a baked frame, the text the
    stylesheet draws over it with the same blur and bloom, then the grain,
    the scanline and the vignette. Not a renderer - a way to see whether the
    page reads as ONE picture before anyone opens a browser."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    heavy, light, ncols = art
    out = []
    for which in ("start", "mid", "end"):
        wp = os.path.join(CHECK, "rf-%s.png" % which)
        if not os.path.isfile(wp):
            continue
        base = Image.open(wp).convert("RGB").resize((vw, vh), Image.LANCZOS)

        lay = Image.new("RGBA", (vw, vh), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        size = int(min(vw * NAME_WIDE / (ncols * NAME_AR), vh * 0.020, NAME_CAP))
        fnt = ImageFont.truetype(ttf, max(5, size))
        for rws, colr in ((light, hexs(RED)), (heavy, BONE)):
            yy = int(vh * .030)
            for line in rws:
                d.text((vw // 2, yy), line, font=fnt, fill=colr, anchor="ma")
                yy += max(5, size)
        fs = ImageFont.truetype(ttf, 12)
        fb = ImageFont.truetype(ttf, 10)
        x, yy = int(vw * .032), int(vh - vh * .095 - 170)
        d.text((x, yy), "F L A S H   S H E E T", font=fb, fill=hexs(GOLD))
        yy += 20
        for k, v in FACTS:
            d.text((x, yy), "%-8s  %s" % (k, v), font=fs, fill=BONE)
            yy += 23
        d.line([x, yy + 4, x + 190, yy + 4], fill=LINE)
        yy += 14
        for k, v in SLOT_ROWS:
            d.text((x, yy), "%-8s  %s" % (k, v), font=fs, fill=DIM)
            yy += 23
        d.text((vw - int(vw * .032), int(vh - vh * .095 - 48)),
               room["label"], font=fb, fill=hexs(GOLD), anchor="ra")
        d.text((vw - int(vw * .032), int(vh - vh * .095 - 28)),
               MARK_LINK_LABEL,
               font=fb, fill=DIM, anchor="ra")
        d.text((vw - int(vw * .032), int(vh - vh * .095 - 8)),
               PET_OWNER.upper(), font=fb, fill=DIM, anchor="ra")
        nav = "   ".join(sl[0] for sl in SLOTS) + "   " + LEAVE_LABEL
        d.text((vw // 2, vh - 24), nav, font=fb, fill=DIM, anchor="ma")
        la = np.asarray(lay).astype(np.float32)
        lt, lta = treat(la[..., :3].astype(np.uint8),
                        la[..., 3].astype(np.uint8), seed=3, grain=False)
        lay = Image.fromarray(np.dstack([lt, lta]), "RGBA")
        base = Image.alpha_composite(base.convert("RGBA"), lay).convert("RGB")

        arr = np.asarray(base).astype(np.float32)
        yy_ = np.arange(vh)[:, None, None]
        arr *= (1.0 - 0.055 * (np.cos(yy_ * math.pi / 2.0) * .5 + .5))
        gy, gx = np.mgrid[0:vh, 0:vw].astype(np.float32)
        rr = np.sqrt(((gx - vw * .5) / (vw * .62)) ** 2 +
                     ((gy - vh * .48) / (vh * .62)) ** 2)
        arr *= np.clip(1.0 - 0.34 * np.clip((rr - .72) / .8, 0, 1),
                       0.6, 1.0)[..., None]
        pt = os.path.join(assets, "paper.webp")
        if os.path.isfile(pt):
            tile = Image.open(pt).convert("RGBA")
            sheet = Image.new("RGBA", (vw, vh))
            for ty in range(0, vh, tile.size[1]):
                for tx in range(0, vw, tile.size[0]):
                    sheet.paste(tile, (tx, ty))
            pa = np.asarray(sheet).astype(np.float32)
            arr *= (1.0 - 0.42 * (pa[..., 3:4] / 255.0))
        rng = np.random.default_rng(23 + len(which))
        arr += rng.normal(0.0, 3.4, (vh, vw))[..., None]
        base = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
        path = os.path.join(CHECK, "page-%s-%s.png" % (tag, which))
        base.save(path)
        out.append(path)
    return out


# --------------------------------------------------------------------------- #
# the flash sheet's facts                                                     #
# --------------------------------------------------------------------------- #

# ONE CONTINUOUS LIST, in the order the site's own pet card reads, with the
# owner last. The old divider between known facts and blank slots went with
# it: nothing is blank any more, so the rule had nothing left to divide.
SHEET_ROWS = [("NAME", PET_NAME.upper()),
              ("PET ID", PET_ID),
              ("HATCHED", HATCHED_VALUE),
              ("SPECIES", SPECIES_VALUE),
              ("COLOR", PET_COLOR.upper()),
              ("AGE", AGE_VALUE),
              ("OWNER", PET_OWNER.upper())]
# kept for the offline composite check, which draws the sheet as two blocks
FACTS = [r for r in SHEET_ROWS if r[0] != "AGE"]
SLOT_ROWS = [r for r in SHEET_ROWS if r[0] == "AGE"]


# --------------------------------------------------------------------------- #
# the stylesheet                                                              #
# --------------------------------------------------------------------------- #

class out_adder(object):
    def __init__(self):
        self.rows = []

    def add(self, s):
        self.rows.append(s)


def build_css(art, room, grain, paper):
    a = out_adder()
    A = a.add

    A('@font-face{font-family:"INKMono";font-weight:400;font-style:normal;'
      'font-display:swap;src:url("%s") format("woff2")}' % FONT_WOFF)
    A('@font-face{font-family:"INKMono";font-weight:500;font-style:normal;'
      'font-display:swap;src:url("%s") format("woff2")}' % FONT_WOFF5)

    heavy, light, cols = art
    nmk = NAME_WIDE * 100.0 / (max(cols, 1) * NAME_AR)

    A("#my-overlay{--ink:%s;--bone:%s;--dim:%s;--line:%s;--red:%s;--gold:%s;"
      "--mono:\"INKMono\",ui-monospace,monospace;--nmk:%.4f;"
      "--hero:%dvh;"
      "position:fixed;top:0;left:0;width:100vw;height:100vh;z-index:999999999;"
      "background:var(--ink);overflow:hidden;font-family:var(--mono);"
      "color:var(--bone);-webkit-font-smoothing:antialiased}"
      % (INK, BONE, DIM, LINE, hexs(RED), hexs(GOLD), nmk, HERO_VH))

    A("#ink-boot{z-index:80;animation:ink-off .34s linear .20s forwards;"
      "pointer-events:none}")
    A("@keyframes ink-off{to{opacity:0;visibility:hidden}}")

    # ---- the wall: a real room, untouched ----------------------------------
    A(".ink-wall{position:absolute;inset:0;z-index:0;background:"
      "url(assets/poster-" + ROOM + ".webp) center center / cover no-repeat var(--ink)}")
    A("#my-overlay .ink-wall > video{position:absolute;inset:0;width:100%;"
      "height:100%;object-fit:cover;object-position:center center;"
      "display:block;image-rendering:auto}")

    A(".ink-stage{position:absolute;inset:0;z-index:2;mix-blend-mode:screen}")

    # ---- the portrait, the hero --------------------------------------------
    # THE PORTRAIT IS IN THE WALL NOW. v2 laid a separate portrait image
    # over the room; the living bake composites Tattoo into the room's own
    # frames, so there is no hero element, no pool element and no pet image
    # to lay out - the one <video> carries all three.

    # ---- TATTOO, the block ASCII -------------------------------------------
    # NOTHING ON THIS PAGE IS CRISP. The name, the sheet and the links all
    # wear a sub-pixel blur and a bloom, so browser-drawn text sits in the
    # same focus as the capture behind it.
    # ---- TATTOO, the LETTERED STRIP ---------------------------------
    # v10, Billy: "the name is too big and prominent while also being
    # boring. We need to take more inspiration from the art banner."  The
    # block ASCII is gone. The name is now a band of the same 7 x 13 cells,
    # the same ramp and the same Night ink as the portrait, with TATTOO
    # standing out of a quiet field of dots - and it is alive, with the
    # same calm flicker and the same drifting glint.
    #
    # THE BLACK DROPS OUT ON `screen`, AND ONLY THERE. The strip is an mp4,
    # so it has no alpha; screen is what removes its ground. It has to sit
    # on .ink-stage as well, because the stage is its own stacking context
    # at z-index 2 and a blend inside one does not reach past it. A filter
    # on .nm-strip makes a second context and breaks it, so there is none.
    A(".nm-strip{position:absolute;left:0;right:0;top:3.0vh;z-index:6;"
      "text-align:center;pointer-events:none;mix-blend-mode:screen;"
      "animation:ink-in .9s linear .25s both}")
    A(".nm-strip>video{width:min(62vw,1050px);height:auto;"
      "display:inline-block}")
    A("@keyframes ink-in{from{opacity:0}to{opacity:1}}")

    # ---- the flash sheet ----------------------------------------------------
    # text-align IS NOT DECORATION HERE. The host page wraps the paste in a
    # centered container, so every block that only inherited its alignment
    # came out centered on the live site and the labels no longer lined up.
    # Each block states its own alignment: the sheet left, the mark right,
    # the nav centered.
    A(".ink-sheet{position:absolute;left:3.2vw;top:9vh;z-index:6;"
      "text-align:left;"
      "font-size:12px;line-height:1.95;letter-spacing:.14em;filter:blur(.4px);"
      "text-shadow:0 0 3px rgba(232,222,208,.22),0 0 9px rgba(0,0,0,.95),"
      "0 0 18px rgba(0,0,0,.9);animation:ink-in .9s linear 1.5s both}")
    A(".ink-sheet b{display:block;color:var(--gold);font-weight:500;"
      "letter-spacing:.34em;font-size:10px;margin-bottom:6px}")
    A(".ink-sheet span{display:block;color:var(--dim);white-space:pre}")
    A(".ink-sheet span i{color:var(--bone);font-style:normal}")
    # THE AGE VALUE IS EMPTY IN THE PASTE and its text comes from CSS, so a
    # second stylesheet can change the number every day without the paste
    # being touched. It has to read exactly like the values beside it.
    A(".ink-sheet span i.ink-age{color:var(--dim);font-style:normal}")
    A(age_rule())
    A(".ink-sheet u{display:block;text-decoration:none;color:var(--line);"
      "border-top:1px solid var(--line);margin:9px 0 8px;width:190px}")
    A(".ink-slot span i,.ink-slot i{color:var(--dim)}")
    A(".ink-slot b{color:var(--line)}")

    A(".ink-mark{position:absolute;right:3.2vw;top:9vh;z-index:6;"
      "text-align:right;font-size:10px;line-height:2.1;letter-spacing:.3em;"
      "color:var(--dim);filter:blur(.4px);"
      "text-shadow:0 0 3px rgba(232,222,208,.2),0 0 9px rgba(0,0,0,.95);"
      "animation:ink-in .9s linear 1.8s both}")
    A(".ink-mark b{display:block;color:var(--gold);font-weight:400}")
    A(".ink-mark a{display:block;color:var(--dim);text-decoration:none}")
    A(".ink-mark a:hover{color:var(--red)}")

    # ---- the site's own navigation, never covered over ----------------------
    A(".ink-nav{position:absolute;left:0;right:0;bottom:0;z-index:9;"
      "display:block;text-align:center;padding:10px 8px 11px;filter:blur(.35px);"
      "background:linear-gradient(to top,rgba(0,0,0,.9),rgba(0,0,0,0));"
      "animation:ink-in .9s linear 2.0s both}")
    A(".ink-nav a{display:inline-block;margin:0 9px;font-size:10px;"
      "letter-spacing:.26em;color:var(--dim);text-decoration:none;"
      "text-shadow:0 0 8px rgba(0,0,0,.95)}")
    A(".ink-nav a:hover{color:var(--gold)}")
    A(".ink-nav a.ink-off{color:var(--red)}")

    # ====================================================================== #
    # THE THREE SCREEN LAYERS, over everything and under nothing.            #
    # Ported from the heavy build (../blizzicky/build.py, fx_css): the grain #
    # is LIVE because, in its words, "baked into a still it is the same      #
    # amplitude and reads as half of it, which is most of why our wall       #
    # looked clean beside his". One tile, half its specks lighter and half   #
    # darker so the page's own level does not move, jumped by whole pixels   #
    # with transform %d times a second. No blend mode, no filter, no repaint.#
    # ====================================================================== #
    # the sheet the page is printed on: static, under the live grain
    A(".ink-paper{position:absolute;inset:0;z-index:9;pointer-events:none;"
      "background-image:url(assets/paper.webp);background-repeat:repeat;"
      "background-size:" + str(paper["tile"]) + "px " +
      str(paper["tile"]) + "px;opacity:.42}")
    t = grain["tile"]
    # v5, Billy: "the noise is too impactful and needs to be muted because
    # it is super wild and moving a lot and feels in my face." The
    # portfolio's grain is a STATIC print texture; sixteen whole-tile steps
    # a second was this build inventing television snow. Four steps across
    # twelve seconds is one every three - it reads as a sheet that settles,
    # not as motion - and the opacity drops from .42 to .14.
    A(".ink-grain{position:absolute;inset:-%dpx;z-index:10;pointer-events:none;"
      "background-image:url(assets/grain.webp);background-repeat:repeat;"
      "opacity:%.2f;will-change:transform;"
      "animation:ink-grain %ds steps(1,end) infinite}"
      % (t, GRAIN_OPACITY, GRAIN_CYCLE_S))
    n = len(grain["offsets"])
    A("@keyframes ink-grain{"
      + "".join("%.4g%%{transform:translate3d(%dpx,%dpx,0)}"
                % (100.0 * i / n, -o[0], -o[1])
                for i, o in enumerate(grain["offsets"])) + "}")
    # A SOFT ROW BAND, NOT A SCANLINE. The room measures even/odd = 1.000:
    # there are no alternating lines in it, only the glyph rows, so a hard
    # 1-px scanline would be this build inventing a look again.
    A(".ink-scan{position:absolute;inset:0;z-index:11;pointer-events:none;"
      "background:repeating-linear-gradient(to bottom,rgba(0,0,0,0) 0px,"
      "rgba(0,0,0,0) 1px,rgba(0,0,0,.055) 2px,rgba(0,0,0,.055) 3px)}")
    A(".ink-vig{position:absolute;inset:0;z-index:12;pointer-events:none;"
      "background:radial-gradient(78% 72% at 50% 48%,rgba(0,0,0,0) 0%,"
      "rgba(0,0,0,.10) 62%,rgba(0,0,0,.44) 100%)}")

    # The CSS :target escape hatch is gone: v13 made the foot's red link a
    # plain link off the page, so nothing here has to hide the overlay.

    # ---- the shapes of smaller windows -------------------------------------
    A("@media (max-height:820px){#my-overlay{--hero:72vh}"
      ".ink-sheet{font-size:11px;line-height:1.8}}")
    A("@media (max-width:1100px){#my-overlay{--hero:66vh}}")
    A("@media (max-width:760px){#my-overlay{--hero:46vh}"
      ".ink-sheet{left:50%;transform:translateX(-50%);top:auto;bottom:12vh;"
      "text-align:center}.ink-sheet u{margin-left:auto;margin-right:auto}"
      ".ink-mark{display:none}.ink-real{width:130px;height:130px}"
      ".ink-nav a{margin:0 5px;font-size:9px;letter-spacing:.16em}}")
    A("@media (prefers-reduced-motion:reduce){#my-overlay *,"
      "#my-overlay *::before,#my-overlay *::after{animation:none !important;"
      "transition:none !important}#ink-boot{opacity:0;visibility:hidden}"
      ".ink-hero > img{clip-path:none !important;opacity:1 !important}"
      ".ink-real{display:none}#my-overlay .ink-wall > video{display:none}}")
    return "\n".join(a.rows) + "\n"


# --------------------------------------------------------------------------- #
# the paste                                                                   #
# --------------------------------------------------------------------------- #

def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;"))


BOOT = ('<div id="ink-boot" style="position:absolute;top:0;left:0;width:100%;'
        'height:100%;background:#07060a"><span style="position:absolute;'
        'top:50%;left:0;width:100%;text-align:center;font:10px monospace;'
        'letter-spacing:.3em;color:#8c8178">LOADING</span></div>')

OVERLAY_STYLE = ("position:fixed;top:0;left:0;width:100vw;height:100vh;"
                 "z-index:999999999;background:#07060a")


def age_days(today=None):
    """Tattoo's age in days, counted from the day Billy read it off the
    profile. Date-anchored on purpose: a missed daily run corrects itself
    on the next one instead of the number falling behind."""
    import datetime
    base = datetime.date(*(int(x) for x in AGE_BASE_DATE.split("-")))
    if today is None:
        try:
            from zoneinfo import ZoneInfo
            today = datetime.datetime.now(
                ZoneInfo("America/New_York")).date()
        except Exception:
            today = datetime.date.today()
    return AGE_BASE + (today - base).days


def age_rule(days=None):
    """The one rule both tattoo.css and age.css carry. Same selector and
    same specificity in both, so the later sheet simply wins."""
    return '.ink-age::after{content:"%d DAYS"}' % (
        AGE_BASE if days is None else days)


def row(label, value, slot=False):
    return ('<span%s><i>%s</i>  %s</span>'
            % (' class="ink-slot"' if slot else "", esc(label), esc(value)))


def body(room, local):
    base = "" if local else cdn_base()
    o = []
    # THE GATE, INLINE AND FIRST. The stylesheet is a second request and in
    # the gap before it applies the loop is display:block by the browser's
    # own default and autoplay has already started pulling it.
    o.append("<style>.ink-wall>video{display:none}</style>")
    if not local:
        o.append('<link rel="stylesheet" href="%stattoo.css">' % base)
    # AND THE DAY'S AGE, SECOND AND LAST, so its one rule overrides the
    # fallback in tattoo.css. If the request fails the fallback stands.
    o.append('<link rel="stylesheet" href="%s">'
             % ("age.css" if local else AGE_CSS_URL))
    o.append('<div id="my-overlay" style="%s">' % OVERLAY_STYLE)
    o.append(BOOT)
    o.append('<div class="ink-wall"><video src="%sassets/wall-%s.mp4" '
             'autoplay loop muted playsinline></video></div>' % (base, ROOM))
    o.append('<div class="ink-stage">')
    o.append('<div class="nm-strip"><video src="%sassets/name-h.mp4" '
             'autoplay loop muted playsinline></video></div>' % base)
    o.append('<div class="ink-sheet"><b>CREATU INFO</b>')
    for k, v in SHEET_ROWS:
        if k == "AGE":
            # EMPTY ON PURPOSE: the number arrives from age.css.
            o.append('<span><i>AGE</i>  <i class="ink-age"></i></span>')
        else:
            o.append(row(k, v))
    o.append("</div>")
    o.append('<div class="ink-mark"><b>FOREVER PET</b>'
             '<a href="%s">%s</a><a href="%s">%s</a></div>'
             % (esc(MARK_LINK_HREF), esc(MARK_LINK_LABEL),
                esc(PROFILE_HREF), PET_OWNER.upper()))
    o.append("</div>")
    # the three screen layers, over the stage and outside it
    o.append('<u class="ink-paper"></u><u class="ink-grain"></u>'
             '<u class="ink-scan"></u><u class="ink-vig"></u>')
    # THE SITE'S OWN NAVIGATION, so the overlay never strands the reader,
    # plus the one link that puts the real pet page back.
    o.append('<div class="ink-nav">')
    for label, href in SLOTS:
        o.append('<a href="%s">%s</a>' % (href, label))
    o.append('<a class="ink-off" href="%s">%s</a>'
             % (esc(LEAVE_HREF), LEAVE_LABEL))
    o.append("</div>")
    o.append("</div>")
    return "".join(o)


FILLER = """<h1>Rescreatu - pet page (mock host page)</h1>
<p>This stands in for the pet page the overlay covers. LEAVE PAGE at the
foot of the overlay is a plain link off the page.</p>
"""


def preview_html(bodytext, tag=""):
    pad = "".join("<p>Pet page filler line %d - stats, feed, play, the lot.</p>\n"
                  % i for i in range(1, 46))
    return ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            "<title>INK - Tattoo preview</title>"
            "<style>body{margin:0;padding:24px;background:#f3f1ea;color:#333;"
            "font:16px/1.5 Georgia,serif}</style></head><body>\n"
            + FILLER + pad
            + "\n<!-- ==== paste body below (all urls local) ==== -->\n"
            + '<link rel="stylesheet" href="tattoo%s.css">\n' % tag
            + bodytext + "\n</body></html>\n")


# --------------------------------------------------------------------------- #
# the allow-list                                                              #
# --------------------------------------------------------------------------- #

OK_TAGS = ("link", "div", "span", "a", "b", "i", "u", "img", "video",
           "source", "style")
OK_ATTRS = ("class", "id", "href", "src", "alt", "style", "rel", "as", "type",
            "autoplay", "loop", "muted", "playsinline", "width")
ATTR_ON = {"rel": ("link",), "as": ("link",), "type": ("link", "source"),
           "autoplay": ("video",), "loop": ("video",), "muted": ("video",),
           "playsinline": ("video",)}
TAG_RE = re.compile(r"<\s*([a-zA-Z][-\w]*)([^>]*)>")
ATTR_RE = re.compile(
    r"""([a-zA-Z_:][-\w:.]*)\s*(?:=\s*(?:"[^"]*"|'[^']*'|[^\s"'>]+))?""")


def check_paste(paste):
    low = paste.lower()
    for forbidden in ("<script", "javascript:", "onerror", "onload", "onclick",
                      " title="):
        if forbidden in low:
            sys.exit("PASTE REJECTED, forbidden: %r" % forbidden)
    tags, attrs, bad = {}, {}, []
    for m in TAG_RE.finditer(paste):
        t = m.group(1).lower()
        tags[t] = tags.get(t, 0) + 1
        if t not in OK_TAGS:
            bad.append("tag <%s>" % t)
        for at in ATTR_RE.findall(m.group(2)):
            at = at.lower()
            attrs[at] = attrs.get(at, 0) + 1
            if at.startswith("data-"):
                continue
            if at not in OK_ATTRS:
                bad.append("attribute %s= on <%s>" % (at, t))
            elif at in ATTR_ON and t not in ATTR_ON[at]:
                bad.append("attribute %s= on <%s>" % (at, t))
    show = lambda d: ", ".join("%s x%d" % (k, v) for k, v in sorted(d.items()))
    print("paste tags   : %s" % show(tags))
    print("paste attrs  : %s" % show(attrs))
    if bad:
        seen, uniq = set(), []
        for b in bad:
            if b not in seen:
                seen.add(b); uniq.append(b)
        sys.exit("PASTE REJECTED, outside the allow-list: " + "; ".join(uniq))


# --------------------------------------------------------------------------- #
# main                                                                        #
# --------------------------------------------------------------------------- #

def main():
    global REF, RED, GOLD, CHECK, ROOM, LOOP_S, FPS
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default=REF)
    ap.add_argument("--room", default=ROOM, choices=KINDS,
                    help="which captured room is the wall (default %s)" % ROOM)
    ap.add_argument("--loop", type=float, default=LOOP_S,
                    help="seconds of baked life; keep it a multiple of 11")
    ap.add_argument("--fps", type=int, default=FPS)
    ap.add_argument("--no-bake", action="store_true",
                    help="reuse the wall video, the poster and the name "
                         "strip already in assets/ and only re-emit the "
                         "paste, the stylesheet and the previews")
    ap.add_argument("--check", default=None,
                    help="write composite stills of the page to this folder")
    args = ap.parse_args()
    REF, CHECK, ROOM = args.ref, args.check, args.room
    LOOP_S, FPS = args.loop, args.fps

    warn = []
    os.makedirs(os.path.join(HERE, "fonts"), exist_ok=True)
    for f in (os.path.basename(FONT_WOFF), os.path.basename(FONT_WOFF5),
              "IBM-Plex-Mono-LICENSE.txt"):
        dst = os.path.join(HERE, "fonts", f)
        if not os.path.isfile(dst) and os.path.isfile(os.path.join(LITE_FONTS, f)):
            shutil.copyfile(os.path.join(LITE_FONTS, f), dst)

    if not os.path.isfile(PET_SRC):
        sys.exit("no pet art at %s" % PET_SRC)

    RED, GOLD, nr, ng = sample_palette(PET_SRC)
    print("palette      : red %s (%d px)  gold %s (%d px)"
          % (hexs(RED), nr, hexs(GOLD), ng))

    mono = mono_ttf(warn)
    if not mono:
        sys.exit("no mono face to draw with")

    assets = os.path.join(HERE, "assets")
    os.makedirs(assets, exist_ok=True)
    for stale in ("portrait.png",):
        if os.path.isfile(os.path.join(assets, stale)):
            os.remove(os.path.join(assets, stale))

    room = take_room(assets, ROOM, warn)
    print("wall         : %s / %s, %sx%s, %s frames, %s fps, %s s, %d bytes "
          "(copied, not re-encoded)"
          % (room["kind"], room["label"], room["px"][0], room["px"][1],
             room["frames"], room["fps"], room.get("dur_s"), room["mp4_bytes"]))

    # THE BAKE. The room's own pixels come back out of the file, Tattoo is
    # lettered into them alive, and the two go through one encoder together.
    if args.no_bake:
        # TEXT-ONLY RUNS. The wall and the strip are expensive and Billy has
        # already approved how they look, so --no-bake leaves both alone.
        room["mp4_bytes"] = os.path.getsize(
            os.path.join(assets, "wall-%s.mp4" % ROOM))
        room["poster_bytes"] = os.path.getsize(
            os.path.join(assets, "poster-%s.webp" % ROOM))
        print("wall         : reused, %d bytes (--no-bake)"
              % room["mp4_bytes"])
        print("name strip   : reused, %d bytes (--no-bake)"
              % os.path.getsize(os.path.join(assets, "name-h.mp4")))
    else:
        bake = build_wall(assets, mono, warn)
        room.update(bake)
        room["mp4_bytes"] = bake["mp4_bytes"]
        room["poster_bytes"] = bake["poster_bytes"]
        print("wall         : %s / %s, %dx%d, %d frames @ %d fps = %.2f s, "
              "crf %d, %d bytes"
              % (room["kind"], room["label"], bake["px"][0], bake["px"][1],
                 bake["frames"], bake["fps"], bake["loop_s"], bake["crf"],
                 bake["mp4_bytes"]))

        # THE NAME STRIP, baked with the portrait's own pipeline
        import build_name_mocks as NM
        # RUN AS A SCRIPT THIS MODULE IS `__main__`, so the mock builder's
        # own `import build_ink` loads a SECOND, cold copy with RED and GOLD
        # still None and the glyph table empty - and the strip bakes out
        # black. Hand it the module that is actually running.
        NM.B = sys.modules["__main__"] if __name__ == "__main__" else NM.B
        sw, sh = NM.strip("h", 150, 14)
        print("name strip   : %d x %d px, %d bytes"
              % (sw, sh, os.path.getsize(os.path.join(assets, "name-h.mp4"))))

    grain = grain_tile(os.path.join(assets, "grain.webp"))
    paper = paper_tile(os.path.join(assets, "paper.webp"))
    print("paper tile   : %d px static (pressure .30 / fibre .27 / toner .33),"
          " %d bytes" % (paper["tile"], paper["bytes"]))
    print("grain tile   : %d px, %d jumps, %d bytes"
          % (grain["tile"], len(grain["offsets"]), grain["bytes"]))

    art = name_art(PET_NAME, name_ttf(warn))
    print("name art     : %d cols x %d rows" % (art[2], NAME_ROWS))

    print("measured (the room's numbers are in TREATMENT at the top):")
    measure(os.path.join(ROOMS_DIR, "poster-%s.webp" % ROOM), "room")
    if CHECK and os.path.isfile(os.path.join(CHECK, "rf-mid.png")):
        measure(os.path.join(CHECK, "rf-mid.png"), "baked")
        hero_vs_room(os.path.join(CHECK, "rf-mid.png"))

    css = build_css(art, room, grain, paper)
    # ONE STYLESHEET AND ONE PREVIEW PER ROOM, plus tattoo.css / preview.html
    # as whichever was built last. Billy judges the rooms in the browser, so
    # the six sit at six URLs in this folder rather than on a contact sheet.
    open(os.path.join(HERE, "tattoo.css"), "w", encoding="utf-8").write(css)
    open(os.path.join(HERE, "tattoo-%s.css" % ROOM), "w",
         encoding="utf-8").write(css)
    # THE DAY'S AGE, ITS OWN ONE-RULE FILE. The workflow rewrites this file
    # on main every morning; nothing else in the build touches it.
    open(os.path.join(HERE, "age.css"), "w",
         encoding="utf-8").write(age_rule(age_days()) + "\n")
    print("age.css      : %s" % age_rule(age_days()))

    paste = body(room, local=False)
    check_paste(paste)
    open(os.path.join(HERE, "tattoo.html"), "w", encoding="utf-8").write(paste)
    lb = body(room, local=True)
    open(os.path.join(HERE, "preview.html"), "w", encoding="utf-8").write(
        preview_html(lb))
    open(os.path.join(HERE, "preview-%s.html" % ROOM), "w",
         encoding="utf-8").write(preview_html(lb, "-%s" % ROOM))
    print("preview      : preview-%s.html (and preview.html)" % ROOM)


    if CHECK:
        for vw, vh, tag in ((2560, 1440, "2560"), (1366, 768, "1366")):
            for p in composite_check(assets, art, mono, vw, vh, tag, room):
                print("check        : %s" % p)

    total = (room["mp4_bytes"] + room["poster_bytes"] + grain["bytes"]
             + os.path.getsize(os.path.join(assets, "name-h.mp4"))
             + paper["bytes"]
             + os.path.getsize(os.path.join(HERE, "tattoo.css"))
             + sum(os.path.getsize(os.path.join(HERE, "fonts", f))
                   for f in (os.path.basename(FONT_WOFF),
                             os.path.basename(FONT_WOFF5))
                   if os.path.isfile(os.path.join(HERE, "fonts", f))))
    print("paste chars  : %d" % len(paste))
    print("css bytes    : %d" % os.path.getsize(os.path.join(HERE, "tattoo.css")))
    print("first load   : %d bytes (%.2f MB)" % (total, total / 1048576.0))
    for w in warn:
        print("warn: %s" % w)


if __name__ == "__main__":
    main()
