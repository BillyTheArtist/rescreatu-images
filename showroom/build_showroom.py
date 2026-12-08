#!/usr/bin/env python3
"""THE SHOWROOM, v2. Archaic ASCII, and the creatures really are lettered.

v1 failed because the pets were the site's own art with a glyph pattern
laid over them. Here every creature Billy owns is baked once through the
same lettering-led pipeline as Tattoo's portrait and swapped in by CSS,
keyed on the image URL rather than on a position in the table, so the
site's paging and filtering keep working and nothing depends on how many
pets a row or a page holds.

  <venv>/bin/python build_showroom.py [--ref REF] [--no-bake]

Writes showroom.html (the paste), showroom.css, showroom-local.css,
preview.html / preview-p2.html / preview-p3.html and assets/.
"""
import argparse
import os
import re
import shutil
import sys

from PIL import Image, ImageFilter

import ascii_bake as A

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
INK = os.path.join(ROOT, "ink")
LITE = os.path.join(ROOT, "lite")
ART = os.path.join(HERE, "art")
ASSETS = os.path.join(HERE, "assets")
PETS_SRC = os.path.join(HERE, "pets-src")
PETS_OUT = os.path.join(ASSETS, "pets")

CDN_REPO = "https://cdn.jsdelivr.net/gh/BillyTheArtist/rescreatu-images"
CDN_DIR = "/showroom/"
REF = "main"

# THE ROOM. Not garden (the profile) and not geode (Tattoo). Cathedral is
# the one that still reads as a place once it is lifted: there is a nave,
# there are verticals, and there is a light source at the left.
ROOM = "water"

INKC, BONE, DIM, LINE = "#060809", "#dfe7df", "#9ab0a1", "#3b4a41"
RED, GOLD = "#dc201c", "#ffd741"

FONT_WOFF = "ibm-plex-mono-latin-400-normal.woff2"
FONT_WOFF5 = "ibm-plex-mono-latin-500-normal.woff2"

PREFIX = "https://www.rescreatu.com"
USER_ID = "91195"
NAV = [("MERCHANT", PREFIX + "/usershops/viewshop.php?id=" + USER_ID),
       ("GALLERY", PREFIX + "/itemgallery/viewshop.php?id=" + USER_ID),
       ("SHOWROOM", PREFIX + "/gallery/?u=" + USER_ID),
       ("PROFILE", PREFIX + "/profile.php?username=Vol"),
       ("CHAT", PREFIX + "/chat.php"),
       ("EDIT STOCK", PREFIX + "/gallery/editstock/")]

NOTE = [
    "It is unlikely that any of the pets in this showroom are for sale. "
    "That being said It won't hurt my feelings to hear your offer, however "
    "I would ask that you be direct and include your best offer.",
    "If you pick up on the type of name I'm interested in and think you "
    "have one I'd like please do message me so we can work something out!",
    "None of us are defined by mistakes of the past. We decide who we are "
    "each day through our actions and intentions.",
]

PET_BASE = "https://media.rescreatu.com/pets/"
PET_W = 300            # the box a creature is drawn in, on screen
PET_BAKE_W = 420       # ~60 cells across, so the silhouette is readable
TITLE_WORD = "GRAVEYARD"


def cdn(ref=None):
    return CDN_REPO + "@" + (ref or REF) + CDN_DIR


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def read_pets():
    rows = []
    p = os.path.join(HERE, "pets-showroom.txt")
    for ln in open(p, encoding="utf-8"):
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        path, name, gender, age, color = ln.split("|")
        rows.append((path, name, gender, int(age), color))
    return rows


def key_of(path):
    """4//albino/adult.png -> 4-albino-adult"""
    return re.sub(r"\.png$", "", path.replace("//", "/")).replace("/", "-")


def src_name(path):
    return path.replace("//", "/").replace("/", "-")


# --------------------------------------------------------------------------- #
# the bake                                                                    #
# --------------------------------------------------------------------------- #

def bake_pets(verbose=True, reuse=False):
    os.makedirs(PETS_OUT, exist_ok=True)
    done, missing, total = {}, [], 0
    seen = []
    for path, _n, _g, _a, _c in read_pets():
        if path in seen:
            continue
        seen.append(path)
        src = os.path.join(PETS_SRC, src_name(path))
        if not os.path.isfile(src):
            missing.append(path)
            continue
        k = key_of(path)
        dst = os.path.join(PETS_OUT, k + ".webp")
        if not (reuse and os.path.isfile(dst)):
            im = A.letter_image(src, PET_BAKE_W, gain=1.35)
            if im is None:
                missing.append(path)
                continue
            im.save(dst, "WEBP", quality=48, method=6)
        im = Image.open(dst)
        done[path] = (k, im.size, os.path.getsize(dst))
        total += os.path.getsize(dst)
    if verbose:
        print("pets lettered: %d of %d unique, %d bytes (%.2f MB)"
              % (len(done), len(seen), total, total / 1048576.0))
        if missing:
            print("pets missing : %d (%s) - they keep the site art"
                  % (len(missing), ", ".join(missing[:3])))
    return done, missing


