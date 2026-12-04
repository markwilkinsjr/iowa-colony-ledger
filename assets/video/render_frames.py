#!/usr/bin/env python3
"""Render the Iowa Colony video: 1920x1080 slides, Ken Burns motion, text panels.

Produces one still per scene plus alpha text panels, then ffmpeg assembles them
with crossfades and the narration track.
"""
import os, re, json, subprocess, math, shutil
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

BASE = "/home/markwilkinsjr/research/iowa_colony/video"
IMGDIR = "/home/markwilkinsjr/research/iowa_colony/images"
FRAMES = f"{BASE}/frames"
FF = os.path.expanduser("~/.local/bin/ffmpeg")
W, H = 1920, 1080
FPS = 30

FONT_DIR = "/mnt/c/Windows/Fonts"
SERIF = f"{FONT_DIR}/georgia.ttf"
SERIF_B = f"{FONT_DIR}/georgiab.ttf"
SERIF_I = f"{FONT_DIR}/georgiai.ttf"
SANS = f"{FONT_DIR}/arial.ttf"
SANS_B = f"{FONT_DIR}/arialbd.ttf"

# palette (dark, cinematic - matches the site accent)
BG = (18, 20, 26)
INK = (237, 238, 242)
INK_SOFT = (194, 199, 210)
DIM = (141, 148, 163)
FAINT = (106, 113, 128)
ACCENT = (232, 119, 94)
PAPER = (23, 26, 33)
LINE = (40, 44, 54)

os.makedirs(FRAMES, exist_ok=True)


def font(path, size):
    return ImageFont.truetype(path, size)


def wrap(draw, text, fnt, maxw):
    """Greedy word wrap to a pixel width."""
    words = text.split()
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if draw.textlength(trial, font=fnt) <= maxw or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def draw_para(draw, xy, text, fnt, fill, maxw, lh):
    x, y = xy
    for ln in wrap(draw, text, fnt, maxw):
        draw.text((x, y), ln, font=fnt, fill=fill)
        y += lh
    return y


def cover(img, tw, th):
    """Scale + center-crop an image to exactly fill tw x th."""
    iw, ih = img.size
    s = max(tw / iw, th / ih)
    img = img.resize((max(1, int(iw * s)), max(1, int(ih * s))), Image.LANCZOS)
    nw, nh = img.size
    left = (nw - tw) // 2
    top = (nh - th) // 2
    return img.crop((left, top, left + tw, top + th))


def photo_base(path, tint=0.62):
    """Photo as a darkened 1920x1080 background."""
    img = Image.open(path).convert("RGB")
    img = cover(img, W, H)
    img = ImageEnhance.Color(img).enhance(0.82)
    img = ImageEnhance.Brightness(img).enhance(tint)
    return img


def gradient_scrim(img, direction="left", strength=235, spread=0.62):
    """Composite a dark scrim so text stays legible over photos."""
    scrim = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(scrim)
    if direction == "left":
        for x in range(W):
            t = x / W
            v = (1 - t / spread) if t < spread else 0
            d.line([(x, 0), (x, H)], fill=int(strength * max(0.0, v) ** 1.4))
    else:  # bottom
        for y in range(H):
            t = y / H
            v = max(0.0, (t - (1 - spread)) / spread)
            d.line([(0, y), (W, y)], fill=int(strength * v ** 1.5))
    black = Image.new("RGB", (W, H), (10, 11, 15))
    return Image.composite(black, img, scrim)


def vignette(img, strength=0.55):
    mask = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mask)
    d.ellipse([-W * 0.28, -H * 0.42, W * 1.28, H * 1.42], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(180))
    dark = Image.new("RGB", (W, H), (8, 9, 13))
    inv = ImageOps_invert(mask)
    return Image.composite(img, Image.blend(img, dark, strength), inv)


def ImageOps_invert(mask):
    from PIL import ImageOps
    return ImageOps.invert(mask)


