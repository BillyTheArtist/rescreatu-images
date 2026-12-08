#!/usr/bin/env python3
"""THREE NAME TREATMENTS, as mock pages Billy can flip between.

Billy: "the name is too big and prominent while also being boring. We need
to take more inspiration from the art banner I show you earlier on the name
too and make it interesting and dynamic."

So the name is lettered the way the banner is lettered and the way the
portrait now is: small 7 x 13 cells, the ' .:-=+*#@' ramp, the Night ramp's
teal-green phosphor for the quiet ground and pale bone for the word, the
same calm cross-faded flicker and one drifting glint. Nothing here re-bakes
the 5 MB wall; the mocks reuse it and the stylesheet as they stand.

  1  a LETTERED STRIP where the current block name is, a third its height
  2  NO HEADLINE at all
  3  the same strip run VERTICALLY down the side of the portrait

The switcher in the corner is mock-only and never reaches the paste.
"""
import math, os, shutil, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import build_ink as B

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
FPS = 12
NF = 72                       # 6.0 s, and every period divides it
WORD = B.PET_NAME.upper()


def field(cols, rows, vertical=False):
    """The strip's own still surface: a quiet ground of dim cells with the
    word standing in brighter, denser ones. Ragged on purpose - the word's
    edge cells fall off over two cells, so nothing in it is a rectangle."""
    ttf = B.name_ttf([])
    # THE WORD IS DRAWN AT PIXEL RESOLUTION AND SAMPLED DOWN TO CELLS, the
    # way the portrait's art is. Fitting a font to a 10-cell grid directly
    # gives letterforms four pixels tall and they do not survive the ramp.
    PW, PH = cols * B.CELL_W, rows * B.CELL_H
    m = Image.new("L", (PW, PH), 0)
    d = ImageDraw.Draw(m)
    if vertical:
        step = PH * 0.90 / len(WORD)
        size = max(8, int(min(cols * B.CELL_W * 0.80, step * 0.80)))
        fo = ImageFont.truetype(ttf, size)
        y = PH * 0.05 + step * 0.5
        for ch in WORD:
            d.text((PW * 0.5, y), ch, 255, font=fo, anchor="mm")
            y += step
    else:
        size = max(8, int(rows * B.CELL_H * 0.72))
        for _ in range(80):
            fo = ImageFont.truetype(ttf, size)
            bb = fo.getbbox(WORD)
            if bb[2] - bb[0] <= PW * 0.72:
                break
            size -= 2
        fo = ImageFont.truetype(ttf, max(8, size))
        # No stroke: at nine cells tall a stroke fuses TATTOO into one
        # block. The contrast comes from the halo clearing instead.
        d.text((PW * 0.5, PH * 0.52), WORD, 255, font=fo, anchor="mm")
    m = m.resize((cols, rows), Image.BOX)
    word = np.asarray(m).astype(np.float32) / 255.0
    soft = np.asarray(Image.fromarray((word * 255).astype(np.uint8), "L")
                      .filter(ImageFilter.GaussianBlur(0.55))
                      ).astype(np.float32) / 255.0

    idx = np.arange(rows * cols).reshape(rows, cols).astype(np.float64)
    yy, xx = np.mgrid[0:rows, 0:cols].astype(np.float32)
    # the quiet ground: a slow two-sine wash, hashed per cell, never flat
    g = (0.5 + 0.5 * np.sin(xx * 0.085 + yy * 0.31)) * \
        (0.5 + 0.5 * np.sin(xx * 0.027 - yy * 0.13 + 1.9))
    g = g * 0.55 + B.h1(idx * 1.37 + 0.17).astype(np.float32) * 0.45
    # v12, Billy on v11: "the green sort of background banner is too
    # prominent and should cleanly fade to transparent on the left/right/
    # bottom so there is just some around the top of the name." So the
    # field is dimmer and carries a baked envelope that reaches TRUE BLACK
    # at the left, right and bottom edges - black is transparent once the
    # strip is screen-blended - leaving the ground as a haze over the top
    # half of the word. The letters are not touched by any of it.
    t = (xx / max(1.0, cols - 1.0)) if not vertical else \
        (yy / max(1.0, rows - 1.0))
    ty = yy / max(1.0, rows - 1.0)

    def ss(a):
        a = np.clip(a, 0, 1)
        return a * a * (3 - 2 * a)

    env_x = ss(np.minimum(t, 1 - t) / 0.34)          # long fade, both ends
    env_top = ss(ty / 0.09)                          # no hard line up top
    env_bot = 1.0 - ss((ty - 0.17) / 0.46)           # gone by the lower half
    if vertical:                                     # the side strip keeps
        env = ss(np.minimum(ty, 1 - ty) / 0.20) * \
            ss(np.minimum(xx / max(1.0, cols - 1.0),
                          1 - xx / max(1.0, cols - 1.0)) / 0.34)
    else:
        env = env_x * env_top * env_bot
    env = env.astype(np.float32)
    g = g * env
    # v11, Billy on v10: "you made the name too clean, I still want it to
    # look somewhat exploded like the style you showed me before." v10 read
    # well but the word came out as solid slabs of '@' sitting in a cleared
    # dark halo. So: the dot field runs straight THROUGH the word, the halo
    # only breathes a little next to the strokes, and the letters are eaten
    # cell by cell - eroded edges, dropout holes stepping down the ramp,
    # uneven per-cell brightness, and stray fragments thrown into the field.
    halo = np.asarray(Image.fromarray((word * 255).astype(np.uint8), "L")
                      .filter(ImageFilter.GaussianBlur(2.6))
                      ).astype(np.float32) / 255.0
    back = np.clip(1.0 - 0.85 * np.clip(halo - 0.05, 0, 1), 0.40, 1.0)

    hs = B.h1(idx * 2.71 + 11.37).astype(np.float32)
    hs2 = B.h1(idx * 5.13 + 3.91).astype(np.float32)
    w = soft ** 0.55
    # the erosion is WEIGHTED TO THE EDGES (1 - w): if it eats the cores too
    # the word stops being a word, which is what the first v11 bake did.
    w = np.clip(w - 0.90 * np.clip(hs2 - 0.45, 0, 1) * 1.8 * (1.0 - w), 0, 1)
    w = w * (0.82 + 0.40 * hs)
    w = np.where((hs < 0.09) & (w > 0.20), w * 0.45, w)
    # fragments: cells just off the strokes that catch some of the word
    ring = np.clip((halo - 0.04) * 2.6, 0, 1) * (1.0 - np.clip(soft * 2.2, 0, 1))
    frag = ring * np.clip(hs2 - 0.80, 0, 1) * 5.0 * (0.40 + 0.60 * hs)

    vm = np.clip(g * 0.18 * back + w * 1.28 + frag * 0.50 * env,
                 0, 1).astype(np.float32)
    on = vm > 0.045

    ri0 = np.clip(np.round((vm ** 0.90) * (len(B.PV_RAMP) - 1)), 0,
                  len(B.PV_RAMP) - 1).astype(np.int32)
    ri0 = np.where(on, np.maximum(ri0, 1), 0).astype(np.int32)
    v0 = (ri0 / float(len(B.PV_RAMP) - 1)).astype(np.float32)
    bright = np.where(on, 0.22 + 0.78 * vm ** 0.50, 0.0).astype(np.float32)

    rc = B.ramp_col(np.clip(0.18 + 0.82 * vm ** 0.60, 0, 1))
    # A FAINT BLEED OF THE PET'S OWN TWO COLORS, nowhere near the word's
    # own value: red leaning in from the left, gold from under.
    red = np.array(B.RED, np.float32) / 255.0
    gold = np.array(B.GOLD, np.float32) / 255.0
    wr = (np.clip(1.0 - t / 0.42, 0, 1) ** 2 * 0.26)[..., None]
    wg = (np.clip((t - 0.58) / 0.42, 0, 1) ** 2 * 0.22)[..., None]
    rl = (rc[..., :1] * .2126 + rc[..., 1:2] * .7152 + rc[..., 2:] * .0722)
    rc = rc * (1 - wr - wg) + rl * (red[None, None] * wr + gold[None, None] * wg)
    rc = np.clip(rc, 0, 1).astype(np.float32)

    return {"rows": rows, "cols": cols, "on": on, "idx": idx, "ri0": ri0,
            "v0": v0, "bright": bright, "rc": rc.astype(np.float32),
            "half": (B.h1(idx * 9.31 + 5.17) < B.ORG_HALF)}