def repad_pets():
    """THE HOVER MUST NOT MOVE A PIXEL.

    letter_image crops to the art's own bounding box, but the site serves
    every creature on a 200 x 200 square with its own padding. Swapping one
    for the other on hover therefore changed the aspect, the height and the
    scale, and whole rows jumped - Billy: "the pets also jump like crazy on
    hover". Each lettered WebP is put back on the square its source came
    from, at the same place and the same scale, so the two states are the
    same geometry and only the pixels differ.
    """
    out = 336
    tot = 0
    for path, (k, _sz, _b) in sorted(bake_index.items()):
        src = Image.open(os.path.join(PETS_SRC, src_name(path))).convert("RGBA")
        bb = src.getbbox()
        if not bb:
            continue
        sc = out / float(src.width)              # the sources are all square
        w = max(1, int(round((bb[2] - bb[0]) * sc)))
        h = max(1, int(round((bb[3] - bb[1]) * sc)))
        f = os.path.join(PETS_OUT, k + ".webp")
        im = Image.open(f).convert("RGBA")
        if im.size == (out, out):                # already square, leave it
            tot += os.path.getsize(f)
            continue
        canvas = Image.new("RGBA", (out, out), (0, 0, 0, 0))
        canvas.alpha_composite(im.resize((w, h), Image.LANCZOS),
                               (int(round(bb[0] * sc)), int(round(bb[1] * sc))))
        canvas.save(f, "WEBP", quality=34, method=4)
        tot += os.path.getsize(f)
    print("pets repadded: %d x %d square, %d bytes (%.2f MB)"
          % (out, out, tot, tot / 1048576.0))
    return tot


def wall_tile():
    """OPTION 7: the room made of the collection. A large, dim, blurred
    sheet of the baked creatures that drifts across two minutes - the
    backdrop is literally the showroom's own dead."""
    import random
    W, H = 1400, 900
    sheet = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    files = sorted(f for f in os.listdir(PETS_OUT) if f.endswith(".webp"))
    rnd = random.Random(7)
    cols, rows_ = 5, 4
    for r in range(rows_):
        for c in range(cols):
            f = files[(r * cols + c) % len(files)]
            im = Image.open(os.path.join(PETS_OUT, f)).convert("RGBA")
            w = int(W / cols * 0.95)
            im = im.resize((w, max(1, round(im.height * w / im.width))),
                           Image.LANCZOS)
            x = int(c * W / cols + rnd.randint(-14, 14))
            y = int(r * H / rows_ + rnd.randint(-18, 18))
            sheet.alpha_composite(im, (max(0, x), max(0, y)))
    sheet = sheet.filter(ImageFilter.GaussianBlur(1.6))
    p = os.path.join(ASSETS, "wall-dead.webp")
    sheet.save(p, "WEBP", quality=52, method=4)
    print("wall tile    : %d x %d, %d bytes" % (W, H, os.path.getsize(p)))
    return p


def copy_art():
    """HIS TWO PIECES STAY HIS. v3 ran them through the lettering and Billy
    said no: these are the art he owns, not creatures to be re-drawn. They
    are copied as they are and only sit under the page's own scanline and
    grain like everything else."""
    out = {}
    for src, dst in (("xBSdjvf.png", "dead-omni.png"),
                     ("LuLZvvc.png", "black-omni.png")):
        d = os.path.join(ASSETS, dst)
        shutil.copyfile(os.path.join(ART, src), d)
        im = Image.open(d)
        out[dst] = (im.size, os.path.getsize(d))
        print("art copied   : %s %dx%d, %d bytes"
              % (dst, im.size[0], im.size[1], os.path.getsize(d)))
    for stale in ("dead-omni.webp", "black-omni.webp"):
        q = os.path.join(ASSETS, stale)
        if os.path.isfile(q):
            os.remove(q)
    return out


def bake_title():
    """The word, lettered and alive, with Tattoo's v12 strip pipeline."""
    sys.path.insert(0, INK)
    import build_name_mocks as NM
    NM.B = A.B
    NM.WORD = TITLE_WORD
    NM.ASSETS = ASSETS                   # never writes into R/ink
    w, h = NM.strip("title", 184, 14)
    # NM names its output name-<tag>.mp4; this page calls it what it is.
    os.replace(os.path.join(ASSETS, "name-title.mp4"),
               os.path.join(ASSETS, "head.mp4"))
    return w, h