# ----------------------------------------------------------------- panels
def text_panel(lines_spec, align_right_edge=False):
    """Render an RGBA panel of text lines. Each spec = (text, font, fill, y, gap_after)."""
    pad = 70
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    maxw = 780
    x = W - maxw - pad if align_right_edge else pad
    y = 0
    for spec in lines_spec:
        if spec is None:
            y += 26
            continue
        txt, fnt, fill, extra = spec
        if extra.get("rule"):
            d.rectangle([x, y, x + 92, y + 4], fill=ACCENT)
            y += 26
            continue
        if extra.get("space"):
            y += extra["space"]
            continue
        if extra.get("para"):
            for ln in wrap(d, txt, fnt, maxw):
                d.text((x, y), ln, font=fnt, fill=fill)
                y += extra.get("lh", 46)
            continue
        d.text((x, y), txt, font=fnt, fill=fill)
        y += extra.get("lh", 0) or fnt.size + 12
    return img, y


def scene_chapter_bg(base, num, title, kicker=None):
    """Full-frame chapter card: dark, big roman numeral + section title."""
    img = base.copy()
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, H], fill=(14, 16, 21))
    # faint texture: soft radial glow
    glow = Image.new("L", (W, H), 0)
    gd = ImageDraw.Draw(glow)
    gd.ellipse([W * 0.55, -H * 0.35, W * 1.5, H * 1.1], fill=70)
    glow = glow.filter(ImageFilter.GaussianBlur(220))
    img = Image.composite(Image.new("RGB", (W, H), (32, 24, 26)), img, glow)
    d = ImageDraw.Draw(img)
    x = 150
    d.text((x, 300), num, font=font(SERIF_B, 200), fill=(48, 40, 44))
    d.text((x + 4, 520), title.upper(), font=font(SANS_B, 46), fill=INK)
    d.rectangle([x + 4, 600, x + 96, 604], fill=ACCENT)
    if kicker:
        d.text((x + 4, 640), kicker, font=font(SANS, 26), fill=DIM)
    return img


def build_credit_card(draw, y, text, maxw=760, x=150):
    """Small credit line under a photo."""
    d = ImageDraw.Draw(draw)
    d.text((x, y), text, font=font(SANS, 19), fill=(150, 156, 168))
    return y + 26


def make_data_card():
    """The demographics scene: race-shift bars + stat tiles."""
    img = Image.new("RGB", (W, H), (16, 18, 24))
    d = ImageDraw.Draw(img)
    x0 = 150
    d.text((x0, 110), "WHO ACTUALLY LIVES HERE NOW", font=font(SANS_B, 30), fill=ACCENT)
    d.text((x0, 165), "A town of 804 residents in 2000. A town of 12,891 today.",
           font=font(SERIF_I, 34), fill=INK_SOFT)
    d.rectangle([x0, 240, x0 + 96, 244], fill=ACCENT)

    # --- race shift bars
    d.text((x0, 310), "2000", font=font(SANS_B, 24), fill=DIM)
    bar_x = x0 + 150
    bar_w = 620
    yb = 318
    d.rectangle([bar_x, yb, bar_x + bar_w, yb + 34], fill=(34, 38, 48))
    w73 = int(bar_w * 0.7301)
    d.rectangle([bar_x, yb, bar_x + w73, yb + 34], fill=(208, 210, 216))
    d.rectangle([bar_x, yb - 34, bar_x + 18, yb - 16], fill=(208, 210, 216))
    d.text((bar_x + 30, yb - 39), "73.0% White", font=font(SANS, 25), fill=INK_SOFT)
    d.text((bar_x + 250, yb - 39), "6.7% African American", font=font(SANS, 25), fill=FAINT)

    d.text((x0, 452), "TODAY", font=font(SANS_B, 24), fill=DIM)
    yb = 460
    d.rectangle([bar_x, yb, bar_x + bar_w, yb + 34], fill=(34, 38, 48))
    ww = int(bar_w * (3661 / 12891))
    wb = int(bar_w * (5975 / 12891))
    d.rectangle([bar_x, yb, bar_x + ww, yb + 34], fill=(208, 210, 216))
    d.rectangle([bar_x + ww, yb, bar_x + ww + wb, yb + 34], fill=ACCENT)
    # legend below the bar (no overlapping labels inside narrow segments)
    ly = yb + 56
    d.rectangle([bar_x, ly, bar_x + 18, ly + 18], fill=(208, 210, 216))
    d.text((bar_x + 30, ly - 5), "3,661 White alone", font=font(SANS, 25), fill=INK_SOFT)
    d.rectangle([bar_x + 250, ly, bar_x + 268, ly + 18], fill=ACCENT)
    d.text((bar_x + 280, ly - 5), "5,975 Black alone", font=font(SANS, 25), fill=INK_SOFT)
    d.text((bar_x + 520, ly - 9), "+2,314", font=font(SANS_B, 30), fill=ACCENT)

    # --- stat tiles
    ty = 620
    tiles = [("12,891", "POPULATION"), ("$144,092", "MEDIAN HOUSEHOLD INCOME"),
             ("47.6%", "EARN $150K+"), ("$405,700", "MEDIAN HOME VALUE"),
             ("34.7", "MEDIAN AGE")]
    tw, gap = 300, 22
    for i, (n, l) in enumerate(tiles):
        tx = x0 + i * (tw + gap)
        if tx + tw > W - 100:
            break
        d.rectangle([tx, ty, tx + tw, ty + 148], fill=(24, 27, 34))
        d.rectangle([tx, ty, tx + 4, ty + 148], fill=ACCENT)
        d.text((tx + 26, ty + 30), n, font=font(SERIF_B, 46), fill=INK)
        for j, ln in enumerate(wrap(d, l, font(SANS, 17), tw - 50)):
            d.text((tx + 26, ty + 98 + j * 24), ln, font=font(SANS, 17), fill=DIM)

    d.text((x0, 828), "U.S. Census Bureau · American Community Survey 2024 five-year release",
           font=font(SANS, 20), fill=FAINT)
    d.text((x0, 863), "2000 figures: 73.01% White, 6.72% African American, 804 total residents.",
           font=font(SANS, 20), fill=FAINT)
    return img


