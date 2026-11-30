#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
blizzicky LITE - Rescreatu profile builder, built to a weight budget.

The heavy build looked right and was slow on a Mac and on a strong PC. This
one puts weight and draw cost first:

  * ONE ROOM LOOP FOR THE WHOLE PAGE. Billy, 2026-11-26: "what if we did
    one background, this one, but in a high resolution longer animation?
    That should simplify a lot and make load easier right?" - so --room
    (default garden / OVERGROWTH) picks the single room every pet stands
    in, a pet's `kind` in pets.txt no longer picks a video, and the page
    ships ONE <video> instead of six. Twenty pets download one loop.
    The other five rooms stay on disk and are referenced from nothing.
  * EACH LOOP IS A TRUE PING-PONG: frames 0..N-1 then N-2..1, so the wrap
    pair is one source step like every other pair. No crossfade, no cut.
    rooms/rooms.json carries the measured proof.
  * ONE WALL LAYER. No stills-per-pet, no grain, no churn band, no mask
    sprite. A room change is a 0.5 s opacity crossfade, and a room that is
    neither current nor fading out is display:none, which is the only thing
    that stops a video decoding.
  * COMPOSITOR-ONLY MOTION. The row, the pets and the reveal move with
    transform and opacity. Nothing animates left/top/width/height, there is
    no backdrop-filter, no blend mode, no CSS mask, and no animated filter.
  * NOTHING IS PRELOADED WHOLESALE. A pet's reveal sheet and bar plates are
    fetched while it is the focused pet's NEIGHBOUR, off a 1 px element, so
    they are already there when the move happens.

    python3 build.py [--pets FILE] [--ref REF]