# --------------------------------------------------------------------------- #
# the stylesheet                                                              #
# --------------------------------------------------------------------------- #

def build_css(base, pets, room=None, wall=False):
    o = []

    def A_(s):
        o.append(s)

    a = base + "assets/"
    A_("@font-face{font-family:SRMono;font-style:normal;font-weight:400;"
       "font-display:swap;src:url(%s%s) format('woff2')}" % (a, FONT_WOFF))
    A_("@font-face{font-family:SRMono;font-style:normal;font-weight:500;"
       "font-display:swap;src:url(%s%s) format('woff2')}" % (a, FONT_WOFF5))
    A_(":root{--ink:%s;--bone:%s;--dim:%s;--line:%s;--red:%s;--gold:%s;"
       "--mono:SRMono,ui-monospace,SFMono-Regular,Menlo,monospace}"
       % (INKC, BONE, DIM, LINE, RED, GOLD))

    # ---- the site's own chrome -------------------------------------------
    A_("#header,#navigation,#wraper,#info,#main-navbar,#sidebar1,#sidebar2,"
       "#alerts,#footer_bg,#fb-root,#petImage,#petSelect,div.box div.head,"
       "div.ad-bottom,#chatroom,#sidebar,#breadcrumbs,#chatroom_open"
       "{display:none}")
    A_("div.wraper{background:transparent}")
    A_("html,body{background:var(--ink);color:var(--bone);"
       "font-family:var(--mono);margin:0}")

    # ---- the room ---------------------------------------------------------
    # z-index -1: the paste lives inside #body, so a positive layer would
    # stack over the page it is meant to sit behind.
    A_(".sr-bg{position:fixed;inset:0;z-index:-1;overflow:hidden;"
       "background:#05070a url(%sroom-%s-poster.webp) center/cover "
       "no-repeat;pointer-events:none}" % (a, room or ROOM))
    # LIFTED, not dimmed: at 1920 the nave and the light have to be visible.
    # The blur is the texture hierarchy - the room is the softest thing on
    # the page and the lettering is the sharpest.
    A_(".sr-bg video{position:absolute;top:50%;left:50%;min-width:100%;"
       "min-height:100%;width:auto;height:auto;"
       "transform:translate(-50%,-50%) scale(1.12);"
       "filter:brightness(.82) contrast(1.04) saturate(.74) blur(2px)}")
    if wall:
        # option 7: no loop at all, a drifting field of the collection
        A_(".sr-bg video{display:none}")
        A_(".sr-bg{background:#05070a url(%swall-dead.webp) repeat;"
           "background-size:1400px 900px;opacity:.13;filter:blur(1.4px);"
           "animation:sr-drift 120s linear infinite}" % a)
        A_("@keyframes sr-drift{from{background-position:0 0}"
           "to{background-position:-1400px -900px}}")
    A_(".sr-paper,.sr-grain,.sr-scan,.sr-vig{position:fixed;inset:0;"
       "display:block;pointer-events:none}")
    A_(".sr-paper{z-index:40;opacity:.2;mix-blend-mode:multiply;"
       "background:url(%spaper.webp) repeat;background-size:512px}" % a)
    A_(".sr-grain{z-index:41;opacity:.1;mix-blend-mode:screen;"
       "background:url(%sgrain.webp) repeat;background-size:256px;"
       "animation:sr-grain 12s steps(1) infinite}" % a)
    A_("@keyframes sr-grain{0%{background-position:0 0}"
       "25%{background-position:-53px 31px}"
       "50%{background-position:37px -67px}"
       "75%{background-position:-19px -23px}"
       "100%{background-position:0 0}}")
    A_(".sr-scan{z-index:42;background:repeating-linear-gradient(to bottom,"
       "rgba(0,0,0,0) 0,rgba(0,0,0,0) 1px,rgba(0,0,0,.05) 2px,"
       "rgba(0,0,0,.05) 3px)}")
    A_(".sr-vig{z-index:43;background:radial-gradient(76% 68% at 50% 42%,"
       "rgba(0,0,0,0) 0%,rgba(0,0,0,.26) 52%,rgba(0,0,0,.8) 100%)}")

    # ---- the column and its scrim ----------------------------------------
    A_("div.wraper{position:relative;z-index:1}")
    A_("#content{background:transparent}")
    # THE SCRIM. Feathered to nothing, no edge anywhere, and it is what
    # keeps every label above 4.5:1 while the room still shows through.
    A_("#content #body{position:relative;z-index:1;width:auto;"
       "max-width:1180px;margin:0 auto;padding:7rem 1.5rem 8rem;"
       "font-family:var(--mono);font-size:13px;line-height:1.75;"
       "color:var(--bone);background:radial-gradient(86% 64% at 50% 42%,"
       "rgba(5,7,9,.95) 0%,rgba(5,7,9,.9) 46%,rgba(5,7,9,.64) 76%,"
       "rgba(5,7,9,0) 100%)}")
    A_("#content #body a{color:var(--dim);text-decoration:none}")
    A_("#content #body a:hover{color:var(--gold)}")

    # ---- the title --------------------------------------------------------
    # The live H1 stays in the document as the fallback and the readable
    # text; the lettered strip sits over it and is the thing you see.
    A_("#content #body h1,#content h1{visibility:visible;position:absolute;"
       "width:1px;height:1px;margin:-1px;padding:0;overflow:hidden;"
       "clip-path:inset(50%);white-space:nowrap;border:0}")
    A_(".sr-head{display:block;margin:0 auto 2.2rem;text-align:center;"
       "isolation:auto}")
    A_(".sr-head video{display:block;margin:0 auto;"
       "width:min(94%,1160px);height:auto;mix-blend-mode:screen;"
       "filter:brightness(1.45) saturate(.95);"
       "animation:sr-in 1.1s linear .2s both}")
    A_("@keyframes sr-in{from{opacity:0}to{opacity:1}}")

    # ---- the filter, ONE ROW on one baseline ------------------------------
    A_("#content #body>form{display:flex;flex-wrap:wrap;align-items:flex-end;"
       "justify-content:center;gap:0 1.6rem;margin:0 auto 3.4rem;"
       "max-width:1000px;color:var(--dim);font-size:10px;"
       "letter-spacing:.24em;text-transform:uppercase}")
    A_("#content #body>form>div{display:flex;flex-direction:column;"
       "justify-content:flex-end}")
    A_("#content #body>form label{display:block;margin:0 0 .35rem;"
       "font-size:9px;letter-spacing:.26em;text-transform:uppercase;"
       "color:var(--dim);opacity:.95}")
    A_("#content #body select.input-small,#content #body input.input-small"
       "{appearance:none;-webkit-appearance:none;background:transparent;"
       "border:0;border-bottom:1px solid var(--line);border-radius:0;"
       "box-shadow:none;outline:0;color:var(--bone);font-family:var(--mono);"
       "font-size:12px;letter-spacing:.08em;padding:.3rem .1rem;height:auto;"
       "margin:0;min-width:7.5rem}")
    A_("#content #body select.input-small option{background:#0b0f10;"
       "color:var(--bone)}")
    A_("#content #body select.input-small:focus,"
       "#content #body input.input-small:focus{border-bottom-color:"
       "var(--dim)}")
    A_("#content #body input.btn,#content #body .btn.btn-primary{"
       "appearance:none;-webkit-appearance:none;background:transparent;"
       "border:0;box-shadow:none;border-radius:0;color:var(--gold);"
       "font-family:var(--mono);font-size:11px;letter-spacing:.3em;"
       "text-transform:uppercase;padding:.3rem .1rem;cursor:pointer;"
       "align-self:flex-end;margin:0}")
    A_("#content #body input.btn:hover{color:var(--red)}")

    # ---- the flow order ---------------------------------------------------
    # Billy's block sits before the table in the DOM; the grid puts the note
    # and his art under it without a line of script.
    A_("#content #body center{display:flex;flex-direction:column;"
       "align-items:center;width:100%}")
    A_("#content #body center>h1{order:1}")
    A_("#content #body center>.sr-head{order:2;width:100%}")
    A_("#content #body center>table{order:3}")
    # The live site draws a border on this table; kill it everywhere.
    A_('#content #body center>table,#content #body center>table tbody,#content #body center>table tr,#content #body center>table td,#content #body center>table th{border:0 none!important;outline:0!important;box-shadow:none!important}')
    A_("#content #body center>.sr-foot{order:4}")
    A_("#content #body center>p,#content #body center>style,"
       "#content #body center>form{order:5}")

    # ---- the pet grid -----------------------------------------------------
    A_("#content #body center>table{width:100%;max-width:1120px;margin:0;"
       "border-collapse:separate;border-spacing:1.1rem 1.2rem;"
       "background:none}")
    A_("#content #body center>table td{background:none;border:0;padding:0;"
       "vertical-align:top}")
    # every creature gets the same cell, bottom-aligned, so the baselines
    # line up however tall the art is
    A_("#content #body center>table td:not([align]):not([colspan])>a"
       "{display:block;width:%dpx}" % PET_W)
    A_("#content #body center>table td:not([colspan])>a>img{display:block;"
       "width:%dpx !important;height:%dpx !important;"
       "object-fit:contain;border:0;"
       "image-rendering:auto;"
       # the creatures NOT in Billy's list keep the site art, restrained:
       # darker and quieter, never a glyph pattern laid over them
       "filter:saturate(.62) brightness(.82) contrast(1.06);"
       "transition:filter .5s linear,opacity .5s linear;"
       "animation:sr-breathe 19s ease-in-out infinite}"
       % (PET_W, PET_W))
    A_("@keyframes sr-breathe{0%{opacity:.93}50%{opacity:1}100%{opacity:.93}}")
    A_("#content #body center>table td:not([colspan])>a:hover>img,"
       "#content #body center>table td:not([colspan])>a:focus>img{"
       "filter:saturate(.62) brightness(1.1) contrast(1.06) "
       "drop-shadow(0 0 16px rgba(154,176,161,.35))}")

    # ONE RULE PER CREATURE BILLY OWNS, keyed on the image and not on where
    # it lands in the table, so paging and filtering cannot break it.
    #
    # HOVER IS A PLAIN SWAP BACK. v4 revealed the site art under the glyphs
    # by multiplying a background layer, and that painted a lit square
    # behind the creature - Billy's words, "the white background on this
    # won't work, just show the pet image no background no ascii". So the
    # hover simply drops `content`, the img falls back to its own src, and
    # nothing else is painted at all.
    A_("@keyframes sr-pop{from{opacity:.45}to{opacity:1}}")
    for path, (k, _sz, _b) in sorted(pets.items()):
        species = path.split("/")[0]
        tail = path.split("/", 1)[1].lstrip("/")
        A_('#content #body center>table td>a>img[src*="/%s/"][src$="/%s"]'
           "{content:url(%spets/%s.webp);filter:none}"
           % (species, tail, a, k))
        A_('#content #body center>table td>a:hover>img[src*="/%s/"]'
           '[src$="/%s"],'
           '#content #body center>table td>a:focus>img[src*="/%s/"]'
           '[src$="/%s"],'
           '#content #body center>table td>a.sr-hover>img[src*="/%s/"]'
           '[src$="/%s"]'
           "{content:normal;filter:none;background:none;"
           "animation:sr-pop .25s ease-out}"
           % (species, tail, species, tail, species, tail))

    A_("#content #body center>table td>a:hover>img[src*=\"/pets/\"]{"
       "filter:brightness(1.18) drop-shadow(0 0 20px rgba(154,176,161,.4))}")

    # ---- the pet's own lines ----------------------------------------------
    A_("#content #body center>table td[align=left]{width:190px;font-size:11px;"
       "line-height:2.05;letter-spacing:.14em;color:var(--dim);"
       "text-transform:uppercase;padding:.1rem 0 .6rem}")
    A_("#content #body center>table td[align=left] b{color:var(--bone);"
       "font-weight:400;letter-spacing:.16em}")
    A_("#content #body center>table td[align=left] b:first-of-type{"
       "display:inline-block;margin-bottom:.35rem;color:var(--gold);"
       "font-weight:500;font-size:17px;letter-spacing:.22em;"
       "text-shadow:0 0 16px rgba(255,215,65,.25)}")
    # THE ACTION, made visible. The site's own words stay in the link for
    # anyone reading the markup; the label the visitor sees is short.
    A_("#content #body center>table td[align=left] a{display:inline-block;"
       "margin-top:.75rem;font-size:0;letter-spacing:0;color:var(--bone)}")
    A_("#content #body center>table td[align=left] a::after{"
       'content:"VIEW INFO \\203A";font-size:10px;letter-spacing:.3em;'
       "color:var(--bone)}")
    A_("#content #body center>table td[align=left] a:hover::after{"
       "color:var(--gold)}")

    # ---- pagination (the table's last row) --------------------------------
    A_("#content #body center>table td[colspan]{padding:2.4rem 0 0;"
       "text-align:center;font-size:12px;letter-spacing:.3em;"
       "color:var(--dim)}")
    A_("#content #body center>table td[colspan] a{display:inline-block;"
       "margin:0 .55rem;font-size:12px;letter-spacing:.3em;"
       "color:var(--bone)}")
    A_("#content #body center>table td[colspan] a:hover{color:var(--gold)}")

    # ---- the foot: the note and Billy's two pieces -------------------------
    A_(".sr-foot{display:grid;grid-template-columns:1fr minmax(0,52ch) 1fr;"
       "align-items:end;gap:2.4rem;width:100%;max-width:1040px;"
       "margin:5rem 0 0}")
    A_(".sr-foot img{display:block;width:auto;max-width:100%;height:auto;opacity:1;filter:brightness(.9)}")
    A_(".sr-foot img.sr-art-a{justify-self:start;width:188px}")  # 150x200
    A_(".sr-foot img.sr-art-b{justify-self:end;width:330px}")    # 284x262
    A_(".sr-note{text-align:left;font-size:11px;line-height:1.95;"
       "color:var(--dim);max-width:60ch}")
    A_(".sr-note b{display:block;margin:0 0 .9rem;font-weight:500;"
       "font-size:10px;letter-spacing:.32em;color:var(--gold)}")
    A_(".sr-note p{margin:0 0 .95rem;text-transform:none}")

    # ---- the standing links, a top bar that overlaps nothing ---------------
    A_(".sr-nav{position:fixed;left:0;right:0;top:0;z-index:44;"
       "text-align:center;padding:1.1rem 0 1.3rem;font-family:var(--mono);"
       "background:linear-gradient(to bottom,rgba(5,7,9,.94) 0%,"
       "rgba(5,7,9,.7) 62%,rgba(5,7,9,0) 100%);pointer-events:auto}")
    A_(".sr-nav a{display:inline-block;margin:0 13px;font-size:10px;"
       "letter-spacing:.3em;color:var(--dim);text-decoration:none}")
    A_(".sr-nav a:hover{color:var(--gold)}")

    # ---- narrower windows --------------------------------------------------
    A_("@media (max-width:1000px){.sr-foot{grid-template-columns:1fr;"
       "justify-items:center}.sr-art-a,.sr-art-b{justify-self:center}"
       "#content #body center>table{border-spacing:1rem 1.4rem}"
       "#content #body center>table td>a,"
       "#content #body center>table td>a>img{width:110px}"
       "#content #body center>table td>a{height:140px}"
       "#content #body center>table td>a>img{max-height:140px}}")

    return "\n".join(o) + "\n"