def make_map_card():
    """The land scene: county map with the plat table."""
    import cairosvg
    svg = f"{IMGDIR}/Brazoria_County_IowaColony.svg"
    png = f"{BASE}/iowa_map.png"
    if not os.path.exists(png):
        cairosvg.svg2png(url=svg, write_to=png, output_width=1500)
    img = Image.new("RGB", (W, H), (16, 18, 24))
    from PIL import Image as _I
    mapimg = _I.open(png).convert("RGBA")
    # flatten onto white so the ESRI transparent background doesn't read as a black box
    flat = _I.new("RGBA", mapimg.size, (255, 255, 255, 255))
    flat.alpha_composite(mapimg)
    mapimg = flat.convert("RGB")
    mh = int(600 * mapimg.size[1] / mapimg.size[0])
    mapimg = mapimg.resize((600, mh), Image.LANCZOS)
    img.paste(mapimg, (150, 250))
    d2 = ImageDraw.Draw(img)
    d2.rectangle([150, 250, 150 + 600, 250 + mh], outline=(58, 63, 74), width=2)
    d = ImageDraw.Draw(img)
    d.text((120, 150), "THE LAND IS STILL BEING DRAWN", font=font(SANS_B, 30), fill=ACCENT)
    d.rectangle([120, 205, 216, 209], fill=ACCENT)

    # plat table
    tx = 960
    ty = 250
    d.text((tx, 150), "STERLING LAKES NORTH", font=font(SANS_B, 26), fill=INK)
    d.text((tx, 190), "Approved plats, City of Iowa Colony", font=font(SANS, 20), fill=DIM)
    rows = [("SECTION 4", "25.11 acres", "95 lots"), ("SECTION 5", "51.41 acres", "83 lots"),
            ("SECTION 7", "36.01 acres", "118 lots"), ("SECTION 8", "22.19 acres", "90 lots")]
    ry = ty
    for name, ac, lots in rows:
        d.rectangle([tx, ry, tx + 780, ry + 96], fill=(24, 27, 34))
        d.text((tx + 26, ry + 20), name, font=font(SANS_B, 24), fill=INK)
        d.text((tx + 26, ry + 55), ac, font=font(SANS, 22), fill=INK_SOFT)
        d.text((tx + 420, ry + 34), lots, font=font(SERIF_B, 30), fill=ACCENT)
        ry += 106
    d.text((tx, ry + 22), "Whole development: 500+ acres · 890+ homes",
           font=font(SERIF, 27), fill=INK)
    d.text((tx, ry + 62), "Plus Creekhaven — 950 acres, requesting flexible signage rules.",
           font=font(SANS, 20), fill=DIM)
    d.text((150, 1080 - 60), "Map: Brazoria County, Texas — City of Iowa Colony Planning & Zoning Commission records",
           font=font(SANS, 18), fill=(120, 126, 138))
    return img