No JavaScript is emitted anywhere. profile.html is the text to paste into
the Rescreatu profile box; profile.css is served beside it from the CDN and
all of its own URLs are relative. preview.html is the same page with every
URL local, for `python3 -m http.server` in this folder.
"""

import colorsys
import json
import math
import os
import re
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))

CDN_REPO = "https://cdn.jsdelivr.net/gh/BillyTheArtist/rescreatu-images"
CDN_DIR = "/blizzicky/"
REF = "main"                      # --ref REF

USER_ID = None                    # Rescreatu user id for the GALLERY slot

MAXPETS = 40
KINDS = ["sky", "water", "cathedral", "garden", "void", "geode"]
LABEL = {"sky": "OPEN SKY", "water": "DEEP WATER", "cathedral": "RELIQUARY",
         "garden": "OVERGROWTH", "void": "THE VOID", "geode": "GEODE"}

# Night palette. Nothing else in the file invents a colour.
INK = "#05070a"
TEXT = "#c6d6d0"
DIM = "#677c78"
LINE = "#28373c"
TINT = "#9fd8bd"
ACCENT = "#ff4b2b"
EDGE = "#93a8a2"   # the ASCII name's edge cells: --text, stepped back

# ---- the row, as four numbers and nothing else ---------------------------
# ART stays 200: the pet art is 200 px and the BOX is never resized. The
# focused pet is made bigger with transform:scale(var(--fs)) instead, which
# is the compositor's job and not the layout's. FOCUS is that scaled size in
# pixels and is only used to place the name under the art.
ART = 200         # the pet box, and the pet art's own size
FSCALE = 1.28     # the focused pet's scale: 200 -> 256
FOCUS = 256       # ART * FSCALE, for the name's offset
GAP = 338         # focus centre -> first neighbour centre
STEP = 185        # distance between neighbours beyond that
NEAR = 0.50       # a neighbour's scale
WINDOW = 3        # pets this far from the focus are drawn; the rest are none
# MEASURED at 1440: the clear wall either side of the focused pet is
# 338 - 128 - 50 = 160 px and the wall between two neighbours is
# 185 - 100 = 85 px. The whole row is wider than the window on purpose -
# Billy, 2026-11-25: two neighbours a side stand clear and the third
# runs off the edge.

SLIDE = ".34s"    # the row's move
FADE = ".5s"      # the room crossfade
BOOT = ".18s"     # LOADING hold before its .3s fade

# ---- the unfocused pet's pixel preview ----------------------------------- #
# A PIX_N x PIX_N nearest-neighbour block of the pet, built here for every
# pet in the pets file and shown with image-rendering:pixelated. At the
# neighbour's 100 px a 16-cell grid is a 6 px block; 20 cells was too fine
# to read as blocks at this size.
PIX_DIR = "pix/"
PIX_N = 16
PIX_CUT = 90      # alpha at or over this is solid, under it is gone
PIX_FADE = 0.40   # how solid the block is over the ASCII closed frame

# ---- the name, as build-time ASCII art ----------------------------------- #
# The name is rasterised in UnifrakturCook 700 and sampled onto a character
# grid; the art lives in the STYLESHEET as content:"...", so the paste
# carries one empty span per pet and the glyphs stay crisp at any density.
NAME_ROWS = 10
NAME_AR = 0.6     # IBM Plex Mono's advance (0.6em) over its line-height (1em)
NAME_WIDE = 0.70  # the WIDEST name is this much of the viewport
NAME_FONT = "fonts/unifrakturcook-latin-700-normal.woff2"   # the fallback face
# BILLY PICKED STYLE A, 2026-11-30, off name-options.png: BOLD BLOCK CAPITALS.
# The blackletter never read as a word at fifteen-pixel type over a moving
# garden - "the pet names are just not readable due to style" - so the face is
# a heavy grotesque, set in capitals, sampled onto ten rows with a hard
# two-step threshold: body, edge, nothing. The face is only ever touched HERE,
# at build time; nothing about it ships, because what ships is the characters.
NAME_FACE = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
NAME_UPPER = True
NAME_BODY = "@"   # a cell this full or fuller is the letter's body
NAME_EDGE = "#"   # one step lighter, and the only lighter step there is
NAME_T_BODY = 0.45
NAME_T_EDGE = 0.18
NAME_STROKE = 0.0     # a bold face needs no dilation
NAME_TRACK = 0.08     # extra space between letters, in ems
NAME_CAP = 15          # the biggest a cell ever gets, in px
NAME_INK = "#eef7f1"     # the body: the brightest tone on the page
NAME_FRINGE = "#9db4ad"  # the edge, one step back from the body

# ---- the morph between rooms --------------------------------------------- #
# THE HEAVY BUILD'S OWN MORPH, PORTED. fx/ carries the sprite sheets his
# renderer's glyph pass produced from GMORPH (dur 1.40, spread .80, jit .22,
# width .24, tilt .34, churn .085): twenty-four frames of a one-pixel-per-cell
# mask stacked into one sheet, forward and backward, in four window sizes. The
# incoming room wears the FRONT sheet as a mask and is uncovered cell by cell;
# a band of churning characters wears the BAND sheet and rides the front. The
# sheet is stretched one frame to a windowful, so stepping it is a
# mask-position from 0% to 100% in steps(frames, jump-none) and nothing else.
FX_DIR = "fx/"
CHURN_ITER = 3    # .68 s a turn, so three turns cover the 1.4 s morph

ROOM_DIR = "rooms/"
# THE ONE ROOM. --room KIND overrides it. A pet's `kind` is still read and
# still validated against KINDS, because it is what the renderer measured for
# that pet and it still names the pet's palette ramp, but it no longer picks a
# video: every pet stands in THIS room, and the tint a neighbour wears is this
# room's tint. With a single room there is never a change of room, so the
# morph below is emitted only when more than one room ships.
ROOM = "garden"
PLATE_DIR = "plates/"
REVEAL_DIR = "reveal/"

# ---- the plate's own text row, covered and redrawn ----------------------- #
# MEASURED off plates/b-L-ink-*.webp and b-P-ink-*.webp, 2026-11-30. The
# captured plate BAKES THE PET'S NAME AND THE COUNT into row y 39..65: the
# left block reads PLACEHOLDER 05 and the right block 05 / 06, because the
# capture was six placeholder pets. Twenty-three real pets would wear a
# stranger's name on every bar. Recapturing twenty-three plates is a capture
# job; covering those two blocks and setting live text in the SAME CELL GRID
# is a build one. The renderer draws this row at two cells a glyph: 14 px
# advance, 26 px line, so the font-size is 14 / 0.6 = 23.3333 plate px (IBM
# Plex Mono's advance is 0.6em) and the text lands on the same grid.
BAR_TXT = {
    # tag: (name box, count box) in plate pixels, x y w h
    "L": ((14, 39, 196, 26), (1008, 39, 98, 26)),
    "P": ((14, 39, 196, 26), (287, 39, 98, 26)),
}
BAR_CELL = 14.0        # the row's glyph advance, in plate pixels
# MEASURED against the plate's own unlit labels (INVENTORY, EXPLORE,
# SHOPS, MERCHANT, RANCHER in b-L-ink-*.webp), 2026-11-30, after Billy
# said the strip was "crisper, whiter" than they are: those glyphs are
# NOT the full cell wide - they run about 0.92 of it - they are softer
# than a one-pixel blur, and their ink is a dim blue-grey, p99 about
# (113,111,117) with the mean over the ink at (93,92,95). BAR_FS is the
# glyph's size inside its 14 px cell, and it is NOT 1: the renderer set
# smaller type on a wider cell.
BAR_FS = 0.92
BAR_EM = BAR_CELL / 0.6 * BAR_FS
BAR_NAME_N = 14        # NAME + " NN" fits the 196 px block at 14 px a glyph
# BILLY, 2026-11-30: "why is the redrawn pet name/count so high res when it
# should be archaic ascii?" Because it was live browser text in a hinted
# webfont sitting on a plate that is a photograph of type. So the two blocks
# are now DRAWN AT PLATE RESOLUTION and shipped as pixels, in the plate's own
# cell grid, with the plate's own ground under them: the strip is cut from
# the plate itself, so there is no cover rectangle to see. The page scales
# that strip exactly as it scales the plate, and it goes soft with it.
# A TEXT-FREE SPAN OF THE SAME ROW, to build the ground out of. The block
# cannot simply be copied: the plate's own PLACEHOLDER 05 is in it, and type
# drawn over type is two words at once. MEASURED, same row (y 39..65): the
# landscape plate is clear from 220 to 700 and the portrait plate - which is
# crowded - from 251 to 287.
BAR_CLEAN = {"L": (220, 700), "P": (251, 287)}
# AND THE TEXT-FREE SPAN EACH BLOCK IS LEVELLED AGAINST: the stretch of the
# same row right next to that block, with no type and no edge pip in it.
# The row is not one level end to end - its left is a shade darker and a
# shade more magenta than its right - so a patch cut from one end and
# dropped at the other shows its edges, which is the "faintly darker
# rectangle" Billy saw around the count.
BAR_NEAR = {"L": {"name": (215, 320), "count": (930, 1006)},
            "P": {"name": (212, 236), "count": (253, 285)}}
BAR_SHEET = "plates/bar-text-%s.webp"
BAR_FONT = "fonts/ibm-plex-mono-latin-500-normal.woff2"
BAR_SS = 4             # supersample before the plate's own softness
BAR_BOLD = 0.0         # no dilation: the baked labels are not dilated
BAR_BLUR = 1.25        # the capture's softness, in plate pixels
BAR_GLOW = 1.7         # and its bloom
BAR_GLOW_A = 0.25
# THE INKS ARE THE LABELS', NOT THE OLD NAME ROW'S. The plate's baked name
# row was brighter than its labels; Billy wants the strip to read as one
# bar, so the name block now carries the labels' own ink and the count
# block keeps the count row's old step down from it (about 0.73).
BAR_NAME_INK = (126, 134, 131)
BAR_COUNT_INK = (93, 99, 97)

# the kind's four-stop ramp, as in the heavy build (hue, lightness, sat mult)
ENV = {
    "sky":       (0.58, [0.46, 0.58, 0.76, 0.98], 0.80),
    "water":     (0.50, [0.30, 0.46, 0.70, 0.96], 1.15),
    "cathedral": (0.09, [0.34, 0.52, 0.74, 0.99], 0.85),
    "garden":    (0.29, [0.30, 0.48, 0.70, 0.95], 1.10),
    "void":      (0.72, [0.26, 0.44, 0.68, 1.00], 0.95),
    "geode":     (0.85, [0.30, 0.50, 0.76, 1.00], 1.20),
}

PREFIX = "https://www.rescreatu.com"
SLOTS = [("HATCHERY", PREFIX + "/hatchery/"),
         ("INVENTORY", PREFIX + "/inventory/"),
         ("EXPLORE", PREFIX + "/explore/"),
         ("SHOPS", PREFIX + "/shops/"),
         ("MERCHANT", PREFIX + "/usershops/"),
         ("RANCHER", PREFIX + "/ranchershop/")]

# ---- the reveal sheet, re-rendered small --------------------------------- #
# MEASURED, 2026-11-25: 16 frames at scale 1 with a lossy alpha channel lands
# every one of the six at or under 120 KB, which is what keeps a move under
# 150 KB. The frame itself stays 200 px: the pet art is 200 px and resampling
# it is the one thing this build will not do.
RV_FRAMES = 16
RV_FPS = 12.0
RV_QUALITY = 32
RV_ALPHA_Q = 20



def cdn_base(ref=None):
    return CDN_REPO + "@" + (ref or REF) + CDN_DIR


# --------------------------------------------------------------------------- #
# pets.txt                                                                    #
# --------------------------------------------------------------------------- #

def read_pets(path):
    """placeholder | name | image url | kind | light [| id]

    The lite build is placeholder-only on purpose: the heavy build's live
    petpage fetch and its image-measured `kind` are unchanged in
    ../blizzicky/build.py and nothing here needs the network.
    """
    pets, warn = [], []
    for raw in open(path, encoding="utf-8"):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if not line.lower().startswith("placeholder"):
            raise ValueError("lite build takes placeholder lines only: " + line)
        bits = [b.strip() for b in line.split("|")]
        if len(bits) < 5:
            raise ValueError("bad placeholder line: " + line)
        _, name, img, kind, light = bits[:5]
        # THE ID IS OPTIONAL AND IT IS THE LAST FIELD, so every pets file
        # written before it existed still reads. A pet with no id is a pet
        # with no link on its picture and nothing else changes.
        pid = bits[5].strip() if len(bits) > 5 else ""
        if pid and not pid.isdigit():
            raise ValueError("the id must be digits: " + line)
        pets.append({"name": name, "img": img, "kind": kind, "light": light,
                     "id": pid})
    for i, p in enumerate(pets, 1):
        if p["kind"] not in KINDS:
            raise ValueError("unknown kind %r" % p["kind"])
        if p["light"] not in ("left", "right"):
            raise ValueError("light must be left or right")
        p["href"] = "#p%d" % i
        p["key"] = reveal_key(p["img"])
        p["rel"] = local_rel(p["img"])
    return pets, warn


def reveal_key(url):
    """pets/7/ginger/effect-derp-baby.png -> 7-ginger-effect-derp-baby"""
    parts = [q for q in urllib.parse.urlsplit(url).path.split("/") if q]
    if "pets" in parts:
        parts = parts[parts.index("pets") + 1:]
    if parts:
        parts[-1] = parts[-1].rsplit(".", 1)[0]
    return "-".join(parts)


def local_rel(url):
    """Where preview.html finds its own copy of a pet image."""
    path = urllib.parse.urlsplit(url).path.lstrip("/")
    return "pets/" + path.split("pets/", 1)[-1] if "pets/" in path else "pets/" + path


# --------------------------------------------------------------------------- #
# colour                                                                      #
# --------------------------------------------------------------------------- #

def ramp(kind):
    hue, ls, sm = ENV[kind]
    out = []
    for l in ls:
        s = min(1.0, max(0.40, 0.58 * sm))
        r, g, b = colorsys.hls_to_rgb(hue, l, s)
        out.append("#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255)))
    return out


def hue_sat(hexcol):
    v = hexcol.lstrip("#")
    r, g, b = (int(v[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    h, l, sat = colorsys.rgb_to_hls(r, g, b)
    return h * 360.0, sat, l


# grayscale(1) sepia(1) sends (v,v,v) to hue 38.5 at HLS saturation 0.242,
# so the chain only has to turn the wheel by the difference and multiply up.
SEPIA_HUE, SEPIA_SAT = 38.5, 0.242


def tint(kind, sat_cap=0.45):
    """KEPT FROM THE HEAVY BUILD, and measured to cost nothing here: it is a
    static filter on a 200 px layer, it never animates, and it is not on
    anything larger than a pet. Rotation in degrees and the saturate
    multiplier; brightness and contrast are flat in the rule."""
    h, sat, _ = hue_sat(ramp(kind)[1])
    return round(h - SEPIA_HUE, 1), round(min(sat, sat_cap) / SEPIA_SAT, 3)


# --------------------------------------------------------------------------- #
# the plates manifest (bar geometry and the per-pet bar pictures)             #
# --------------------------------------------------------------------------- #

def read_plates(warn):
    path = os.path.join(HERE, PLATE_DIR, "manifest.json")
    if not os.path.isfile(path):
        warn.append("no plates/manifest.json - the bar ships without a plate")
        return {}
    man = json.load(open(path, encoding="utf-8"))
    return man


def plate_pair(key):
    """The two files for one plate key, or {} when either is missing."""
    out = {}
    for tag in ("L", "P"):
        got = {}
        for state in ("ink", "lit"):
            f = "b-%s-%s-%s.webp" % (tag, state, key)
            if os.path.isfile(os.path.join(HERE, PLATE_DIR, f)):
                got[state] = PLATE_DIR + f
        if len(got) == 2:
            out[tag] = got
    return out


def plate_fallback(man, warn):
    """ONE PLATE FOR EVERY PET THAT HAS NONE OF ITS OWN.

    The plates in plates/ are the heavy build's capture of six placeholder
    pets, so a pet outside that six - every one of Billy's real pets - has
    no plate of its own and the bar would ship with no picture at all. With
    ONE room the plate is no longer the pet's: the bar's colour is the
    room's colour, so the plate captured in the ROOM's own env is the right
    one for all of them, and because every pet names the SAME TWO FILES the
    visitor downloads the plate once instead of once a pet.
    """
    for key, w in sorted((man.get("walls") or {}).items()):
        if (w or {}).get("env") == ROOM:
            pair = plate_pair(key)
            if pair:
                return key, pair
    for key in sorted((man.get("walls") or {})):
        pair = plate_pair(key)
        if pair:
            warn.append("no plate captured in the %s room - the bar wears "
                        "%s's plate" % (ROOM, key))
            return key, pair
    return None, {}


def _unwoff(rel, warn):
    """A woff2 in fonts/ as a TTF Pillow will open, via a temporary file, so
    no second copy of the face is ever committed or uploaded."""
    src = os.path.join(HERE, rel)
    if not os.path.isfile(src):
        warn.append("no %s" % rel)
        return None
    try:
        import tempfile
        from fontTools.ttLib import TTFont
        f = TTFont(src)
        f.flavor = None
        tmp = tempfile.NamedTemporaryFile(suffix=".ttf", delete=False)
        tmp.close()
        f.save(tmp.name)
        return tmp.name
    except Exception as exc:
        warn.append("woff2 -> ttf failed for %s (%s: %s)"
                    % (rel, type(exc).__name__, exc))
        return None


def bar_block(base, text, ink, scale, ttf):
    """One block of the plate's text row, repainted IN PLATE PIXELS.

    The plate is a capture of type, not type: its glyphs are soft, bloomed
    and a little heavier than the 500 weight this repo ships. So the text is
    set at BAR_SS times the plate's own resolution, dilated, brought back
    down, blurred by a fraction of a plate pixel and given the capture's
    bloom - and then laid over the plate's OWN pixels, which is why there is
    no rectangle behind it.
    """
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    import numpy as np
    w, h = base.size
    ss = BAR_SS
    fs = BAR_EM * scale * ss
    adv = BAR_CELL * scale * ss
    font = ImageFont.truetype(ttf, int(round(fs)))
    m = Image.new("L", (w * ss, h * ss), 0)
    d = ImageDraw.Draw(m)
    # MEASURED: the baked glyphs sit on a baseline 21 plate px below the row's
    # top, which is where the renderer put them.
    yb = 21.0 * scale * ss
    sw = int(round(fs * BAR_BOLD))
    for k, ch in enumerate(text):
        if ch == " ":
            continue
        d.text((k * adv, yb), ch, font=font, fill=255, anchor="ls",
               stroke_width=sw, stroke_fill=255)
    m = m.resize((w, h), Image.LANCZOS).filter(
        ImageFilter.GaussianBlur(BAR_BLUR))
    glow = m.filter(ImageFilter.GaussianBlur(BAR_GLOW))
    a = np.clip(np.asarray(m, dtype=np.float64) / 255.0
                + np.asarray(glow, dtype=np.float64) / 255.0 * BAR_GLOW_A,
                0, 1)[..., None]
    b = np.asarray(base.convert("RGB"), dtype=np.float64)
    col = np.array(ink, dtype=np.float64)[None, None, :]
    return Image.fromarray(np.uint8(np.round(b * (1 - a) + col * a)), "RGB")


def bar_ground(plate, tag, scale, w, h, y0, bx=None):
    """The block's ground: the row's OWN texture, taken from a span of it
    with no type in it and tiled - every other copy mirrored, so the noise
    never repeats on itself and no seam lines up.

    AND THEN LEVELLED TO WHERE IT IS GOING. Billy saw "a faintly darker
    rectangle" around the count: the clean span is at the left of the row
    and the left of the row is a shade darker and a shade more magenta than
    the right of it, so a patch cut from there and dropped at x 1008 showed
    its edges. bx is the block's own x range; the ground is shifted, per
    channel, by the difference between its own level and the level of the
    plate at THAT x, measured in the block's top and bottom margin rows,
    which are the only rows there with no type in them.
    """
    from PIL import Image, ImageOps
    import numpy as np
    x0, x1 = BAR_CLEAN[tag]
    s = lambda v: int(round(v * scale))
    strip = plate.crop((s(x0), s(y0), s(x1), s(y0) + h))
    out = Image.new("RGB", (w, h))
    x, k = 0, 0
    while x < w:
        t = strip if k % 2 == 0 else ImageOps.mirror(strip)
        out.paste(t, (x, 0))
        x += strip.size[0]
        k += 1
    if not bx:
        return out
    # Both regions are text-free, so a plain mean is the level of each.
    nx = BAR_NEAR[tag][bx]
    tgt = np.asarray(plate.crop((s(nx[0]), s(y0), s(nx[1]), s(y0) + h)),
                     dtype=float).mean(axis=(0, 1))
    cur = np.asarray(out, dtype=float).mean(axis=(0, 1))
    a = np.clip(np.asarray(out, dtype=float) + (tgt - cur)[None, None, :],
                0, 255)
    return Image.fromarray(np.uint8(np.round(a)), "RGB")


def bar_text_sheets(pets, man, warn):
    """plates/bar-text-{L,P}.webp: one row of strip a pet, name block beside
    count block, cut from that pet's own plate and repainted.

    ONE FILE PER ORIENTATION, not one per pet: the page moves a background
    position instead of fetching a picture, so twenty-three pets cost the
    bar one download.
    """
    out = {}
    if not man or not pets:
        return out
    try:
        from PIL import Image
        import numpy  # noqa: F401  (bar_block needs it)
    except Exception as exc:
        warn.append("no Pillow/numpy - the bar keeps the plate's baked name "
                    "and count (%s)" % exc)
        return out
    ttf = _unwoff(BAR_FONT, warn)
    if not ttf:
        warn.append("no bar font - the bar keeps the plate's baked text")
        return out
    for tag in ("L", "P"):
        if any(not p["bar"].get(tag) for p in pets):
            warn.append("not every pet has a %s plate - no %s text strip"
                        % (tag, tag))
            continue
        px = man["bar"][tag]["px"]
        nb, cb = BAR_TXT[tag]
        first = Image.open(os.path.join(HERE, pets[0]["bar"][tag]["ink"]))
        scale = first.size[0] / float(px[0])     # plate file px per bar px
        def S(v):
            return int(round(v * scale))
        rw, rh = S(nb[2]) + S(cb[2]), S(nb[3])
        sheet = Image.new("RGB", (rw, rh * len(pets)))
        for i, p in enumerate(pets, 1):
            plate = Image.open(os.path.join(HERE, p["bar"][tag]["ink"])
                               ).convert("RGB")
            name = bar_ground(plate, tag, scale, S(nb[2]), S(nb[3]), nb[1],
                              "name")
            cnt = bar_ground(plate, tag, scale, S(cb[2]), S(cb[3]), cb[1],
                             "count")
            sheet.paste(bar_block(name, bar_name(p, i), BAR_NAME_INK,
                                  scale, ttf), (0, (i - 1) * rh))
            sheet.paste(bar_block(cnt, bar_count(i, len(pets)), BAR_COUNT_INK,
                                  scale, ttf), (S(nb[2]), (i - 1) * rh))
        rel = BAR_SHEET % tag
        sheet.save(os.path.join(HERE, rel), "WEBP", quality=88, method=6)
        out[tag] = {"file": rel, "nw": nb[2], "cw": cb[2], "rows": len(pets),
                    "bytes": os.path.getsize(os.path.join(HERE, rel))}
    return out


def bar_name(p, i):
    """THE NAME AND NOTHING ELSE, cut to the 14 cells the plate drew the
    name block at. Billy, 2026-11-30: "don't put the number next to left
    side since it has it on the right" - the count lives in the right-hand
    block and saying it twice was saying it twice."""
    return re.sub(r"[^A-Za-z0-9 ]", "", p["name"]).upper()[:BAR_NAME_N]


def bar_count(i, n):
    return "%02d / %02d" % (i, n)


def attach_plates(pets, man, warn):
    """Each pet's own bar picture, plain and lit, landscape and portrait.
    The files are the heavy build's: one captured plate per pet state."""
    fb_key, fb = plate_fallback(man, warn) if man else (None, {})
    borrowed = []
    for p in pets:
        p["bar"] = plate_pair(p["key"])
        if not p["bar"]:
            p["bar"] = dict(fb)
            if fb:
                borrowed.append(p["key"])
            else:
                warn.append("no bar plate for %s" % p["key"])
    if borrowed:
        warn.append("%d of %d pets have no plate of their own and wear the "
                    "%s plate (one download, not %d)"
                    % (len(borrowed), len(pets), fb_key, len(borrowed)))