# --------------------------------------------------------------------------- #
# the paste                                                                   #
# --------------------------------------------------------------------------- #

def body(base, local, css_name="showroom.css", room=None):
    a = "assets/" if local else base + "assets/"
    o = []
    o.append('<link rel="stylesheet" href="%s">'
             % (css_name if local else base + css_name))
    o.append('<div class="sr-bg"><video src="%sroom-%s.mp4" autoplay loop '
             'muted playsinline></video></div>' % (a, room or ROOM))
    o.append('<div class="sr-head"><video src="%shead.mp4" autoplay loop '
             "muted playsinline></video></div>" % a)
    o.append('<u class="sr-paper"></u><u class="sr-grain"></u>'
             '<u class="sr-scan"></u><u class="sr-vig"></u>')
    o.append('<div class="sr-foot">')
    o.append('<img class="sr-art-a" src="%sdead-omni.png" alt="">' % a)
    o.append('<div class="sr-note"><b>ATTENTION</b>')
    for p in NOTE:
        o.append("<p>%s</p>" % esc(p))
    o.append("</div>")
    o.append('<img class="sr-art-b" src="%sblack-omni.png" alt="">' % a)
    o.append("</div>")
    o.append('<div class="sr-nav">')
    for label, href in NAV:
        o.append('<a href="%s">%s</a>' % (esc(href), label))
    o.append("</div>")
    return "".join(o)