def make_title_card():
    img = Image.new("RGB", (W, H), (14, 16, 21))
    d = ImageDraw.Draw(img)
    d.text((150, 250), "THE IOWA COLONY LEDGER", font=font(SANS_B, 26), fill=ACCENT)
    d.rectangle([150, 305, 246, 309], fill=ACCENT)
    d.text((150, 350), "Iowa Colony:", font=font(SERIF_B, 96), fill=INK)
    d.text((150, 460), "The Town That Kept", font=font(SERIF_B, 96), fill=INK)
    d.text((150, 570), "Building Itself", font=font(SERIF_B, 96), fill=INK)
    d.text((150, 720), "Twenty-seven residents in 1908. Twelve thousand now.",
           font=font(SERIF_I, 40), fill=INK_SOFT)
    d.text((150, 800), "Brazoria County, Texas", font=font(SANS, 24), fill=DIM)
    d.text((150, 960), "The Iowa Colony Ledger · Deal Making 10,000 Residual",
           font=font(SANS, 22), fill=FAINT)
    return img


def make_end_card():
    img = Image.new("RGB", (W, H), (14, 16, 21))
    d = ImageDraw.Draw(img)
    d.text((150, 380), "THE IOWA COLONY LEDGER", font=font(SANS_B, 26), fill=ACCENT)
    d.rectangle([150, 435, 246, 439], fill=ACCENT)
    d.text((150, 480), "Iowa Colony:", font=font(SERIF_B, 84), fill=INK)
    d.text((150, 580), "The Town That Kept Building Itself",
           font=font(SERIF_B, 84), fill=INK)
    d.text((150, 700), "Read the full feature, with sources:", font=font(SERIF_I, 34), fill=INK_SOFT)
    d.text((150, 750), "markwilkinsjr.github.io/iowa-colony-ledger",
           font=font(SANS_B, 30), fill=ACCENT)
    d.text((150, 850), "Deal Making 10,000 Residual", font=font(SANS, 24), fill=DIM)
    d.text((150, 890), "Every statistic sourced and dated. Census: ACS 2024 five-year release.",
           font=font(SANS, 20), fill=FAINT)
    return img


def make_photo_scene(photo_path, chapter_num, chapter_title, body_text, credit, side="right"):
    """Photo left/right with a text panel on the opposite side."""
    base = photo_base(photo_path)
    img = gradient_scrim(base, "left" if side == "right" else "right")
    img = vignette(img, 0.45)
    d = ImageDraw.Draw(img)
    px = 150 if side == "right" else W - 900
    d.text((px, 150), chapter_num, font=font(SERIF_B, 120), fill=(62, 52, 56))
    d.text((px, 290), chapter_title.upper(), font=font(SANS_B, 34), fill=INK)
    d.rectangle([px, 350, px + 88, 354], fill=ACCENT)
    y = draw_para(d, (px, 400), body_text, font(SERIF, 31), INK_SOFT, 700, 45)
    if credit:
        d.text((px, min(y + 30, H - 150)), credit, font=font(SANS, 19), fill=(146, 152, 164))
    return img


def make_cold_open():
    img = Image.new("RGB", (W, H), (14, 16, 21))
    d = ImageDraw.Draw(img)
    d.text((150, 300), "TWENTY-SEVEN RESIDENTS IN 1908.", font=font(SANS_B, 44), fill=ACCENT)
    d.text((150, 380), "TWELVE THOUSAND NOW.", font=font(SANS_B, 44), fill=ACCENT)
    d.rectangle([150, 470, 246, 474], fill=ACCENT)
    d.text((150, 520), "This is Iowa Colony, Texas —", font=font(SERIF, 52), fill=INK)
    d.text((150, 595), "a town on Highway 288, twenty-two miles", font=font(SERIF, 52), fill=INK)
    d.text((150, 670), "south of downtown Houston.", font=font(SERIF, 52), fill=INK)
    d.text((150, 830), "And this is the story of how it kept building itself.",
           font=font(SERIF_I, 40), fill=INK_SOFT)
    return img