# --------------------------------------------------------------------------- #
# the rooms                                                                   #
# --------------------------------------------------------------------------- #

def read_rooms(warn):
    """THE one loop and its poster, with the loop proof that made them.

    Only ROOM is read. The other five room-*.mp4 and poster-*.webp are left
    where they are and are not opened, not measured and not named anywhere in
    the CSS or the paste.
    """
    path = os.path.join(HERE, ROOM_DIR, "rooms.json")
    man = {}
    if os.path.isfile(path):
        man = json.load(open(path, encoding="utf-8"))
    out = {}
    for k in (ROOM,):
        mp4, pos = "room-%s.mp4" % k, "poster-%s.webp" % k
        if not os.path.isfile(os.path.join(HERE, ROOM_DIR, mp4)):
            warn.append("no loop for the %s room" % k)
            continue
        e = dict(man.get(k) or {})
        e["mp4"] = ROOM_DIR + mp4
        e["poster"] = ROOM_DIR + pos if os.path.isfile(
            os.path.join(HERE, ROOM_DIR, pos)) else None
        e["mp4_bytes"] = os.path.getsize(os.path.join(HERE, ROOM_DIR, mp4))
        if e["poster"]:
            e["poster_bytes"] = os.path.getsize(os.path.join(HERE, e["poster"]))
        if e.get("loop") not in ("OK", "SEAM"):
            warn.append("the %s loop has no ping-pong proof in rooms.json" % k)
        out[k] = e
    return out


def room_order(pets, rooms):
    """The rooms in the DOM, in DOM order. With one room, that is one entry."""
    return [ROOM] if ROOM in rooms else []


# --------------------------------------------------------------------------- #
# the reveal sheets                                                           #
# --------------------------------------------------------------------------- #

def squeeze(path, quality, alpha_q):
    """Re-encode a sheet with a LOSSY ALPHA CHANNEL.

    MEASURED: the quality dial alone saturates - at scale 1, 24 frames, the
    worst of the six is 237 KB at q25 and still 181 KB at q8 - because
    reveal.py's save leaves the alpha channel lossless and half the sheet is
    transparent. alpha_quality is the dial that actually moves it.
    """
    try:
        from PIL import Image
    except Exception:
        return os.path.getsize(path)
    im = Image.open(path).convert("RGBA")
    im.save(path, "WEBP", quality=quality, alpha_quality=alpha_q, method=6)
    return os.path.getsize(path)