# --------------------------------------------------------------------------- #
# the mock of the live page                                                   #
# --------------------------------------------------------------------------- #

FILTER_FORM = """<form method="get">
<input type="hidden" name="u" value="91195">
<div><label>Category</label><select class="input-small" name="cat">
<option>Any Category</option><option>Omni</option></select></div>
<div><label>Planet</label><select class="input-small" name="planet">
<option>Any Planet</option><option>Reiflem</option></select></div>
<div><label>Creatu</label><select class="input-small" name="petType">
<option>Any Creatu</option><option>Omni</option></select></div>
<div><label>Color</label><select class="input-small" name="color">
<option>Any Color</option><option>black</option></select></div>
 or <div><label>Name</label><input type="text" name="search"
 class="input-small" id="name_autocomplete"></div>
<input type="submit" class="btn btn-primary" value=" Filter ">
</form>"""


def pager_row(page):
    links = []
    for n in (1, 2, 3):
        links.append('<a href="/gallery/?u=91195&amp;page=%d" '
                     'style="font-size:15px;">%d</a>&nbsp;' % (n, n))
    links.append('<a href="/gallery/?u=91195&amp;page=%d" '
                 'style="font-size:15px;">NEXT</a>&nbsp;' % min(3, page + 1))
    links.append('<a href="/gallery/?u=91195&amp;page=3" '
                 'style="font-size:15px;">LAST</a>&nbsp;')
    return ('<tr><td style="padding:5px;" colspan="4">%s</td></tr>'
            % "".join(links))