def strip(name, cols, rows, vertical=False):
    f = field(cols, rows, vertical)
    pw, ph = cols * B.CELL_W, rows * B.CELL_H
    atl = B.atlas(B.glyph_table(B.PET_NAME), B.mono_ttf([]),
                  B.CELL_W, B.CELL_H, B.FONT_PX)
    loop = NF / float(FPS)
    st = {"r": np.zeros((rows, cols), np.float32),
          "s": np.zeros((rows, cols), np.int8)}
    for i in range(NF):                      # settle the eased glint
        B.live_frame(f, i / float(FPS), loop, "", st, 1)

    def up(a):
        return np.repeat(np.repeat(a, B.CELL_H, 0), B.CELL_W, 1)

    v0 = up(f["v0"]).astype(np.float32)
    rc = up(f["rc"]).astype(np.float32)
    br = up(f["bright"]).astype(np.float32)
    onf = np.asarray(Image.fromarray(
        (up(f["on"].astype(np.float32)) * 255).astype(np.uint8), "L")
        .filter(ImageFilter.GaussianBlur(B.CELL_W * 0.9))).astype(np.float32) / 255.
    yrow = np.arange(ph, dtype=np.float32)
    scan = (1 - B.GP_SCAN * (0.5 + 0.5 * np.cos(
        yrow * 2 * math.pi / max(2., B.CELL_H * .5))))[:, None]
    L = np.array([.2126, .7152, .0722], np.float32)

    tmp = os.path.join(ASSETS, "_nm")
    if os.path.isdir(tmp):
        shutil.rmtree(tmp)
    os.makedirs(tmp)
    for i in range(NF):
        gia, gib, mixw, ink = B.live_frame(f, i / float(FPS), loop,
                                           "", st, 1)
        ga = atl[gia].transpose(0, 2, 1, 3).reshape(ph, pw).astype(np.float32)
        gb = atl[gib].transpose(0, 2, 1, 3).reshape(ph, pw).astype(np.float32)
        m = up(mixw)
        g = (ga * (1 - m) + gb * m) / 255.0
        inkv = v0 * g + 1.0 * (0.12 + 0.95 * g) + B.GP_FILL * (0.05 + 0.30 * v0)
        inkv = inkv * up(ink) * br * scan * onf
        letter = rc * inkv[..., None]
        l_ = np.maximum(letter @ L, 1e-4)
        cut = letter * (np.maximum(0, l_ - B.GP_BLOOM_T) / l_)[..., None]
        bi = np.asarray(Image.fromarray(
            np.clip(cut * 255, 0, 255).astype(np.uint8), "RGB")
            .resize((max(1, pw // 8), max(1, ph // 8)), Image.BOX)
            .filter(ImageFilter.GaussianBlur(2.2))
            .resize((pw, ph), Image.BILINEAR)).astype(np.float32) / 255.
        letter = letter + rc * ((bi @ L) * B.GP_GLOW * B.GP_BLOOMK
                                * (0.30 + 0.70 * g))[..., None]
        letter = letter + bi * B.GP_HAZE
        out = np.asarray(Image.fromarray(
            np.clip(letter * 255, 0, 255).astype(np.uint8), "RGB")
            .filter(ImageFilter.GaussianBlur(B.LETTER_BLUR * 0.86)))
        Image.fromarray(out, "RGB").save(os.path.join(tmp, "n%04d.png" % i))

    mp4 = os.path.join(ASSETS, "name-%s.mp4" % name)
    subprocess.run([B.FFMPEG, "-y", "-loglevel", "error", "-framerate",
                    str(FPS), "-i", os.path.join(tmp, "n%04d.png"),
                    "-c:v", "libx264", "-preset", "slow", "-crf", "24",
                    "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2",
                    "-pix_fmt", "yuv420p", "-profile:v", "high",
                    "-g", "100000", "-keyint_min", "100000",
                    "-sc_threshold", "0",
                    "-x264-params", "keyint=100000:min-keyint=100000:"
                    "scenecut=0", "-movflags", "+faststart",
                    "-r", str(FPS), mp4], check=True)
    shutil.rmtree(tmp)
    print("name strip   : %s  %d x %d px, %d frames, %d bytes"
          % (name, pw, ph, NF, os.path.getsize(mp4)))
    return pw, ph


SWITCH = ('<div class="nm-sw"><a href="preview-name1.html">1</a>'
          '<a href="preview-name2.html">2</a>'
          '<a href="preview-name3.html">3</a>'
          '<a href="preview.html">V9</a></div>')
SWITCH_CSS = (".nm-sw{position:fixed;right:10px;top:10px;z-index:999999999;"
              "font:10px/1 ui-monospace,monospace;letter-spacing:.3em}"
              ".nm-sw a{color:#78907f;text-decoration:none;margin-left:9px}"
              ".nm-sw a:hover{color:#ffd741}")


def page(n, extra_css, body_swap):
    src = open(os.path.join(HERE, "preview.html"), encoding="utf-8").read()
    body = src
    for a, b in body_swap:
        assert a in body, a[:60]
        body = body.replace(a, b)
    body = body.replace("</body>", SWITCH + "\n</body>")
    body = body.replace("</head>", "<style>%s\n%s</style></head>"
                        % (SWITCH_CSS, extra_css))
    p = os.path.join(HERE, "preview-name%d.html" % n)
    open(p, "w", encoding="utf-8").write(body)
    print("mock         : %s" % os.path.basename(p))


def main():
    B.RED, B.GOLD, _, _ = B.sample_palette(B.PET_SRC)
    B.glyph_table(B.PET_NAME)
    hw, hh = strip("h", 150, 14)           # 1050 x 182; the WORD is ~9 cells
    vw, vh = strip("v", 14, 64, True)      # 98 x 832, narrow, down the side

    NAME = '<div class="ink-name"></div>'
    src = open(os.path.join(HERE, "preview.html"), encoding="utf-8").read()
    assert NAME in src, "the name element moved"

    vid = ('<div class="nm-strip"><video src="assets/name-%s.mp4" autoplay '
           'loop muted playsinline></video></div>')

    # 1 LETTERED STRIP, where the block name was
    page(1, ".ink-name{display:none}"
            ".nm-strip{position:absolute;left:0;right:0;top:3.2vh;z-index:6;"
            "text-align:center;pointer-events:none;mix-blend-mode:screen;"
            "animation:ink-in .9s linear .25s both}"
            ".nm-strip>video{width:min(74vw,1302px);height:auto;"
            "display:inline-block;mix-blend-mode:screen}",
         [(NAME, NAME + vid % "h")])

    # 2 NO HEADLINE. The flash sheet and the mark come up into the space the
    # name had, so nothing reads as missing.
    page(2, ".ink-name{display:none}"
            ".ink-sheet{bottom:auto;top:9vh}"
            ".ink-mark{bottom:auto;top:9vh}",
         [(NAME, NAME)])

    # 3 VERTICAL, down the side of the portrait
    page(3, ".ink-name{display:none}"
            ".nm-strip{position:absolute;left:4.5vw;top:50%;"
            "transform:translateY(-50%);z-index:6;pointer-events:none;"
            "filter:blur(.25px);animation:ink-in .9s linear .25s both}"
            ".nm-strip>video{height:min(66vh,546px);width:auto;display:block;"
            "mix-blend-mode:screen}"
            ".ink-sheet{left:auto;right:3.2vw;bottom:9.5vh;text-align:right}"
            ".ink-sheet u{margin-left:auto}"
            ".ink-mark{display:none}",
         [(NAME, NAME + vid % "v")])


if __name__ == "__main__":
    main()