def attach_reveal(pets, warn):
    mod = None
    if os.environ.get("BZK_SKIP_RENDER"):
        pass
    elif os.path.isfile(os.path.join(HERE, "reveal.py")):
        bc = sys.dont_write_bytecode
        try:
            sys.dont_write_bytecode = True
            if HERE not in sys.path:
                sys.path.insert(0, HERE)
            import reveal as mod
        except BaseException as exc:
            warn.append("reveal.py did not import (%s: %s)" % (type(exc).__name__, exc))
            mod = None
        finally:
            sys.dont_write_bytecode = bc
    else:
        warn.append("reveal.py is not there")

    rdir = os.path.join(HERE, REVEAL_DIR)
    mp = os.path.join(rdir, "manifest.json")
    man = {}
    if os.path.isfile(mp):
        m = json.load(open(mp, encoding="utf-8"))
        man = dict(m.get("keys", m))
    done = set()
    for p in pets:
        if mod is None or p["key"] in done:
            continue
        done.add(p["key"])
        sheet = os.path.join(rdir, p["key"] + ".webp")
        if os.path.exists(sheet) and os.environ.get("BZK_KEEP_SHEETS"):
            continue
        try:
            # reveal.render() returns the manifest entry and writes no
            # manifest of its own (render_all does, and it ships the heavy
            # build's 64-frame defaults), so the entry is kept here.
            e = mod.render(p["img"], rdir, frames=RV_FRAMES, scale=1,
                           quality=RV_QUALITY, close=False,
                           run=RV_FRAMES / RV_FPS, force=True)
            e["sheet_bytes"] = squeeze(sheet, RV_QUALITY, RV_ALPHA_Q)
            man[p["key"]] = e
        except BaseException as exc:
            warn.append("reveal.render failed for %s (%s)" % (p["key"], exc))
    if man:
        os.makedirs(rdir, exist_ok=True)
        json.dump({"keys": man}, open(mp, "w", encoding="utf-8"), indent=1,
                  sort_keys=True)
    for p in pets:
        p["rev"] = None
        e = man.get(p["key"])
        sheet, closed = p["key"] + ".webp", p["key"] + "-closed.webp"
        have = all(os.path.isfile(os.path.join(rdir, f)) for f in (sheet, closed))
        if not isinstance(e, dict) or not have:
            warn.append("no sheet for %s - it falls back to closed frame + image"
                        % p["key"])
            continue
        cols = int(e.get("cols") or 8)
        frames = int(e.get("frames") or 0)
        rows = int(e.get("rows") or 0) or (frames // cols if cols else 0)
        dur = float(e.get("duration_s") or 0)
        if cols < 1 or rows < 1 or dur <= 0:
            warn.append("manifest entry for %s is incomplete" % p["key"])
            continue
        p["rev"] = {"cols": cols, "rows": rows, "frames": frames or cols * rows,
                    "duration_s": dur,
                    "sheet": REVEAL_DIR + sheet, "closed": REVEAL_DIR + closed,
                    "sheet_bytes": os.path.getsize(os.path.join(rdir, sheet)),
                    "closed_bytes": os.path.getsize(os.path.join(rdir, closed))}


# --------------------------------------------------------------------------- #
# the unfocused pet's pixel preview                                           #
# --------------------------------------------------------------------------- #

def make_pixels(pets, warn):
    """pix/KEY.png: the pet, area-averaged onto a PIX_N grid with a hard
    alpha cut, so it is a block of flat cells and not a small photo. Built
    for every pet in the pets file, two to three KB each, and preloaded
    whole because at that size the six of them are one small request."""
    for p in pets:
        p["pix"] = None
    try:
        from PIL import Image
        import numpy as np
    except Exception as exc:
        warn.append("no Pillow/numpy - unfocused pets keep the closed frame (%s)"
                    % exc)
        return
    out = os.path.join(HERE, PIX_DIR)
    os.makedirs(out, exist_ok=True)
    done = {}
    for p in pets:
        k = p["key"]
        if k in done:
            p["pix"] = done[k]
            continue
        src = os.path.join(HERE, p["rel"])
        if not os.path.isfile(src):
            warn.append("no local copy of %s - no pixel preview" % k)
            done[k] = None
            continue
        a = np.asarray(Image.open(src).convert("RGBA"), dtype=np.float64)
        # PREMULTIPLY BEFORE THE DOWNSAMPLE. A transparent pixel still
        # carries an RGB, usually black, and averaging it in draws a dark
        # rim around every cell on the silhouette's edge.
        al = a[..., 3:4] / 255.0
        pre = np.concatenate([a[..., :3] * al, a[..., 3:4]], axis=2)
        sm = np.asarray(Image.fromarray(np.uint8(np.round(pre)), "RGBA")
                        .resize((PIX_N, PIX_N), Image.BOX), dtype=np.float64)
        aa = sm[..., 3:4] / 255.0
        rgb = np.clip(np.where(aa > 0, sm[..., :3] / np.maximum(aa, 1e-6), 0),
                      0, 255)
        hard = np.where(sm[..., 3:4] >= PIX_CUT, 255.0, 0.0)
        res = np.uint8(np.round(np.concatenate([rgb, hard], axis=2)))
        rel = PIX_DIR + k + ".png"
        Image.fromarray(res, "RGBA").save(os.path.join(out, rel.split("/")[-1]),
                                          "PNG", optimize=True)
        done[k] = rel
    for p in pets:
        p["pix"] = done.get(p["key"])


# --------------------------------------------------------------------------- #
# the sweep band                                                              #
# --------------------------------------------------------------------------- #

def read_fx(warn):
    """fx/manifest.json, as the heavy build wrote it. Only the morph and the
    churn are taken: the lite wall has no grain layer."""
    path = os.path.join(HERE, FX_DIR, "manifest.json")
    if not os.path.isfile(path):
        warn.append("no fx/manifest.json - the rooms change with a cut")
        return None
    man = json.load(open(path, encoding="utf-8"))
    fx = {k: man[k] for k in ("morph", "churn") if k in man}
    if "morph" not in fx:
        warn.append("fx/manifest.json has no morph")
        return None
    need = []
    for b in fx["morph"]["bands"]:
        need += [b["front"]["f"], b["front"]["b"], b["band"]["f"], b["band"]["b"]]
    if fx.get("churn"):
        need.append(fx["churn"]["file"])
    total = 0
    for f in need:
        q = os.path.join(HERE, FX_DIR, f)
        if not os.path.isfile(q):
            warn.append("fx/%s is missing" % f)
            return None
        total += os.path.getsize(q)
    fx["bytes"] = total
    return fx


# --------------------------------------------------------------------------- #
# the name, as ASCII art                                                      #
# --------------------------------------------------------------------------- #

def _name_font(warn):
    """THE FACE THE NAMES ARE SAMPLED FROM, as a TTF Pillow will open.

    NAME_FACE is a system face read at BUILD TIME ONLY: the page never names
    it, never fetches it and does not depend on it, because what ships is the
    characters and not the letters. If it is not on this machine the shipped
    woff2 is unwrapped instead and the names come out in the old blackletter,
    with a warning.
    """
    if os.path.isfile(NAME_FACE):
        return NAME_FACE
    warn.append("%s is not on this machine - the names fall back to the "
                "blackletter in %s" % (NAME_FACE, NAME_FONT))
    return _woff_font(warn)


def _woff_font(warn):
    """UnifrakturCook as a TTF Pillow will open. The repo ships the woff2
    the page itself uses; fontTools unwraps it to a temporary file so no
    second copy of the font is ever committed or uploaded."""
    src = os.path.join(HERE, NAME_FONT)
    if not os.path.isfile(src):
        warn.append("no %s - the names have no ASCII art" % NAME_FONT)
        return None
    try:
        import tempfile
        from fontTools.ttLib import TTFont
        f = TTFont(src)
        f.flavor = None
        tmp = tempfile.NamedTemporaryFile(suffix=".ttf", delete=False)
        tmp.close()
        f.save(tmp.name)
        return tmp.name
    except Exception as exc:
        warn.append("woff2 -> ttf failed (%s: %s) - the names have no ASCII art"
                    % (type(exc).__name__, exc))
        return None


def name_art(text, ttf):
    """(heavy rows, light rows, columns). Two layers of the same grid: the
    dense cells and the edge cells, so the page can put a dimmer colour on
    the edges with a second pseudo-element and no second element."""
    from PIL import Image, ImageDraw, ImageFont
    if NAME_UPPER:
        text = text.upper()
    px = 360
    font = ImageFont.truetype(ttf, px)
    im = Image.new("L", (px * max(1, len(text)) * 2 + 400, px * 3), 0)
    d = ImageDraw.Draw(im)
    # ONE LETTER AT A TIME, so the track between them is this build's and not
    # the face's: at a ten-row cell two letters otherwise share a cell.
    stroke = int(round(px * NAME_STROKE))
    x = 200.0
    for ch in text:
        d.text((x, px), ch, font=font, fill=255, anchor="ls",
               stroke_width=stroke, stroke_fill=255)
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
            # BODY, EDGE, NOTHING. No third tone, no fog.
            hr.append(NAME_BODY if c >= NAME_T_BODY else " ")
            lr.append(NAME_EDGE if NAME_T_EDGE <= c < NAME_T_BODY else " ")
        # THE ROWS ARE PADDED, NEVER TRIMMED. Both layers are centred as a
        # block, so a short row would shift that block and the two layers
        # would stop sitting on top of one another.
        heavy.append("".join(hr))
        light.append("".join(lr))
    return heavy, light, cols


def css_str(rows):
    """One CSS string, rows joined by a newline. \\00000a and not \\A: a
    six-digit escape does not eat the space that starts the next row."""
    out = []
    for r in rows:
        out.append(r.replace("\\", "\\\\").replace('"', '\\"'))
    return "\\00000a".join(out)


def attach_names(pets, warn):
    ttf = _name_font(warn)
    cache = {}
    for p in pets:
        p["art"] = None
        if not ttf:
            continue
        if p["name"] not in cache:
            try:
                cache[p["name"]] = name_art(p["name"], ttf)
            except Exception as exc:
                warn.append("ASCII art failed for %r (%s)" % (p["name"], exc))
                cache[p["name"]] = None
        p["art"] = cache[p["name"]]


# --------------------------------------------------------------------------- #
# the stylesheet                                                              #
# --------------------------------------------------------------------------- #

PIPS = ('%s{content:"";position:absolute;inset:-6px;'
        "background-image:linear-gradient(var(--tint),var(--tint)),"
        "linear-gradient(var(--tint),var(--tint)),"
        "linear-gradient(var(--tint),var(--tint)),"
        "linear-gradient(var(--tint),var(--tint));"
        "background-size:5px 5px;background-repeat:no-repeat;"
        "background-position:left top,right top,left bottom,right bottom}")


def dist(i, f, n):
    """Signed CIRCULAR distance from the focus, so the row wraps the way the
    prev/next links do: at twenty pets, pet 20 stands to the left of pet 1."""
    d = i - f
    if d > n // 2:
        d -= n
    if d < -(n // 2):
        d += n
    return d


def _box(b, px, extra=""):
    """One of the bar's own rectangles, AS A FRACTION OF THE BAR. In pixels
    these only ever lined up at the widths where the plate and the window
    happened to agree; a percentage tracks the drawing at every width."""
    w, h = px
    return ("left:%.4f%%;top:%.4f%%;width:%.4f%%;height:%.4f%%;%s"
            % (100.0 * b[0] / w, 100.0 * b[1] / h,
               100.0 * b[2] / w, 100.0 * b[3] / h, extra))


def _clip(b, px):
    """The lit copy of the WHOLE plate inside one hit rectangle, in
    percentages of that rectangle, so it scales with it."""
    w, h = px
    return ("width:%.4f%%;height:%.4f%%;left:%.4f%%;top:%.4f%%"
            % (100.0 * w / b[2], 100.0 * h / b[3],
               -100.0 * b[0] / b[2], -100.0 * b[1] / b[3]))


def bar_css(a, man, bt=None):
    a(".bzk-bar{position:absolute;left:50%;bottom:var(--bbot);z-index:10;"
      "width:min(calc(var(--bw0) * var(--bs)),calc(100vw - 2 * var(--bpad)));"
      "aspect-ratio:var(--bar);height:auto;transform:translateX(-50%)}")
    # ONE PLATE AT A TIME, AND display:none FOR THE REST. opacity:0 still
    # decodes; display:none does not, and the neighbours' plates are already
    # in the cache because the prefetch element asked for them.
    a(".bzk-bp{position:absolute;inset:0;display:none;"
      "background-size:100% 100%;background-repeat:no-repeat}")
    a(".bzk-hit{position:absolute;inset:0}")
    a(".bzk-hit a{position:absolute;display:block;text-decoration:none;outline:none}")
    a(".bzk-hit a > i{position:absolute;inset:0;display:block;overflow:hidden}")
    # The link's name, and nothing a sighted reader ever meets. It cannot be
    # a title attribute: the host's filter cuts the word in half and leaves
    # the tail showing over the bar.
    a(".bzk-hit a > i::after{content:var(--nm,\"\");position:absolute;left:0;top:0;"
      "font-size:0;color:transparent;white-space:nowrap}")
    a('.bzk-hit a > i::before{content:"";position:absolute;display:block;'
      "background-image:var(--lit);background-size:100% 100%;"
      "background-repeat:no-repeat;opacity:0;transition:opacity .12s linear}")
    a(".bzk-hit a:hover > i::before,.bzk-hit a:active > i::before,"
      ".bzk-hit a:focus-visible > i::before{opacity:1}")
    a(PIPS % ".bzk-hit a:focus-visible::before")
    a(".bzk-nav{display:contents}")
    a(".bzk-nav.bzk-fo{visibility:hidden}")
    if not man:
        return
    # THE PLATE'S TEXT ROW, RE-CUT. Two blocks of the captured plate are a
    # lie on a real pet - the name block and the count block - and both are
    # replaced by a strip of plate pixels that build.py drew: the plate's own
    # ground, the plate's own cell grid, the plate's own softness. One file
    # an orientation holds every pet's strip and the focus moves the
    # background down it. The element is inert: the links underneath it keep
    # the taps.
    if bt:
        a(".bzk-ct{position:absolute;inset:0;pointer-events:none}")
        a('.bzk-ct::before,.bzk-ct::after{content:"";position:absolute;'
          "display:block;background-repeat:no-repeat}")
    for tag in ("L", "P"):
        g = man["bar"][tag]
        px = g["px"]
        rules = ["#my-overlay{--bar:%g / %g;--bw0:%gpx;--bh0:%gpx}"
                 % (px[0], px[1], px[0], px[1])]
        for k, lab in enumerate(g["labels"], 1):
            b = lab["box"]
            rules.append(".bzk-hit .k%d{%s;--nm:\"%s\"}"
                         % (k, _box(b, px), lab["t"].replace('"', "")))
            rules.append(".bzk-hit .k%d > i::before{%s}" % (k, _clip(b, px)))
        for c in g["index"]:
            b = c["box"]
            rules.append(".bzk-hit .x%d{%s;--nm:\"%d\"}"
                         % (c["i"] + 1, _box(b, px), c["i"] + 1))
            rules.append(".bzk-hit .x%d > i::before{%s}" % (c["i"] + 1, _clip(b, px)))
        for cls, b, nm in (("bzk-pv", g["prev"], "Previous"),
                           ("bzk-nx", g["next"], "Next")):
            if not b:
                continue
            rules.append(".bzk-hit .%s{%s;--nm:\"%s\"}" % (cls, _box(b, px), nm))
            rules.append(".bzk-hit .%s > i::before{%s}" % (cls, _clip(b, px)))
        # the two re-cut blocks: one strip, moved by --cty
        e = (bt or {}).get(tag)
        if e:
            nb, cb = BAR_TXT[tag]
            full = float(e["nw"] + e["cw"])
            for pseudo, box, posx in (("before", nb, "0%"),
                                      ("after", cb, "100%")):
                extra = ("background-image:url(%s);background-size:%.4f%% %d%%;"
                         "background-position:%s var(--cty,0%%)"
                         % (e["file"], 100.0 * full / box[2],
                            100 * e["rows"], posx))
                rules.append(".bzk-ct::%s{%s}"
                             % (pseudo, _box(box, px, extra)))
        if tag == "L":
            for r in rules:
                a(r)
        else:
            # NO 44 PX FINGER STRIP. The portrait plate stacks its rows 26
            # plate pixels apart - about 22 on a 375 screen - so a 44 px
            # strip spanned two rows and the row drawn later took the tap.
            # Each target is exactly the word the renderer drew.
            a("@media (max-width:620px){" + "".join(rules) + "}")


def _mn(fx):
    return int(((fx or {}).get("morph") or {}).get("frames") or 1)


def _mdur(fx):
    return float(((fx or {}).get("morph") or {}).get("dur_s") or 0.4)


def build_css(pets, man, rooms, order, fx=None, bt=None):
    L = []
    a = L.append
    n = len(pets)

    for w, f in ((400, "ibm-plex-mono-latin-400-normal"),
                 (500, "ibm-plex-mono-latin-500-normal")):
        a('@font-face{font-family:"BZKMono";font-weight:%d;font-style:normal;'
          'font-display:swap;src:url("fonts/%s.woff2") format("woff2")}' % (w, f))
    a('@font-face{font-family:"BZKBlack";font-weight:700;font-style:normal;'
      'font-display:swap;src:url("fonts/unifrakturcook-latin-700-normal.woff2") '
      'format("woff2")}')

    a("#my-overlay{--ink:%s;--text:%s;--dim:%s;--line:%s;--tint:%s;--accent:%s;"
      "--mono:\"BZKMono\",ui-monospace,monospace;--black:\"BZKBlack\",serif;"
      "--focus:%dpx;--sz:%dpx;--fs:%.3f;--gap:%dpx;--step:%dpx;--near:%.3f;"
      "--cy:44%%;--nmz:1;"
      "--mn:%d;--mdur:%gs;--msz:100%% calc(%d * 100%%);"
      "--slide:%s;--fade:%s;--boot:%s;--bbot:26px;--bpad:16px;--bs:.78;"
      "position:fixed;top:0;left:0;width:100vw;height:100vh;"
      "z-index:999999999;background:var(--ink);overflow:hidden;"
      "font-family:var(--mono);color:var(--text);"
      "-webkit-font-smoothing:antialiased}"
      % (INK, TEXT, DIM, LINE, TINT, ACCENT, FOCUS, ART, FSCALE, GAP, STEP,
         NEAR, _mn(fx), _mdur(fx), _mn(fx),
         SLIDE, FADE, BOOT))
    a("#my-overlay *{box-sizing:border-box;margin:0;padding:0;border:0}")
    # the LOADING gate the inline style put up, taken down from here
    a("#bzk-boot{z-index:60;animation:bzk-off .3s linear var(--boot) forwards}")
    a("@keyframes bzk-off{to{opacity:0;visibility:hidden}}")
    a(".bzk-stage{position:absolute;inset:0}")
    a(".bzk-pa{position:absolute;width:0;height:0}")

    # ---- the wall: six loops, one per kind ---------------------------------
    # THE WALL CARRIES THE FIRST ROOM'S POSTER. There is then no instant at
    # any point in the page's life where the bottom of the stack is black.
    first_poster = (rooms[order[0]] or {}).get("poster") if order else None
    a(".bzk-wall{position:absolute;inset:0;z-index:0;"
      "background:%scenter center / cover no-repeat var(--ink)}"
      % ("url(%s) " % first_poster if first_poster else ""))
    # ======================================================================= #
    # REPLACEABLE SECTION: WHICH ROOM IS ON SCREEN                            #
    # NO display, AND NO allow-discrete. In a real browser the outgoing room
    # vanished at once and the sweep uncovered BLACK - Billy, 2026-11-26.
    # The hold is a plain transition that every browser has had for fifteen
    # years: the INACTIVE state delays opacity and visibility by the whole
    # sweep at zero duration, so a room that was the current one stays fully
    # opaque underneath until the sweep is over and then snaps off, and a
    # room that was already hidden never changes value and so never
    # transitions. The ACTIVE state has transition:none, so the incoming
    # room is simply there, at full opacity, with the clip hiding it.
    # EVERY ROOM KEEPS ITS POSTER AS A CSS BACKGROUND, so the worst thing
    # that can happen to the outgoing room is that it falls back to a still.
    # ======================================================================= #
    a(".bzk-rm{position:absolute;inset:0;opacity:0;visibility:hidden;"
      "z-index:1;background-position:center center;background-size:cover;"
      "background-repeat:no-repeat;background-color:var(--ink);"
      "transition:opacity 0s linear var(--mdur),"
      "visibility 0s linear var(--mdur)}")
    # THE ID IS LOAD-BEARING. The inline gate in the paste is
    # `.bzk-wall>div>video{display:none}` at (0,1,2) and it beats a plain
    # `.bzk-rm > video` at (0,1,1) whatever the source order, so every
    # room was its poster and no video was ever on screen. MEASURED and
    # fixed, 2026-11-25. #my-overlay puts this at (1,1,1).
    # The hidden room's VIDEO is display:none, which is the only thing that
    # stops it decoding; the room itself keeps its poster, so an outgoing
    # room whose video goes early is a still picture and never a hole. The
    # delayed discrete transition keeps the video running through the sweep
    # where the browser supports it and falls back to that still where it
    # does not.
    a("#my-overlay .bzk-rm > video{position:absolute;inset:0;display:none;"
      "width:100%;height:100%;object-fit:cover;object-position:center center;"
      "image-rendering:auto;"
      "transition:display 0s linear var(--mdur);"
      "transition-behavior:allow-discrete}")
    for k in order:
        e = rooms[k]
        if e.get("poster"):
            a(".bzk-rm.m-%s{background-image:url(%s)}" % (k, e["poster"]))

    # ======================================================================= #
    # REPLACEABLE SECTION: THE MORPH BETWEEN ROOMS                            #
    # Billy, 2026-11-26: "what happened to the original one, it was great".   #
    # This IS the original: the heavy build's morph, mask sheets and all,     #
    # moved onto a page that has one layer per room instead of one wall.      #
    #                                                                         #
    #   * THE SHEET IS STRETCHED ONE FRAME TO A WINDOWFUL. mask-size is       #
    #     100% x (frames * 100%), so a mask-position percentage is measured   #
    #     against -(frames - 1) windowfuls: 0% is the first frame, 100% the   #
    #     last, and steps(frames,jump-none) lands on every one between.       #
    #   * A MASK CELL IS THE WINDOW OVER THE SHEET'S COLUMNS, so the sheet    #
    #     comes in four sizes and a media query picks the one whose cell      #
    #     lands nearest 7 x 13.                                               #
    #   * --mf AND --mrun ARE SET ONLY BY .da AND .db. With no hash, and      #
    #     from the index strip's plain #pN, they are undefined: mask-image    #
    #     falls back to none and the room is simply whole. That is what       #
    #     keeps the morph off the first paint and off the screen at rest.     #
    #   * --mk IS PER ROOM KIND, not per pet. An animation restarts when its  #
    #     name changes, so every change of room replays the morph and two     #
    #     pets in the same room replay nothing.                               #
    # ======================================================================= #
    # ONE ROOM MEANS NO MORPH, AND NOTHING OF THE MORPH ON THE WIRE. The code
    # below is the heavy build's own and is kept whole, but with a single room
    # there is no room to morph to: --mrun would still go from undefined to a
    # name on the first #pNa, which would run the sweep over a room that is
    # not changing, and the four mask sheets per breakpoint plus the churn
    # sheet would all be fetched for it. So it is emitted only when more than
    # one room ships, and with one room no fx/ file is named in the CSS or the
    # paste, no .bzk-cb element exists, and --mk/--ck/--gk are never set.
    m = (fx or {}).get("morph") if len(order) > 1 else None
    if m:
        nf = int(m["frames"])
        for k in KINDS:
            a("@keyframes bzk-m-%s{"
              "from{-webkit-mask-position:0 0%%;mask-position:0 0%%}"
              "to{-webkit-mask-position:0 100%%;mask-position:0 100%%}}" % k)
            a("@keyframes bzk-c-%s{0%%,92%%{opacity:.34}100%%{opacity:0}}" % k)
        for b in m["bands"]:
            q = []
            if b.get("min"):
                q.append("(min-width:%dpx)" % b["min"])
            if b.get("max"):
                q.append("(max-width:%dpx)" % b["max"])
            pre = ("@media " + " and ".join(q) + "{") if q else ""
            post = "}" if q else ""
            r = []
            for d, tag in (("a", "f"), ("b", "b")):
                r.append(".bzk-pa.d%s:target ~ .bzk-stage{--mrun:var(--mk);"
                         "--crun:var(--ck);--grun:var(--gk);"
                         "--mf:url(%s%s);--mb:url(%s%s)}"
                         % (d, FX_DIR, b["front"][tag], FX_DIR, b["band"][tag]))
            a(pre + "".join(r) + post)
        # image-rendering is INHERITED and the mask is scaled by it, so the
        # hard cell edge is bought here and given back on the video, which
        # is the only thing under it that must stay smooth.
        a(".bzk-pa.da:target ~ .bzk-stage .bzk-rm,"
          ".bzk-pa.db:target ~ .bzk-stage .bzk-rm{image-rendering:pixelated}")
        # ---- the crossing cells' own lettering ---------------------------
        # The band sheet masks a layer of churning characters that rides the
        # front. Two masks on two elements, not one composite, because they
        # step at different rates: the band at the morph's 24 frames over
        # 1.4 s, the lettering on the renderer's own .085 s tick, jumped by
        # WHOLE CELLS so every cell is handed a different character and
        # nothing slides.
        c = (fx or {}).get("churn")
        if c:
            a(".bzk-cb{position:absolute;inset:0;z-index:3;"
              "pointer-events:none;opacity:0;image-rendering:pixelated;"
              "overflow:hidden;"
              "-webkit-mask-repeat:no-repeat;mask-repeat:no-repeat;"
              "-webkit-mask-size:var(--msz);mask-size:var(--msz);"
              "-webkit-mask-image:var(--mb);mask-image:var(--mb);"
              "-webkit-mask-position:0 0;mask-position:0 0}")
            a(".bzk-pa.da:target ~ .bzk-stage .bzk-cb,"
              ".bzk-pa.db:target ~ .bzk-stage .bzk-cb"
              "{opacity:.34;animation:var(--mrun,none) var(--mdur) "
              "steps(%d,jump-none) both,var(--crun,none) var(--mdur) "
              "linear both}" % nf)
            cw2, ch2 = c["px"]
            turn = float(c["ticks"]) * float(c["tick_s"])
            a(".bzk-cg{position:absolute;inset:-%dpx;display:block;"
              "background:var(--tint);image-rendering:auto;"
              "-webkit-mask-image:url(%s%s);mask-image:url(%s%s);"
              "-webkit-mask-size:%dpx %dpx;mask-size:%dpx %dpx;"
              "-webkit-mask-repeat:repeat;mask-repeat:repeat;"
              "will-change:transform;animation-name:var(--grun,none);"
              "animation-duration:%gs;animation-timing-function:steps(1,end);"
              "animation-iteration-count:%d;animation-fill-mode:both}"
              % (max(cw2, ch2), FX_DIR, c["file"], FX_DIR, c["file"],
                 cw2, ch2, cw2, ch2, turn, CHURN_ITER))
            # ONE COPY OF THE JUMPS PER ROOM, so the churn restarts with the
            # morph and then STOPS. An infinite transform animation on a
            # layer nobody can see is exactly the kind of cost this build
            # exists to avoid.
            j = c["jumps"]
            frames = "".join("%.4g%%{transform:translate3d(%dpx,%dpx,0)}"
                             % (100.0 * i / len(j), -o[0], -o[1])
                             for i, o in enumerate(j))
            for k in KINDS:
                a("@keyframes bzk-g-%s{%s}" % (k, frames))
    # ==================== end REPLACEABLE: THE MORPH ======================= #

    # THE OPACITY FADE IS NOW REDUCED-MOTION ONLY. Under the sweep the
    # incoming room must be at full opacity the instant it is displayed -
    # the clip is what hides it - and the outgoing must hold opacity 1 for
    # the whole 0.9 s, which is the delay on the transition above. A
    # @starting-style here would fade the incoming in through the band, so
    # the whole set of them is emitted inside the reduced-motion query.
    nfr = _mn(fx)

    def roomrule(sel, kind):
        # THE INCOMING ROOM WEARS THE FRONT SHEET. --mf and --mrun come from
        # the .da/.db rules only, so with no hash and from a plain #pN both
        # are undefined: mask-image falls back to none, animation-name to
        # none, and the room is simply whole. --mk is per room kind, so the
        # animation-name changes on a change of room and on nothing else.
        a("%s .bzk-rm.m-%s{opacity:1;visibility:visible;z-index:2;"
          "transition:none;"
          "-webkit-mask-image:var(--mf);mask-image:var(--mf);"
          "-webkit-mask-size:var(--msz);mask-size:var(--msz);"
          "-webkit-mask-repeat:no-repeat;mask-repeat:no-repeat;"
          "-webkit-mask-position:0 0;mask-position:0 0;"
          "animation-name:var(--mrun,none);animation-duration:var(--mdur);"
          "animation-timing-function:steps(%d,jump-none);"
          "animation-fill-mode:both}" % (sel, kind, nfr))
        # #my-overlay, because the base video rule carries that id and no
        # number of classes outranks it.
        a("#my-overlay %s .bzk-rm.m-%s > video{display:block;transition:none}"
          % (sel, kind))

    roomrule(".bzk-stage", ROOM)
    a(".bzk-pa:target ~ .bzk-stage .bzk-rm{opacity:0;visibility:hidden;"
      "z-index:1;transition:opacity 0s linear var(--swp),"
      "visibility 0s linear var(--swp)}")
    a("#my-overlay .bzk-pa:target ~ .bzk-stage .bzk-rm > video{display:none;"
      "transition:display 0s linear var(--swp);"
      "transition-behavior:allow-discrete}")
    # THE ROOM IS THE SAME ROOM IN EVERY FOCUS STATE. The hide rule above
    # drops every .bzk-rm the moment any .bzk-pa is targeted, so each focus
    # state still has to name the room it keeps - one rule, not one per pet,
    # because with a single room every pet's rule was the same text.
    roomrule(".bzk-pa:target ~ .bzk-stage", ROOM)

    # ---- the row ----------------------------------------------------------
    a(".bzk-row{position:absolute;left:50%;top:var(--cy);width:0;height:0;"
      "z-index:5}")
    # EVERYTHING HERE MOVES ON transform AND opacity. The heavy build
    # animated left/top/width/height on every pet, every move; this one
    # never changes a box, so a move is a compositor job.
    a(".bzk-pet{position:absolute;left:calc(var(--sz) / -2);"
      "top:calc(var(--sz) / -2);width:var(--sz);height:var(--sz);display:none;"
      "transform:translateX(var(--x,0px)) scale(var(--s,1));"
      "opacity:var(--o,1);will-change:transform;"
      "transition:transform var(--slide) cubic-bezier(.3,.7,.2,1),"
      "opacity var(--slide) linear}")
    a(".bzk-pet > u,.bzk-pet > span,.bzk-pet > img{position:absolute;"
      "top:0;left:0;width:var(--sz);height:var(--sz);display:block}")
    a(".bzk-closed{z-index:2;background-size:100% 100%;"
      "background-repeat:no-repeat;image-rendering:pixelated}")
    # ======================================================================= #
    # REPLACEABLE SECTION: THE UNFOCUSED PET'S PIXEL PREVIEW                  #
    # Billy: "the non selected pet should be a pixel preview". pix/KEY.png is
    # a PIX_N-cell block of the pet, drawn on a pseudo-element of the closed
    # frame so the paste gains no element and loses no character. The
    # focused pet sets --pixd:none in its focus rule, which is a variable it
    # already sets, so there is not one extra rule per state either. The
    # layer sits inside .bzk-closed and therefore wears the room's tint
    # filter with it.
    # ======================================================================= #
    # AND THE BLOCK IS NOT QUITE OPAQUE. Billy, 2026-11-30: "tragedy has
    # extra pixels drawn on it compared to the other previews. I like these
    # ... can we put them on the rest". Those extra pixels are the ASCII
    # closed frame, which every pet already carries on .bzk-closed and which
    # the pixel block was covering. At PIX_FADE the block still reads as a
    # block and the characters read through it, so every unfocused pet wears
    # both, in the room's tint, at the neighbour's scale - and it costs not
    # one byte more, because the closed frame was already behind it.
    a('.bzk-closed::before{content:"";position:absolute;inset:0;'
      "display:var(--pixd,block);background-image:var(--pix,none);"
      "background-size:100% 100%;background-repeat:no-repeat;"
      "opacity:" + ("%g" % PIX_FADE) + ";image-rendering:pixelated}")
    # ============= end REPLACEABLE: THE UNFOCUSED PET'S PIXEL ============== #
    # the reveal: two nested transform steppers, rows outside, columns in
    a(".bzk-win{z-index:3;overflow:hidden;display:none}")
    a(".bzk-sr{position:absolute;top:0;left:0;width:var(--sz);"
      "height:calc(var(--sz) * var(--rr,1));"
      "animation-name:var(--rvy,none);animation-fill-mode:forwards;"
      "animation-delay:var(--rvd,0s)}")
    a(".bzk-sh{position:absolute;top:0;left:0;"
      "width:calc(var(--sz) * var(--rc,1));"
      "height:calc(var(--sz) * var(--rr,1));"
      "background-size:100% 100%;background-repeat:no-repeat;"
      "animation-name:var(--rvx,none);animation-fill-mode:forwards;"
      "animation-delay:var(--rvd,0s)}")
    a("@keyframes bzk-rvx{from{transform:translateX(0)}"
      "to{transform:translateX(var(--rxe))}}")
    a("@keyframes bzk-rvy{from{transform:translateY(0)}"
      "to{transform:translateY(var(--rye))}}")
    # the site's own PNG takes over when the reveal finishes
    # THE REAL IMAGE IS OFF UNTIL THE PET IS FOCUSED. An unfocused pet is
    # its pixel block; the handoff below fades the site's own PNG in when
    # the reveal finishes.
    # A BROKEN IMAGE MUST NOT SPEAK. Billy, 2026-11-30: "why does the name
    # print over the pet?" - the preview was pointing at a local copy that
    # the staged tree does not carry, the fetch failed and the browser drew
    # the alt text over the reveal. The alt stays, because a screen reader
    # needs it, but it is given no size and no colour, so a failed fetch on
    # the live page leaves the pixel block and nothing else.
    a(".bzk-img{z-index:4;opacity:0;color:transparent;font-size:0;"
      "line-height:0;overflow:hidden;animation-name:var(--hon,none);"
      "animation-duration:.15s;animation-timing-function:linear;"
      "animation-delay:calc(var(--rvd,0s) + var(--T,0s));"
      "animation-fill-mode:forwards}")
    # THE FOCUSED PET'S PICTURE IS ITS PET PAGE. Billy: "clicking on the
    # current pet's image should open the pet page". It is one more link in
    # the same stack as the two step links, a step above them, and it is
    # display:none until its own pet is the focused one - so a neighbour
    # still takes a click the way it always did, and the focused pet's
    # picture, which until now swallowed clicks into a step, opens the page.
    a(".bzk-pet a.bzk-pp{display:none;z-index:7}")  # beats .bzk-pet a
    # ANY FOCUS STATE SWITCHES OFF THE DEFAULT (PET 1) LINK; the per-state
    # rule (.bzk-pa.fN:target, one class more) switches the right one back on.
    a(".bzk-pa:target ~ .bzk-stage .bzk-pet a.bzk-pp{display:none}")
    a("@keyframes bzk-hand{from{opacity:0}to{opacity:1}}")
    a(".bzk-pet a{position:absolute;top:0;left:0;width:var(--sz);"
      "height:var(--sz);z-index:6;display:block;cursor:pointer}")
    a(PIPS % ".bzk-pet a:focus-visible::after")

    # ======================================================================= #
    # REPLACEABLE SECTION: AN UNFOCUSED PET'S COLOUR                          #
    # Billy: "the non focused pets ... desaturated as well in the color of    #
    # the current environment treatment". The pet's own layer is taken to     #
    # grey and put back into ONE colour by a filter chain, and the colour is  #
    # the ROOM's - --trot and --tsat come from whichever pet is focused, so a #
    # neighbour wears the wall it is standing on and not its own. The chain   #
    # never animates and is never on anything bigger than a 200 px pet.       #
    # ======================================================================= #
    a(".bzk-pet{--tf:grayscale(1) sepia(1) saturate(var(--tsat,1)) "
      "hue-rotate(calc(var(--trot,0) * 1deg)) brightness(.82) contrast(.88);"
      "--flt:var(--tf)}")
    a(".bzk-pet > img,.bzk-pet > u{filter:var(--flt)}")
    # ============ end REPLACEABLE: AN UNFOCUSED PET'S COLOUR =============== #

    # ======================================================================= #
    # REPLACEABLE SECTION: THE NAME                                           #
    # Billy: "the name of the pet should be an ascii style thing ... the      #
    # gothic font in a more built ascii style made out of & and such".        #
    # The art is rasterised at build time from UnifrakturCook 700 and lives   #
    # HERE, as content:"..." on two pseudo-elements of an EMPTY span: the     #
    # dense cells in --text, the edge cells in a dimmer tone behind them.     #
    # The paste therefore carries no letters at all, and the plain name       #
    # stays on the pet's img alt for a screen reader.                         #
    # --nmk is ONE coefficient for the whole list: the widest name's         #
    # cols * .6em * font-size is NAME_WIDE of the viewport, and every other   #
    # name wears the same cell. The 1.45vh term keeps a wide, short window    #
    # (1280x720, 1920x720) from pushing the block onto the bar.               #
    # ======================================================================= #
    a(".bzk-names{position:absolute;left:0;right:0;"
      "top:calc(var(--cy) + var(--focus) / 2 + 12px);height:0;z-index:9}")
    a(".bzk-nm{position:absolute;left:0;right:0;top:0;height:0}")
    a(".bzk-nm::before,.bzk-nm::after{position:absolute;left:50%;top:0;"
      "transform:translateX(-50%);white-space:pre;text-align:left;"
      "font-family:var(--mono);font-weight:500;line-height:1;letter-spacing:0;"
      "font-size:min(calc(var(--nmk,1) * var(--nmz,1) * 1vw),1.45vh,"
      + ("%dpx);" % NAME_CAP) +
      # THE WORD HAS TO WIN AGAINST A MOVING GARDEN. Four hard black offsets
      # cut the letter out of whatever is behind it, and the two soft halos
      # under them are the subtle dark backing - no box, no rectangle.
      "text-shadow:1px 1px 0 #000,-1px 1px 0 #000,1px -1px 0 #000,"
      "-1px -1px 0 #000,0 0 5px rgba(0,0,0,1),0 0 13px rgba(0,0,0,.96),"
      "0 0 22px rgba(0,0,0,.8);"
      "animation-name:var(--run,none);animation-duration:.4s;"
      "animation-timing-function:linear;animation-fill-mode:both}")
    # BRIGHT, not dim: the body is near-white, the fringe is the body stepped
    # back one tone, and nothing on the name is the old grey.
    # ONE CELL SIZE FOR EVERY NAME. Billy, 2026-11-30: "can you make the
    # character sizes consistent please?" --nmk used to be per name, so the
    # vw term fitted EACH name to NAME_WIDE of the window and GUTS came out
    # at 15 px while OPPENHEIMER came out at 12. It is now one number for the
    # whole list, taken from the WIDEST name: the longest name is what spans
    # NAME_WIDE, every shorter name is simply a narrower block of the same
    # characters, and the cap, the line-height and the tracking are shared.
    mx = max([(p.get("art") or (None, None, 0))[2] for p in pets] + [1])
    a("#my-overlay{--nmk:%.4f}" % (NAME_WIDE * 100.0 / (mx * NAME_AR)))
    a(".bzk-nm::before{z-index:2;color:%s}" % NAME_INK)
    a(".bzk-nm::after{z-index:1;color:%s}" % NAME_FRINGE)
    a("@keyframes bzk-type{from{opacity:0}to{opacity:1}}")
    for i, p in enumerate(pets, 1):
        art = p.get("art")
        if not art or not art[2]:
            continue
        heavy, light, cols = art
        a('.bzk-nm.n%d::before{content:"%s"}' % (i, css_str(heavy)))
        a('.bzk-nm.n%d::after{content:"%s"}' % (i, css_str(light)))
    # ========================= end REPLACEABLE: THE NAME =================== #

    bar_css(a, man, bt)

    # ---- the prefetch element --------------------------------------------- #
    # A 1 px element whose background is the NEIGHBOURS' sheet, bar plates
    # and room poster. It has a box, so the browser fetches them; by the
    # time the move happens they are in the cache, which is why no move
    # fetches more than one file and the bar never flashes.
    a(".bzk-pf{position:absolute;left:0;top:0;width:1px;height:1px;"
      "opacity:0;z-index:0;pointer-events:none;background-repeat:no-repeat;"
      "background-size:1px 1px}")
    # EVERY PIXEL PREVIEW AT ONCE, on the same element's pseudo. They are a
    # couple of KB each and a pet walks into the window with no state of its
    # own to prefetch from, so the whole set is asked for on the first paint
    # and a pet never slides in as an empty box.
    pixu = []
    for p in pets:
        if p.get("pix") and p["pix"] not in pixu:
            pixu.append(p["pix"])
    if pixu:
        a('.bzk-pf::before{content:"";position:absolute;inset:0;'
          "background-repeat:no-repeat;background-size:1px 1px;"
          "background-image:%s}" % ",".join("url(%s)" % u for u in pixu))

    # ---- per-pet wiring ---------------------------------------------------- #
    for i, p in enumerate(pets, 1):
        sel = ".bzk-pet:nth-child(%d)" % i
        if p.get("pix"):
            a("%s{--pix:url(%s)}" % (sel, p["pix"]))
        r = p.get("rev")
        if r:
            a("%s > u{background-image:url(%s)}" % (sel, r["closed"]))
            a("%s .bzk-sh{background-image:url(%s)}" % (sel, r["sheet"]))
            a("%s{--rc:%d;--rr:%d;--T:%.3fs;"
              "--rxe:calc(var(--sz) * %d * -1);--rye:calc(var(--sz) * %d * -1)}"
              % (sel, r["cols"], r["rows"], r["duration_s"],
                 r["cols"] - 1, r["rows"] - 1))
            a("%s .bzk-sh{animation-duration:calc(var(--T) / %d);"
              "animation-timing-function:steps(%d,jump-none);"
              "animation-iteration-count:%d}"
              % (sel, r["rows"], r["cols"], r["rows"]))
            a("%s .bzk-sr{animation-duration:var(--T);"
              "animation-timing-function:steps(%d,jump-none);"
              "animation-iteration-count:1}" % (sel, r["rows"]))
        else:
            # no sheet: the pet simply appears - closed frame, then the image
            a("%s{--T:0s}" % sel)
        if p["bar"].get("L"):
            a(".bzk-bp.n%d{background-image:url(%s)}" % (i, p["bar"]["L"]["ink"]))
        if p["bar"].get("P"):
            a("@media (max-width:620px){.bzk-bp.n%d{background-image:url(%s)}}"
              % (i, p["bar"]["P"]["ink"]))

    # the focused pet's lit plate, for the hover copy
    if pets[0]["bar"].get("L"):
        a(".bzk-stage{--lit:url(%s)}" % pets[0]["bar"]["L"]["lit"])
    for i, p in enumerate(pets, 1):
        if p["bar"].get("L"):
            a(".bzk-pa.f%d:target ~ .bzk-stage{--lit:url(%s)}"
              % (i, p["bar"]["L"]["lit"]))
        if p["bar"].get("P"):
            a("@media (max-width:620px){.bzk-pa.f%d:target ~ .bzk-stage"
              "{--lit:url(%s)}}" % (i, p["bar"]["P"]["lit"]))
    if pets[0]["bar"].get("P"):
        a("@media (max-width:620px){.bzk-stage{--lit:url(%s)}}"
          % pets[0]["bar"]["P"]["lit"])

    # WHICH STRIP THE BAR WEARS, PER FOCUS. One number a pet: the row of the
    # text sheet that carries this pet's name block and its count block. The
    # words themselves are pixels now and were drawn at build time.
    if bt and n > 1:
        a(".bzk-stage{--cty:0%}")
        for i in range(2, n + 1):
            a(".bzk-pa.f%d:target ~ .bzk-stage{--cty:%.4f%%}"
              % (i, 100.0 * (i - 1) / (n - 1)))

    # ---- the state machine ------------------------------------------------- #
    # THREE ANCHORS PER PET. #pN is pet N with no direction (the index strip,
    # and any link from outside); #pNa is pet N arrived at moving forward and
    # #pNb moving backward. All three say "pet N focused" through fN.
    def focusrules(sel, f):
        """Everything that is true while pet f is the focused pet."""
        # THE WINDOW IS CLAMPED TO HALF THE ROW. At six pets an unclamped
        # window of three puts the pet three places forward and the pet
        # three places back on the SAME pet, and the row comes out two
        # left of centre and three right. floor((n-1)/2) is the widest
        # window in which every pet has one place of its own.
        w = min(WINDOW, (n - 1) // 2)
        for i in range(1, n + 1):
            d = dist(i, f, n)
            if abs(d) > w:
                continue
            if d == 0:
                # THE CENTRE GROWS WITH transform AND NOTHING ELSE. --fs is
                # per breakpoint, the box stays ART px, and the move is
                # still one compositor job.
                a("%s .bzk-pet:nth-child(%d){display:block;--x:0px;"
                  "--s:var(--fs)}" % (sel, i))
                continue
            # AND THE NEIGHBOURS READ --gap/--step/--near. They used to be
            # baked in as pixels here, which is why every breakpoint below
            # set three variables that nothing ever looked at.
            a("%s .bzk-pet:nth-child(%d){display:block;--x:calc(var(--gap) "
              "* %d + var(--step) * %d);--s:var(--near)}"
              % (sel, i, 1 if d > 0 else -1,
                 (1 if d > 0 else -1) * (abs(d) - 1)))
        a("%s .bzk-pet:nth-child(%d){--flt:none;--pixd:none;--hon:bzk-hand;"
          "--rvx:bzk-rvx;--rvy:bzk-rvy}" % (sel, f))
        a("%s .bzk-pet:nth-child(%d) > img{opacity:0}" % (sel, f))
        a("%s .bzk-pet:nth-child(%d) .bzk-win{display:block}" % (sel, f))
        # ONLY THE FOCUSED PET'S PICTURE IS A LINK TO ITS PAGE.
        a("%s .bzk-pet:nth-child(%d) .bzk-pp{display:block}" % (sel, f))
        a("%s .n%d{visibility:visible;--run:bzk-type}" % (sel, f))
        a("%s .bzk-bp.n%d{display:block}" % (sel, f))
        # THE TINT IS THE ROOM'S, AND THE ROOM IS THE SAME ROOM. An
        # unfocused pet wears the wall it is standing on, and every pet
        # stands on this one wall, so every focus state hands out the same
        # two numbers - ROOM's, never the pet's own kind.
        trot, tsat = tint(ROOM)
        if len(order) > 1:
            # --mk IS THE ROOM, NOT THE PET. Two pets in the same room name
            # the same animation, the band is never reconstructed, and the
            # move passes with no sweep at all. With one room nothing is
            # named at all: see the morph section.
            kk = ROOM
            a("%s{--trot:%s;--tsat:%s;--mk:bzk-m-%s;--ck:bzk-c-%s;"
              "--gk:bzk-g-%s}" % (sel, trot, tsat, kk, kk, kk))
        else:
            a("%s{--trot:%s;--tsat:%s}" % (sel, trot, tsat))
        # the prefetch list for this state: both neighbours' sheets, bar
        # plates and room poster
        pv, nx = ((f - 2) % n) + 1, (f % n) + 1
        urls = []
        for q in (pets[pv - 1], pets[nx - 1]):
            if q.get("rev"):
                urls.append(q["rev"]["sheet"])
            for tag in ("L",):
                if q["bar"].get(tag):
                    urls.append(q["bar"][tag]["ink"])
                    urls.append(q["bar"][tag]["lit"])
            # NO ROOM POSTER IN THE PREFETCH WHEN THERE IS ONE ROOM. The
            # wall already carries it as its own background, so the next
            # pet's room is a file the browser has had since the first
            # paint and prefetching it is a line of CSS that buys nothing.
            if len(order) > 1:
                e = rooms.get(ROOM) or {}
                if e.get("poster"):
                    urls.append(e["poster"])
        seenu, keep = set(), []
        for u in urls:
            if u not in seenu:
                seenu.add(u); keep.append(u)
        if keep:
            a("%s .bzk-pf{background-image:%s}"
              % (sel, ",".join("url(%s)" % u for u in keep)))

    a(".bzk-fo{visibility:hidden;--run:none}")
    focusrules(".bzk-stage", 1)
    # EVERY VARIABLE THE DEFAULT STATE SETS IS PUT BACK HERE, --pixd
    # INCLUDED. It was the one that was not, and it is why Tragedy - pet
    # one, whose focus rules are also the no-target default - kept
    # --pixd:none while another pet was focused and showed its ASCII
    # closed frame where every other neighbour showed a pixel block.
    # Billy liked that texture, so it is now on all of them by the rule
    # below and not by this omission.
    a(".bzk-pa:target ~ .bzk-stage .bzk-pet{display:none;--flt:var(--tf);"
      "--pixd:block;--hon:none;--rvx:none;--rvy:none}")
    a(".bzk-pa:target ~ .bzk-stage .bzk-win{display:none}")
    a(".bzk-pa:target ~ .bzk-stage .bzk-fo{visibility:hidden;--run:none}")
    a(".bzk-pa:target ~ .bzk-stage .bzk-bp{display:none}")
    a(".bzk-pa:target ~ .bzk-stage .bzk-pf{background-image:none}")
    for f in range(1, n + 1):
        focusrules(".bzk-pa.f%d:target ~ .bzk-stage" % f, f)
    # the reveal only waits for the boot screen on the very first paint
    a(".bzk-stage .bzk-pet{--rvd:var(--boot)}")
    a(".bzk-pa:target ~ .bzk-stage .bzk-pet{--rvd:0s}")

    # ---- the phone -------------------------------------------------------- #
    # The focused pet stays 200 px: the art is 200 px and must not be
    # resampled, so the row loses the gap instead and the neighbours barely
    # peek in from the edges. The loop is landscape and object-fit:cover
    # crops it to the phone's frame, which is why there is no portrait
    # capture and no second set of megabytes on the worst connection.
    # A SHORT WINDOW LIFTS THE WHOLE ROW. At 1280x720 and 1920x720 the
    # name block at 44% would end on the bar; 39% gives it the 120 px it
    # needs and the row still clears the top.
    a("@media (max-height:800px) and (min-width:621px){#my-overlay{--cy:39%}}")
    a("@media (max-width:620px){#my-overlay{--focus:220px;--fs:1.100;"
      "--gap:197px;--step:84px;"
      "--near:.32;--cy:40%;--nmz:1.26;--bbot:16px;--bw0:399px;--bh0:130px;"
      "--bs:.88}}")
    a("@media (max-width:374px){#my-overlay{--focus:200px;--fs:1.000;"
      "--gap:175px;--step:76px;--near:.30;--bs:.78}}")
    a("@media (min-width:621px) and (max-width:1100px){"
      "#my-overlay{--focus:216px;--fs:1.080;--gap:258px;--step:138px;"
      "--near:.40}}")
    a("@media (min-width:1101px) and (max-width:1320px){"
      "#my-overlay{--focus:236px;--fs:1.180;--gap:294px;--step:162px;"
      "--near:.46}}")
    a("@media (min-width:621px){#my-overlay{--bs:1}}")

    # ---- reduced motion --------------------------------------------------- #
    a("@media (prefers-reduced-motion:reduce){"
      "#my-overlay *,#my-overlay *::before,#my-overlay *::after"
      "{animation:none !important;transition:none !important}"
      "#bzk-boot{opacity:0;visibility:hidden}"
      ".bzk-pet > img{opacity:1 !important}"
      ".bzk-win{display:none !important}"
      ".bzk-cb{display:none !important}"
      "#my-overlay .bzk-rm > video{display:none !important}"
      # the sweep becomes the crossfade this build shipped with
      # the sweep becomes a plain crossfade: every room visible, only
      # the current one opaque, nothing discrete anywhere
      "#my-overlay .bzk-rm{-webkit-mask-image:none !important;"
      "mask-image:none !important;image-rendering:auto !important;"
      "visibility:visible !important;"
      "transition:opacity .4s linear !important}}")
    return "\n".join(L) + "\n"


# --------------------------------------------------------------------------- #
# the paste                                                                   #
# --------------------------------------------------------------------------- #

def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;"))


BOOT_HTML = (
    '<div id="bzk-boot" style="position:absolute;top:0;left:0;width:100%;'
    'height:100%;background:#05070a"><span style="position:absolute;top:50%;'
    'left:0;width:100%;text-align:center;font:10px monospace;'
    'letter-spacing:.28em;color:#677c78">LOADING</span></div>')

OVERLAY_STYLE = ("position:fixed;top:0;left:0;width:100vw;height:100vh;"
                 "z-index:999999999;background:#05070a")


def names_html(pets):
    """ONE EMPTY SPAN PER PET. The letters are ASCII art in the stylesheet
    now, which is why there is no per-letter <b> here any more; the plain
    name a screen reader needs is on the pet's img alt."""
    o = ['<div class="bzk-names">']
    for i in range(1, len(pets) + 1):
        o.append('<span class="bzk-nm bzk-fo n%d"></span>' % i)
    o.append("</div>")
    return "".join(o)


def bar_html(pets, man):
    # THE INDEX STRIP IS ONLY AS LONG AS THE PLATE DREW IT. The bar is one
    # captured picture and the capture had six index cells in it, so a
    # twenty-pet page gets six index links and not twenty zero-sized ones
    # that a finger can never land on. Everything past the sixth pet is
    # reached with prev/next or by clicking the pet. Recapturing the bar
    # plates at twenty is a capture job, not a build one.
    n = len(pets)
    nix = len((((man or {}).get("bar") or {}).get("L") or {}).get("index") or [])
    nix = min(n, nix) if nix else n
    o = ['<div class="bzk-bar">']
    for i in range(1, n + 1):
        o.append('<u class="bzk-bp n%d"></u>' % i)
    # ONE INERT ELEMENT over the plate: its two pseudo-elements cover the
    # plate's baked name and count and set the live ones. It sits before the
    # hit layer, so every link in the bar still takes its own tap.
    if man:
        o.append('<u class="bzk-ct"></u>')
    o.append('<div class="bzk-hit">')
    slots = list(SLOTS)
    if USER_ID:
        slots.append(("GALLERY", "%s/gallery/?u=%s" % (PREFIX, USER_ID)))
    for k, (label, href) in enumerate(slots, 1):
        o.append('<a class="bzk-sl k%d" href="%s"><i></i></a>' % (k, href))
    for i in range(1, nix + 1):
        o.append('<a class="bzk-ix x%d" href="#p%d"><i></i></a>' % (i, i))
    for i in range(1, n + 1):
        pv = n if i == 1 else i - 1
        nx = 1 if i == n else i + 1
        o.append('<span class="bzk-nav bzk-fo n%d">'
                 '<a class="bzk-pv" href="#p%db"><i></i></a>'
                 '<a class="bzk-nx" href="#p%da"><i></i></a></span>'
                 % (i, pv, nx))
    o.append("</div></div>")
    return "".join(o)


def pet_html(i, p, local):
    # THE PICTURE IS THE SITE'S OWN URL IN BOTH BUILDS. The preview used to
    # point at pets/, which rsync does not stage, so the preview showed a
    # broken image where the live page shows a pet. local only ever meant
    # "this file sits next to its assets", and the pet art never did.
    src = p["img"]
    o = ['<div class="bzk-pet"><u class="bzk-closed"></u>']
    if p.get("rev"):
        o.append('<span class="bzk-win"><i class="bzk-sr">'
                 '<b class="bzk-sh"></b></i></span>')
    o.append('<img class="bzk-img" src="%s" alt="%s">'
             '<a class="bzk-sf" href="#p%da"></a>'
             '<a class="bzk-sb" href="#p%db"></a>'
             % (esc(src), esc(p["name"]), i, i))
    if p.get("id"):
        o.append('<a class="bzk-pp" href="%s/petpages/?id=%s"></a>'
                 % (PREFIX, esc(p["id"])))
    o.append("</div>")
    return "".join(o)


def body(pets, man, rooms, order, local=False):
    n = len(pets)
    base = "" if local else cdn_base()
    o = []
    # THE GATE, INLINE AND FIRST. The stylesheet is a separate request, and
    # in the gap before it applies the loops are display:block by the
    # browser's own default and autoplay has already started pulling them.
    # An inline rule is parsed before the video elements below it exist.
    o.append("<style>.bzk-wall>div>video{display:none}</style>")
    o.append('<div id="my-overlay" style="%s">%s' % (OVERLAY_STYLE, BOOT_HTML))
    for i, p in enumerate(pets, 1):
        for sfx, dcls in (("", ""), ("a", " da"), ("b", " db")):
            o.append('<i class="bzk-pa f%d%s" id="p%d%s"></i>' % (i, dcls, i, sfx))
    o.append('<div class="bzk-stage">')
    o.append('<div class="bzk-wall">')
    for k in order:
        o.append('<div class="bzk-rm m-%s"><video src="%s%s" autoplay loop '
                 'muted playsinline></video></div>' % (k, base, rooms[k]["mp4"]))
    # THE CHURN BAND IS THE MORPH'S, so with one room it is not in the paste
    # at all: its two elements exist only to wear fx/ sheets that are no
    # longer named, and an element nobody styles is two tags of the 35,000.
    if len(order) > 1:
        o.append('<u class="bzk-cb"><i class="bzk-cg"></i></u>')
    o.append("</div>")
    o.append('<div class="bzk-row">')
    for i, p in enumerate(pets, 1):
        o.append(pet_html(i, p, local))
    o.append("</div>")
    o.append(names_html(pets))
    o.append(bar_html(pets, man))
    o.append('<u class="bzk-pf"></u>')
    o.append("</div></div>")
    return "".join(o)


FILLER = """<h1>Rescreatu - user profile (mock host page)</h1>
<p>This page stands in for the Rescreatu profile page that the overlay covers.
It is long and light so that a leak would be obvious.</p>
"""


def preview(bodytext, tag=""):
    pad = "".join("<p>Host page filler line %d. The overlay must hide all of "
                  "this.</p>\n" % i for i in range(1, 61))
    return ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            "<title>blizzicky lite preview</title>"
            "<style>body{margin:0;padding:24px;background:#f3f1ea;color:#333;"
            "font:16px/1.5 Georgia,serif}</style></head><body>\n"
            + FILLER + pad
            + "\n<!-- ==== paste body below (all urls local) ==== -->\n"
            + '<link rel="stylesheet" href="profile%s.css">\n' % tag
            + bodytext + "\n</body></html>\n")


# --------------------------------------------------------------------------- #
# the allow-list                                                              #
# --------------------------------------------------------------------------- #

# WHAT THE HOST HAS BEEN PROVEN TO KEEP. `title` is not here and never will
# be: the site's filter cut it inside the word and left `tle="HATCHERY">`
# showing as text over the bar.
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
    def show(d):
        return ", ".join("%s x%d" % (k, v) for k, v in sorted(d.items()))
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

def main(argv=None):
    global REF, ROOM
    argv = list(sys.argv[1:] if argv is None else argv)
    # THE DEFAULT IS THE REAL PETS. pets-placeholder.txt is the six-pet
    # placeholder list this build grew up on and pets-20.txt the scale run;
    # both are still built with --pets.
    petfile = os.path.join(HERE, "pets-real.txt")
    # --tag -20 writes profile-20.html / profile-20.css / preview-20.html,
    # so the twenty-pet scale build sits beside the one that ships without
    # overwriting it.
    tag = ""
    while argv:
        if argv[0] in ("--ref", "-r") and len(argv) > 1:
            REF = argv[1]; del argv[:2]
        elif argv[0].startswith("--ref="):
            REF = argv[0].split("=", 1)[1]; del argv[:1]
        elif argv[0] in ("--pets", "-p") and len(argv) > 1:
            petfile = argv[1]; del argv[:2]
        elif argv[0].startswith("--pets="):
            petfile = argv[0].split("=", 1)[1]; del argv[:1]
        elif argv[0] == "--tag" and len(argv) > 1:
            tag = argv[1]; del argv[:2]
        elif argv[0].startswith("--tag="):
            tag = argv[0].split("=", 1)[1]; del argv[:1]
        elif argv[0] == "--room" and len(argv) > 1:
            ROOM = argv[1]; del argv[:2]
        elif argv[0].startswith("--room="):
            ROOM = argv[0].split("=", 1)[1]; del argv[:1]
        else:
            sys.exit("usage: build.py [--pets FILE] [--ref REF] [--tag TAG] "
                     "[--room KIND]")
    if ROOM not in KINDS:
        sys.exit("--room: unknown kind %r (one of %s)" % (ROOM, ", ".join(KINDS)))

    pets, warn = read_pets(petfile)
    if not pets:
        sys.exit("no pets")
    attach_reveal(pets, warn)
    make_pixels(pets, warn)
    attach_names(pets, warn)
    fx = read_fx(warn)
    man = read_plates(warn)
    attach_plates(pets, man, warn)
    bt = bar_text_sheets(pets, man, warn)
    rooms = read_rooms(warn)
    if not rooms:
        sys.exit("no room loops in " + ROOM_DIR)
    order = room_order(pets, rooms)
    for w in warn:
        print("WARNING:", w)

    css = build_css(pets, man, rooms, order, fx, bt)
    paste = '<link rel="stylesheet" href="%sprofile%s.css">\n%s\n' \
            % (cdn_base(), tag, body(pets, man, rooms, order, local=False))
    check_paste(paste)

    for name, text in (("profile%s.css" % tag, css),
                       ("profile%s.html" % tag, paste),
                       ("preview%s.html" % tag,
                        preview(body(pets, man, rooms, order, local=True), tag))):
        with open(os.path.join(HERE, name), "w", encoding="utf-8") as f:
            f.write(text)

    vid = sum(rooms[k]["mp4_bytes"] for k in order)
    pos = sum(rooms[k].get("poster_bytes", 0) for k in order)
    sheets = {}
    for p in pets:
        if p.get("rev"):
            sheets[p["key"]] = (p["rev"]["sheet_bytes"], p["rev"]["closed_bytes"])
    bar = 0
    for f in sorted({p["key"]: p for p in pets}):
        q = [p for p in pets if p["key"] == f][0]
        for tg in ("L", "P"):
            for st in ("ink", "lit"):
                u = (q["bar"].get(tg) or {}).get(st)
                if u:
                    bar += os.path.getsize(os.path.join(HERE, u))
    print("pets: %d   rooms shipped: %d (%s)"
          % (len(pets), len(order), ", ".join(order)))
    for k in order:
        e = rooms[k]
        print("  room %-10s %7.1f KB  poster %5.1f KB  %s frames  "
              "median step %s  wrap %s  worst step %s (%sx median)  %s"
              % (k, e["mp4_bytes"] / 1024.0, e.get("poster_bytes", 0) / 1024.0,
                 e.get("frames"), e.get("median_adj"), e.get("wrap_diff"),
                 e.get("max_adj_diff"), e.get("pop_x"), e.get("loop")))
    for k, (s, c) in sorted(sheets.items()):
        print("  sheet %-30s %6.1f KB  closed %5.1f KB" % (k, s / 1024.0, c / 1024.0))
    print("loops        : %.2f MB  posters %.0f KB  bar plates %.0f KB  "
          "sheets %.0f KB" % (vid / 1e6, pos / 1024.0, bar / 1024.0,
                              sum(s for s, _ in sheets.values()) / 1024.0))
    if fx and len(order) > 1:
        print("morph fx     : %.0f KB in %s over %d sizes, %d frames, %gs"
              % (fx["bytes"] / 1024.0, FX_DIR, len(fx["morph"]["bands"]),
                 fx["morph"]["frames"], fx["morph"]["dur_s"]))
    elif fx:
        print("morph fx     : NOT SHIPPED - one room, so no room ever changes "
              "(%.0f KB in %s left on disk, named nowhere)"
              % (fx["bytes"] / 1024.0, FX_DIR))
    print("cdn ref      : %s" % REF)
    chars = len(paste)
    each = (len(body(pets, man, rooms, order)) -
            (len(body(pets[:-1], man, rooms, order)) if len(pets) > 1 else 0))
    print("profile%s.html : %d characters (limit 35000)" % (tag, chars))
    print("               %d characters for each pet; about %d at 20, %d at %d"
          % (each, chars + each * (20 - len(pets)),
             chars + each * (MAXPETS - len(pets)), MAXPETS))
    print("profile%s.css  : %d bytes" % (tag, len(css.encode("utf-8"))))
    if chars > 30000:
        print("WARNING: paste is close to the 35,000 character limit")


if __name__ == "__main__":
    main()