def mock_table(rows, page):
    out = []
    for i in range(0, len(rows), 2):
        tds = []
        for j in (i, i + 1):
            if j >= len(rows):
                tds.append("<td></td><td></td>")
                continue
            path, name, gender, age, color = rows[j]
            pid = 1092134 + j + page * 100
            tds.append(
                '<td><a href="#" onclick="return Preview.showOptions(1,%d);">'
                '<img src="%s%s" border="0" style="width:110px;"></a></td>'
                '<td align="left"> Name:&nbsp;&nbsp;<b>%s</b><br> '
                "Gender:&nbsp;&nbsp;<b>%s</b><br> Age:&nbsp;&nbsp;<b>%d</b>"
                "<br> Color:&nbsp;&nbsp;<b>%s</b><br> "
                '<a href="#" onclick="return Preview.showOptions(1,%d);">'
                "View Detailed Info</a> </td>"
                % (pid, PET_BASE, path, esc(name), gender, age, color, pid))
        out.append("<tr>%s</tr>" % "".join(tds))
    out.append(pager_row(page))
    return '<table border="0" width="600">%s</table>' % "".join(out)


BG_KINDS = ["cathedral", "garden", "geode", "sky", "water", "void"]

SWITCH_CSS = (".sr-sw{position:fixed;right:12px;top:10px;z-index:999999999;"
              "font:9px/1 ui-monospace,monospace;letter-spacing:.26em}"
              ".sr-sw a{color:#9ab0a1;text-decoration:none;margin-left:11px}"
              ".sr-sw a:hover{color:#ffd741}")


def switcher(current):
    """Preview only. This never reaches the paste."""
    o = ['<div class="sr-sw">']
    for k in BG_KINDS + ["dead"]:
        f = "preview.html" if k == "cathedral" else "preview-bg-%s.html" % k
        mark = "[%s]" % k.upper() if k == current else k.upper()
        o.append('<a href="%s">%s</a>' % (f, mark))
    o.append("</div>")
    return "".join(o)


def preview_html(paste, rows, page, switch=""):
    return (
        '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>Showroom preview</title>"
        # a stand-in for the site's own css, so the hide rules and the
        # specificity battle are no easier here than they are live
        "<style>body{margin:0;background:#f3f1ea;color:#222;"
        "font:14px/1.5 Arial,sans-serif}"
        "#header,#main-navbar,#sidebar,#alerts,#breadcrumbs,#navigation,"
        "#footer_bg,#chatroom{background:#dcd8cc;padding:10px;margin:4px 0}"
        "div.wraper{background:#fff}#content #body{width:658px;margin:0 auto}"
        "h1{font:28px/1.2 Georgia,serif}table td{padding:4px}"
        ".input-small{border:1px solid #999;padding:3px}"
        ".btn{border:1px solid #666;background:#eee;padding:3px 8px}"
        + SWITCH_CSS + "</style></head><body>\n"
        '<div id="header">site header</div>\n<div class="wraper">\n'
        '<div id="main-navbar">site navbar</div>\n'
        '<div id="sidebar">site sidebar</div>\n'
        '<div id="alerts">site alerts</div>\n<div id="content">\n'
        '<div id="breadcrumbs">Home &rsaquo; Show Room</div>\n'
        '<div id="navigation">site navigation</div>\n<div id="body">\n'
        + FILTER_FORM + "\n<center>\n<h1>GRAVEYARD</h1>\n<p></p>\n"
        "<!-- ==== the paste starts here ==== -->\n" + paste
        + "\n<!-- ==== the paste ends here ==== -->\n<p></p>\n"
        + mock_table(rows, page)
        + '\n<form id="form1" method="post"></form>\n'
        "</center>\n</div>\n</div>\n</div>\n"
        '<div id="footer_bg">site footer</div>\n'
        '<div id="chatroom">site chat</div>\n' + switch + '\n</body></html>\n')


# --------------------------------------------------------------------------- #

def main():
    global REF
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default=REF)
    ap.add_argument("--no-bake", action="store_true",
                    help="reuse everything already in assets/ and only "
                         "re-emit the html and the stylesheets")
    args = ap.parse_args()
    REF = args.ref
    base = cdn()
    os.makedirs(ASSETS, exist_ok=True)

    A.B.RED, A.B.GOLD, _nr, _ng = A.B.sample_palette(A.B.PET_SRC)
    A.B.glyph_table(A.B.PET_NAME)

    if not args.no_bake:
        shutil.copyfile(os.path.join(ART, "IickB4f.mp4"),
                        os.path.join(ASSETS, "bg.mp4"))
        # every room, so the preview can offer the choice; the paste only
        # ever names one of them
        for k in BG_KINDS:
            shutil.copyfile(os.path.join(LITE, "rooms", "room-%s.mp4" % k),
                            os.path.join(ASSETS, "room-%s.mp4" % k))
            shutil.copyfile(
                os.path.join(LITE, "rooms", "poster-%s.webp" % k),
                os.path.join(ASSETS, "room-%s-poster.webp" % k))
        for stale in ("room.mp4", "room-poster.webp"):
            q = os.path.join(ASSETS, stale)
            if os.path.isfile(q):
                os.remove(q)
        for f in ("paper.webp", "grain.webp"):
            shutil.copyfile(os.path.join(INK, "assets", f),
                            os.path.join(ASSETS, f))
        for f in (FONT_WOFF, FONT_WOFF5, "IBM-Plex-Mono-LICENSE.txt"):
            shutil.copyfile(os.path.join(INK, "fonts", f),
                            os.path.join(ASSETS, f))
        for stale in ("cells.png",):
            if os.path.isfile(os.path.join(ASSETS, stale)):
                os.remove(os.path.join(ASSETS, stale))
        copy_art()
        tw, th = bake_title()
        print("title strip  : %s, %d x %d px" % (TITLE_WORD, tw, th))

    pets, missing = bake_pets(reuse=args.no_bake)
    globals()['bake_index'] = pets
    repad_pets()
    wall_tile()

    css = build_css(base, pets)
    open(os.path.join(HERE, "showroom.css"), "w", encoding="utf-8").write(css)
    local_css = build_css("", pets)
    open(os.path.join(HERE, "showroom-local.css"), "w",
         encoding="utf-8").write(local_css)

    paste = body(base, local=False)
    open(os.path.join(HERE, "showroom.html"), "w", encoding="utf-8").write(
        paste)

    rows = read_pets()
    lp = body("", local=True, css_name="showroom-local.css")
    for i, page in enumerate((1, 2, 3)):
        chunk = rows[i * 30:(i + 1) * 30]
        if not chunk:
            break
        name = "preview.html" if page == 1 else "preview-p%d.html" % page
        open(os.path.join(HERE, name), "w", encoding="utf-8").write(
            preview_html(lp, chunk, page, switcher(ROOM)))

    # THE BACKGROUND PICKER, preview only. One page per option, identical
    # in every other respect, with a plain-link switcher in the corner.
    first30 = rows[:30]
    for kind in BG_KINDS + ["dead"]:
        if kind == ROOM:
            continue
        wall = kind == "dead"
        k = ROOM if wall else kind
        css_k = build_css("", pets, room=k, wall=wall)
        cssf = "showroom-local-bg-%s.css" % kind
        open(os.path.join(HERE, cssf), "w", encoding="utf-8").write(css_k)
        p_ = body("", local=True, css_name=cssf, room=k)
        open(os.path.join(HERE, "preview-bg-%s.html" % kind), "w",
             encoding="utf-8").write(
                 preview_html(p_, first30, 1, switcher(kind)))
    print("bg options   : %s" % ", ".join(BG_KINDS + ["dead"]))

    pet_bytes = sum(os.path.getsize(os.path.join(PETS_OUT, f))
                    for f in os.listdir(PETS_OUT) if f.endswith(".webp"))
    first = (os.path.getsize(os.path.join(HERE, "showroom.css"))
             + sum(os.path.getsize(os.path.join(ASSETS, f))
                   for f in ("room-%s.mp4" % ROOM, "room-%s-poster.webp" % ROOM,
                             "head.mp4",
                             "paper.webp", "grain.webp", "dead-omni.png",
                             "black-omni.png", FONT_WOFF, FONT_WOFF5)))
    print("paste chars  : %d" % len(paste))
    print("css bytes    : %d"
          % os.path.getsize(os.path.join(HERE, "showroom.css")))
    print("pets bytes   : %d (%.2f MB, lazy per page)"
          % (pet_bytes, pet_bytes / 1048576.0))
    print("first load   : %d bytes (%.2f MB) + the page's own 30 pets"
          % (first, first / 1048576.0))
    print("preview      : preview.html, preview-p2.html, preview-p3.html")


if __name__ == "__main__":
    main()
