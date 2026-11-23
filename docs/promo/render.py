#!/usr/bin/env python3
"""Render the Hold On promo video.

Everything is drawn with Pillow and encoded with ffmpeg, so the result is
reproducible from this file alone:

    python docs/promo/render.py            # frames + hold-on-promo.mp4
    python docs/promo/render.py --poster   # also writes hold-on-poster.png

Requires: Pillow, ffmpeg on PATH, Microsoft YaHei (Windows) or a fallback
CJK font. Frames are rendered at 2x and downscaled for clean edges.
"""

from __future__ import annotations

import math
import os
import shutil
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

W, H = 1920, 1080
SS = 1                     # native resolution: fast frames
FPS = 30
DURATION = 28.6
FRAMES = int(DURATION * FPS)

HERE = os.path.dirname(os.path.abspath(__file__))
FRAME_DIR = os.path.join(HERE, "frames")
VIDEO_PATH = os.path.join(HERE, "hold-on-promo.mp4")
POSTER_PATH = os.path.join(HERE, "hold-on-poster.png")

FONT_FILES = {
    "zh": [r"C:/Windows/Fonts/msyh.ttc", r"C:/Windows/Fonts/msyhbd.ttc"],
    "zh-bold": [r"C:/Windows/Fonts/msyhbd.ttc", r"C:/Windows/Fonts/msyh.ttc"],
    "latin": [r"C:/Windows/Fonts/segoeuib.ttf", r"C:/Windows/Fonts/msyhbd.ttc"],
}

# Palette, aligned with the plugin's own tokens.
BG_TOP = (26, 27, 32)
BG_BOTTOM = (12, 13, 16)
CARD = (34, 35, 41)
CARD_EDGE = (58, 60, 68)
TEXT = (242, 243, 245)
MUTED = (150, 155, 164)
DIM = (110, 114, 122)
ACCENT = (57, 100, 254)
ACCENT_SOFT = (57, 100, 254, 46)
TRACK = (60, 62, 70)
WARN = (255, 106, 106)

CAPTION_Y = 928

# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def s(value: float) -> int:
    """Scale a base-resolution coordinate to the supersampled canvas."""
    return int(round(value * SS))


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def ease_out(value: float) -> float:
    value = clamp(value)
    return 1 - (1 - value) ** 3


def ease_in_out(value: float) -> float:
    value = clamp(value)
    return 4 * value ** 3 if value < 0.5 else 1 - (-2 * value + 2) ** 3 / 2


_font_cache: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def font(kind: str, size: float) -> ImageFont.FreeTypeFont:
    key = (kind, s(size))
    if key not in _font_cache:
        for path in FONT_FILES[kind]:
            if os.path.exists(path):
                _font_cache[key] = ImageFont.truetype(path, s(size), index=0)
                break
        else:
            _font_cache[key] = ImageFont.load_default(size=s(size))
    return _font_cache[key]


def text(draw: ImageDraw.ImageDraw, xy, value: str, size: float, color, *,
         kind: str = "zh", anchor: str = "mm", tracking: float = 0.0,
         alpha: float = 1.0) -> None:
    if alpha <= 0.01:
        return
    fill = (color[0], color[1], color[2], int(color[3] * alpha if len(color) > 3 else 255 * alpha))
    f = font(kind, size)
    if tracking <= 0:
        draw.text((s(xy[0]), s(xy[1])), value, font=f, fill=fill, anchor=anchor)
        return
    # Manual letter spacing: draw glyph by glyph around the anchor point.
    widths = [draw.textlength(ch, font=f) for ch in value]
    total = sum(widths) + tracking * (len(value) - 1)
    x = s(xy[0]) - total / 2 if anchor == "mm" else s(xy[0])
    for ch, width in zip(value, widths):
        draw.text((x, s(xy[1])), ch, font=f, fill=fill, anchor="lm")
        x += width + tracking


def rounded(draw, box, radius, fill=None, outline=None, width=1):
    draw.rounded_rectangle(
        [s(box[0]), s(box[1]), s(box[2]), s(box[3])],
        radius=s(radius), fill=fill, outline=outline, width=s(width),
    )


def circle(draw, center, radius, fill=None, outline=None, width=1):
    cx, cy, r = s(center[0]), s(center[1]), s(radius)
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill, outline=outline, width=s(width))


def line(draw, points, color, width, joint="curve"):
    draw.line([(s(x), s(y)) for x, y in points], fill=color, width=s(width), joint=joint)


def ring(draw, center, radius, width, progress, color=ACCENT, track=TRACK, start=-90):
    """Progress ring with rounded caps."""
    circle(draw, center, radius, outline=track, width=width)
    if progress <= 0:
        return
    end = start + 360 * clamp(progress)
    box = [s(center[0] - radius), s(center[1] - radius),
           s(center[0] + radius), s(center[1] + radius)]
    draw.arc(box, start=start, end=end, fill=color, width=s(width))
    for angle in (start, end):
        rad = math.radians(angle)
        cx = center[0] + radius * math.cos(rad)
        cy = center[1] + radius * math.sin(rad)
        circle(draw, (cx, cy), width / 2, fill=color)


def send_arrow(draw, center, size, color=(255, 255, 255, 255), width=5):
    cx, cy = center
    line(draw, [(cx, cy + size / 2), (cx, cy - size / 2)], color, width)
    line(draw, [(cx - size / 2, cy - size / 6), (cx, cy - size / 2), (cx + size / 2, cy - size / 6)],
         color, width)


# ---------------------------------------------------------------------------
# Background and shared props
# ---------------------------------------------------------------------------


def build_background() -> Image.Image:
    img = Image.new("RGB", (s(W), s(H)), BG_BOTTOM)
    draw = ImageDraw.Draw(img)
    for y in range(s(H)):
        t = y / max(1, s(H) - 1)
        color = tuple(int(BG_TOP[i] * (1 - t) + BG_BOTTOM[i] * t) for i in range(3))
        draw.line([(0, y), (s(W), y)], fill=color)

    # Soft radial accent; stacked low-alpha ellipses give a falloff that
    # reaches zero at the edges, so no bounding box is ever visible.
    radius = s(720)
    pad = s(140)
    glow = Image.new("RGBA", (radius * 2 + pad * 2, radius * 2 + pad * 2), (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow)
    centre = radius + pad
    steps = 90
    for i in range(steps):
        r = radius * (1 - i / steps)
        glow_draw.ellipse([centre - r, centre - r, centre + r, centre + r],
                          fill=(57, 100, 254, 2))
    glow = glow.filter(ImageFilter.GaussianBlur(s(26)))
    base = img.convert("RGBA")
    base.alpha_composite(glow, (s(960) - centre, s(320) - centre))
    return base


def build_card_shadow(w: float, h: float, radius: float) -> Image.Image:
    pad = 90
    layer = Image.new("RGBA", (s(w + pad * 2), s(h + pad * 2)), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle(
        [s(pad), s(pad), s(pad + w), s(pad + h)],
        radius=s(radius), fill=(0, 0, 0, 150),
    )
    return layer.filter(ImageFilter.GaussianBlur(s(34)))


BACKGROUND = None
CARD_SHADOW = None


def init_assets():
    global BACKGROUND, CARD_SHADOW
    BACKGROUND = build_background()
    CARD_SHADOW = build_card_shadow(1180, 255, 30)


# ---------------------------------------------------------------------------
# Reusable pieces
# ---------------------------------------------------------------------------


CARD_BOX = (370, 415, 1550, 670)
CARD_PAD = 42
SEND_CENTER = (1484, 612)


def draw_composer(base: Image.Image, draft: str, *, bar: float | None = None,
                  ring_value: float | None = None, warn: float = 0.0,
                  dim: float = 0.0, scale: float = 1.0,
                  caret: float = 0.0) -> None:
    shadow = CARD_SHADOW
    offset = 90
    ox = s(CARD_BOX[0] - offset)
    oy = s(CARD_BOX[1] - offset)
    if dim:
        shadow = shadow.copy()
        shadow.putalpha(shadow.getchannel("A").point(lambda v: int(v * (1 - dim * 0.5))))
    base.alpha_composite(shadow, (ox, oy))

    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    rounded(draw, CARD_BOX, 30, fill=(CARD[0], CARD[1], CARD[2], 255),
            outline=CARD_EDGE, width=1)
    if warn > 0:
        rounded(draw, CARD_BOX, 30, outline=(WARN[0], WARN[1], WARN[2], int(230 * warn)), width=3)

    text(draw, (CARD_BOX[0] + CARD_PAD, CARD_BOX[1] + 62), draft, 30,
         (234, 236, 240, 255), anchor="lm")
    if caret > 0:
        caret_w = draw.textlength(draft, font=font("zh", 30)) if draft else 0
        cx = CARD_BOX[0] + CARD_PAD + caret_w + 2
        cy = CARD_BOX[1] + 62
        draw.rounded_rectangle([cx, cy - 21, cx + 3, cy + 21], radius=2,
                               fill=(232, 234, 239, int(210 * caret)))

    row_y = CARD_BOX[3] - 46
    circle(draw, (CARD_BOX[0] + CARD_PAD + 4, row_y), 17, outline=(120, 124, 132), width=2)
    line(draw, [(CARD_BOX[0] + CARD_PAD - 4, row_y), (CARD_BOX[0] + CARD_PAD + 12, row_y)],
         (150, 154, 162), 2)
    line(draw, [(CARD_BOX[0] + CARD_PAD + 4, row_y - 8), (CARD_BOX[0] + CARD_PAD + 4, row_y + 8)],
         (150, 154, 162), 2)

    rounded(draw, (CARD_BOX[0] + 78, row_y - 18, CARD_BOX[0] + 208, row_y + 18), 18,
            fill=(44, 46, 53), outline=(70, 72, 80), width=1)
    text(draw, ((CARD_BOX[0] + 143), row_y), "完全权限", 21, (200, 203, 210), anchor="mm")

    text(draw, (SEND_CENTER[0] - 210, row_y), "DeepSeek-V4.1-Flash", 23, MUTED, anchor="rm")

    circle(draw, SEND_CENTER, 31, fill=ACCENT)
    send_arrow(draw, (SEND_CENTER[0], SEND_CENTER[1]), 26,
               (255, 255, 255, 255), 5)
    if ring_value is not None and ring_value > 0:
        ring(draw, SEND_CENTER, 42, 4, ring_value, ACCENT, (76, 78, 86, 150))

    if bar is not None:
        bx0 = CARD_BOX[0] + 40
        bx1 = CARD_BOX[2] - 40
        by = CARD_BOX[3] - 16
        rounded(draw, (bx0, by - 3, bx1, by + 3), 3, fill=(56, 58, 66))
        width = max(7, (bx1 - bx0) * clamp(bar))
        rounded(draw, (bx0, by - 3, bx0 + width, by + 3), 3, fill=ACCENT)

    if dim:
        layer.putalpha(layer.getchannel("A").point(lambda v: int(v * (1 - dim))))
    base.alpha_composite(layer)


def draw_keycap(base: Image.Image, pressed: float, glow: float = 0.0, *,
                 label: str = "按住不放", center=(960, 232)) -> None:
    cx, cy = center
    w, h = 210, 118
    if glow > 0:
        halo = Image.new("RGBA", (s(w + 120), s(h + 120)), (0, 0, 0, 0))
        hd = ImageDraw.Draw(halo)
        hd.rounded_rectangle([s(60), s(60), s(60 + w), s(60 + h)], radius=s(24),
                             fill=(57, 100, 254, int(110 * glow)))
        halo = halo.filter(ImageFilter.GaussianBlur(s(26)))
        base.alpha_composite(halo, (s(cx - w / 2 - 60), s(cy - h / 2 - 60)))

    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    dy = 7 * pressed
    rounded(draw, (cx - w / 2, cy - h / 2 + dy, cx + w / 2, cy + h / 2 + dy), 22,
            fill=(48, 50, 58) if pressed < 0.5 else (39, 41, 48),
            outline=(92, 95, 104) if pressed < 0.5 else (57, 100, 254), width=2)
    text(draw, (cx, cy - 12 + dy), "Enter", 34, (238, 240, 244), kind="latin")
    text(draw, (cx, cy + 28 + dy), label, 18, (146, 151, 160))
    base.alpha_composite(layer)


def draw_bubble(base: Image.Image, progress: float, alpha: float, label: str,
               *, x: float = 960) -> None:
    if alpha <= 0:
        return
    y = 430 - 300 * ease_out(progress)
    w, h = 540, 92
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    rounded(draw, (x - w / 2, y - h / 2, x + w / 2, y + h / 2), 22,
            fill=(48, 50, 58, 255), outline=(80, 83, 92, 255), width=1)
    text(draw, (x, y), label, 26, (222, 225, 231), alpha=alpha)
    layer.putalpha(layer.getchannel("A").point(lambda v: int(v * alpha)))
    base.alpha_composite(layer)


def draw_cursor(base: Image.Image, pos, pressed: float, alpha: float = 1.0) -> None:
    if alpha <= 0:
        return
    x, y = pos
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    r = 10 + 2 * pressed
    circle(draw, (x + 2, y + 3), r + 2, fill=(0, 0, 0, 90))
    circle(draw, (x, y), r, fill=(255, 255, 255, 255), outline=(30, 31, 36, 255), width=3)
    layer.putalpha(layer.getchannel("A").point(lambda v: int(v * alpha)))
    base.alpha_composite(layer)


def draw_caption(base: Image.Image, label: str, alpha: float, *, y: float = CAPTION_Y,
                 size: float = 38, color=TEXT) -> None:
    if alpha <= 0:
        return
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    text(draw, (960, y), label, size, color)
    layer.putalpha(layer.getchannel("A").point(lambda v: int(v * alpha)))
    base.alpha_composite(layer)


def draw_pill(base: Image.Image, label: str, alpha: float, *, center=(960, 700),
              tone=ACCENT) -> None:
    if alpha <= 0:
        return
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    tw = draw.textlength(label, font=font("zh", 24)) / SS
    w = tw + 64
    rounded(draw, (center[0] - w / 2, center[1] - 24, center[0] + w / 2, center[1] + 24), 24,
            fill=(tone[0], tone[1], tone[2], 44), outline=(tone[0], tone[1], tone[2], 120), width=1)
    text(draw, center, label, 24, (226, 229, 236))
    layer.putalpha(layer.getchannel("A").point(lambda v: int(v * alpha)))
    base.alpha_composite(layer)


# ---------------------------------------------------------------------------
# Scenes
# ---------------------------------------------------------------------------


def scene_intro(base: Image.Image, t: float) -> None:
    progress = ease_out((t - 0.35) / 1.0)
    ring(base_draw := ImageDraw.Draw(base), (960, 430), 108, 16, progress, ACCENT, (70, 72, 80, 150))
    cx, cy = 960, 430
    line(base_draw, [(cx, cy + 52), (cx, cy - 52)], (255, 255, 255, 255), 12)
    line(base_draw, [(cx - 30, cy - 22), (cx, cy - 52), (cx + 30, cy - 22)],
         (255, 255, 255, 255), 12)

    title_alpha = clamp((t - 0.8) / 0.5)
    dy = 26 * (1 - ease_out((t - 0.8) / 0.6))
    text(base_draw, (960, 626 + dy), "按住再说", 104, TEXT, kind="zh-bold", alpha=title_alpha)
    text(base_draw, (960, 716 + dy * 0.5), "Hold On", 36, MUTED, kind="latin",
         tracking=9, alpha=clamp((t - 1.05) / 0.5))
    text(base_draw, (960, 780 + dy * 0.3), "长按发送 · 防误发", 30, DIM,
         alpha=clamp((t - 1.3) / 0.5))
    text(base_draw, (960, 1000), "DSH Web Plugin · MIT", 22, (96, 100, 108),
         alpha=clamp((t - 1.6) / 0.5) * 0.9)


def typed(value: str, t: float, start: float, per_char: float) -> str:
    if t < start:
        return ""
    count = int((t - start) / per_char) + 1
    return value[: max(0, min(len(value), count))]


def scene_problem(base: Image.Image, t: float) -> None:
    first = "帮我把这个接口重构一下，再补上测试"
    second = "第一，接口先拆开，再补上测试"

    if t < 6.2:
        draft = typed(first, t, 3.45, 0.105)
        blink = 0.5 + 0.5 * (1 if int(t * 2.2) % 2 else 0)
        caret = clamp((t - 3.45) / 0.2) * blink * (1 - clamp((t - 5.45) / 0.12))
        warn = clamp((t - 5.5) / 0.12) * (1 - clamp((t - 5.95) / 0.45))
    elif t < 6.65:
        draft = ""
        caret = 0.0
        warn = 0.0
    else:
        sent = t >= 8.12
        draft = "" if sent else typed(second, t, 6.65, 0.115)
        idle = 1 - clamp((t - 7.9) / 0.15)
        caret = 0.0 if sent else clamp((t - 6.65) / 0.2) * (0.5 + 0.5 * (1 if int(t * 2.2) % 2 else 0)) * idle
        warn = clamp((t - 8.0) / 0.12) * (1 - clamp((t - 8.45) / 0.45))

    draw_composer(base, draft, warn=warn, caret=caret)

    pressed = 0.0
    glow = 0.0
    if 5.5 <= t < 5.72:
        pressed = clamp((t - 5.5) / 0.07)
        glow = clamp((t - 5.46) / 0.2) * (1 - clamp((t - 6.1) / 0.5))
    elif 8.0 <= t < 8.22:
        pressed = clamp((t - 8.0) / 0.07)
        glow = clamp((t - 7.96) / 0.2) * (1 - clamp((t - 8.6) / 0.5))
    label = "误按" if t < 6.6 else "想换行"
    draw_keycap(base, pressed, glow=glow, label=label, center=(660, 232))

    if t >= 5.62:
        draw_bubble(base, (t - 5.62) / 0.6,
                    clamp((t - 5.62) / 0.22) * (1 - clamp((t - 6.35) / 0.4)),
                    "帮我把这个接口重构一下…", x=1370)
    if t >= 8.12:
        draw_bubble(base, (t - 8.12) / 0.6,
                    clamp((t - 8.12) / 0.22) * (1 - clamp((t - 8.9) / 0.4)),
                    "第一，接口先拆开…", x=1370)

    draw_caption(base, "误按一次 Enter，半成品就发出去了",
                 clamp((t - 5.55) / 0.35) * (1 - clamp((t - 6.95) / 0.4)))
    draw_caption(base, "想换行，却按了 Enter，也直接发了",
                 clamp((t - 8.05) / 0.35) * (1 - clamp((t - 9.4) / 0.35)))


def scene_hold_enter(base: Image.Image, t: float) -> None:
    t_hold1, t_send, t_hold2, t_cancel = 9.95, 10.65, 12.05, 12.42
    bar = 0.0
    pressed = 0.0
    if t_hold1 <= t < t_send:
        bar = clamp((t - t_hold1) / 0.7)
        pressed = 1.0
    elif t_send <= t < t_hold2:
        bar = 1.0
    elif t_hold2 <= t < t_cancel:
        bar = clamp((t - t_hold2) / 0.7)
        pressed = 1.0
    elif t_cancel <= t < 13.9:
        bar = clamp(1 - (t - t_cancel) / 0.18) * clamp((t_cancel - t_hold2) / 0.7)

    draw_composer(base, "帮我把这个接口重构一下，再补上测试", bar=bar)
    draw_keycap(base, pressed, glow=clamp((t - t_hold1) / 0.2) * clamp(bar * 3))
    if t_send <= t < 11.65:
        draw_bubble(base, (t - t_send) / 0.5,
                    clamp((t - t_send) / 0.2) * (1 - clamp((t - 11.25) / 0.4)),
                    "帮我把这个接口重构一下…")
    draw_pill(base, "已取消", clamp((t - t_cancel) / 0.2) * (1 - clamp((t - 13.4) / 0.4)),
              center=(960, 700), tone=(110, 114, 122))
    first = clamp((t - 9.75) / 0.35) * (1 - clamp((t - 11.55) / 0.4))
    second = clamp((t - 11.95) / 0.35) * (1 - clamp((t - 13.95) / 0.4))
    draw_caption(base, "按住 Enter，进度走满才发送", first)
    draw_caption(base, "中途松手，就什么都不会发生", second)


def scene_click(base: Image.Image, t: float) -> None:
    start = (1230, 800)
    target = (SEND_CENTER[0], SEND_CENTER[1])
    move = ease_out((t - 14.6) / 0.4)
    pos = (start[0] + (target[0] - start[0]) * move, start[1] + (target[1] - start[1]) * move)
    pressed = 1.0 if 15.0 <= t < 15.75 else 0.0
    ring_value = None
    if 15.0 <= t < 15.7:
        ring_value = clamp((t - 15.0) / 0.7)
    elif 15.7 <= t < 16.25:
        ring_value = 1.0

    draw_composer(base, "把这段文案再改得口语一点", ring_value=ring_value)
    if t >= 15.7:
        draw_bubble(base, (t - 15.7) / 0.5,
                    clamp((t - 15.7) / 0.2) * (1 - clamp((t - 16.4) / 0.4)),
                    "把这段文案再改得口语一点")
    draw_cursor(base, pos, pressed, alpha=1 - clamp((t - 15.05) / 0.3))
    draw_caption(base, "点发送，也要按住", clamp((t - 15.05) / 0.3) * (1 - clamp((t - 16.7) / 0.4)))

    tap = 17.0
    if t >= tap:
        pulse = clamp((t - tap) / 0.18)
        circle(ImageDraw.Draw(base), SEND_CENTER, 34 + 28 * pulse,
               outline=(150, 154, 162, int(160 * (1 - pulse))), width=3)
    draw_caption(base, "点一下，不会发", clamp((t - 17.0) / 0.3) * (1 - clamp((t - 18.35) / 0.3)))


def scene_settings(base: Image.Image, t: float) -> None:
    panel = (520, 160, 1480, 880)
    dim = Image.new("RGBA", base.size, (0, 0, 0, 0))
    dim_draw = ImageDraw.Draw(dim)
    dim_draw.rectangle([0, 0, base.width, base.height], fill=(0, 0, 0, 110))
    base.alpha_composite(dim)

    enter = ease_out((t - 18.75) / 0.45)
    leave = 1 - clamp((t - 23.15) / 0.4)
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    rounded(draw, panel, 26, fill=(30, 31, 37, 255), outline=(58, 60, 68, 255), width=1)
    text(draw, (panel[0] + 52, panel[1] + 58), "设置", 28, TEXT, kind="zh-bold", anchor="lm")
    cross = (panel[2] - 62, panel[1] + 58)
    line(draw, [(cross[0] - 9, cross[1] - 9), (cross[0] + 9, cross[1] + 9)], (150, 155, 164), 2)
    line(draw, [(cross[0] - 9, cross[1] + 9), (cross[0] + 9, cross[1] - 9)], (150, 155, 164), 2)

    # Only this plugin's own section is listed: the video should not reveal
    # which other pages the viewer's Settings dialog happens to contain.
    text(draw, (panel[0] + 56, panel[1] + 106), "插件", 17, DIM, anchor="lm")
    y = panel[1] + 148
    rounded(draw, (panel[0] + 34, y - 22, panel[0] + 300, y + 22), 12,
            fill=(57, 100, 254, 34), outline=(57, 100, 254, 90), width=1)
    text(draw, (panel[0] + 56, y), "按住再说", 22, (238, 240, 246), anchor="lm")

    right = panel[0] + 336
    text(draw, (right, panel[1] + 70), "按住再说", 34, TEXT, kind="zh-bold", anchor="lm")
    text(draw, (right, panel[1] + 122),
         "发送和停止都需要按住：进度走满才执行，", 21, DIM, anchor="lm")
    text(draw, (right, panel[1] + 154), "避免误触和误按。", 21, DIM, anchor="lm")

    preview = (right, panel[1] + 190, panel[2] - 40, panel[1] + 330)
    rounded(draw, preview, 18, fill=(36, 37, 43, 255), outline=(60, 62, 70, 255), width=1)
    text(draw, (preview[0] + 26, preview[1] + 48), "把这段文案再改得口语一点", 21, (226, 229, 235), anchor="lm")
    loop = ((t - 19.4) % 1.6) / 1.05
    bx0, bx1 = preview[0] + 26, preview[2] - 120
    by = preview[3] - 42
    rounded(draw, (bx0, by - 3, bx1, by + 3), 3, fill=(56, 58, 66))
    rounded(draw, (bx0, by - 3, bx0 + max(7, (bx1 - bx0) * clamp(loop)), by + 3), 3, fill=ACCENT)
    ring(draw, (preview[2] - 62, preview[1] + 70), 22, 4, clamp(loop) if loop <= 1 else 1,
         ACCENT, (70, 72, 80, 255))
    circle(draw, (preview[2] - 62, preview[1] + 70), 13, fill=ACCENT)
    send_arrow(draw, (preview[2] - 62, preview[1] + 70), 12, (255, 255, 255, 255), 3)

    row_y = panel[1] + 370
    text(draw, (right, row_y), "需要长按", 22, TEXT, anchor="lm")
    rounded(draw, (panel[2] - 116, row_y - 15, panel[2] - 52, row_y + 15), 15, fill=ACCENT)
    circle(draw, (panel[2] - 67, row_y), 11, fill=(255, 255, 255))

    row_y += 62
    text(draw, (right, row_y), "Enter 键", 22, TEXT, anchor="lm")
    options = ["条", "环", "两者", "无"]
    selected = 1
    x = right + 150
    for index, option in enumerate(options):
        w = 58 if index < 2 else (78 if index == 2 else 52)
        on = index == selected
        rounded(draw, (x, row_y - 17, x + w, row_y + 17), 10,
                fill=(57, 100, 254, 60) if on else (44, 46, 53),
                outline=(57, 100, 254, 140) if on else (66, 68, 76), width=1)
        text(draw, (x + w / 2, row_y), option, 20, (240, 242, 246) if on else (170, 174, 182))
        x += w + 10

    row_y += 56
    text(draw, (right, row_y), "发送按钮", 22, TEXT, anchor="lm")
    x = right + 150
    for index, option in enumerate(options):
        w = 58 if index < 2 else (78 if index == 2 else 52)
        on = index == 1
        rounded(draw, (x, row_y - 17, x + w, row_y + 17), 10,
                fill=(57, 100, 254, 60) if on else (44, 46, 53),
                outline=(57, 100, 254, 140) if on else (66, 68, 76), width=1)
        text(draw, (x + w / 2, row_y), option, 20, (240, 242, 246) if on else (170, 174, 182))
        x += w + 10

    row_y += 60
    text(draw, (right, row_y), "长按时长", 22, TEXT, anchor="lm")
    track_x0, track_x1 = right + 150, panel[2] - 150
    rounded(draw, (track_x0, row_y - 3, track_x1, row_y + 3), 3, fill=(60, 62, 70))
    knob = 0.19 + 0.25 * ease_in_out((t - 20.35) / 0.9)
    rounded(draw, (track_x0, row_y - 3, track_x0 + (track_x1 - track_x0) * knob, row_y + 3), 3, fill=ACCENT)
    circle(draw, (track_x0 + (track_x1 - track_x0) * knob, row_y), 11, fill=(255, 255, 255))
    label_old = 1 - clamp((t - 21.2) / 0.25)
    label_new = clamp((t - 21.2) / 0.25)
    text(draw, (panel[2] - 54, row_y), "0.70 秒", 20, MUTED, anchor="rm", alpha=label_old)
    text(draw, (panel[2] - 54, row_y), "1.40 秒", 20, MUTED, anchor="rm", alpha=label_new)

    layer.putalpha(layer.getchannel("A").point(lambda v: int(v * enter * leave)))
    base.alpha_composite(layer)
    draw_caption(base, "时长、样式，随你调",
                 clamp((t - 19.5) / 0.4) * (1 - clamp((t - 22.7) / 0.4)))


def scene_outro(base: Image.Image, t: float) -> None:
    draw = ImageDraw.Draw(base)
    ring(draw, (960, 392), 66, 11, ease_out((t - 23.85) / 0.7), ACCENT, (70, 72, 80, 150))
    line(draw, [(960, 424), (960, 368)], (255, 255, 255, 255), 8)
    line(draw, [(940, 386), (960, 368), (980, 386)], (255, 255, 255, 255), 8)

    text(draw, (960, 546), "按住再说", 70, TEXT, kind="zh-bold", alpha=clamp((t - 24.1) / 0.4))
    text(draw, (960, 606), "HOLD ON", 26, MUTED, kind="latin", tracking=8, alpha=clamp((t - 24.2) / 0.4))
    text(draw, (960, 660), "长按发送 · 防误发", 24, DIM, alpha=clamp((t - 24.3) / 0.4))

    chip = (600, 730, 1320, 802)
    rounded(draw, chip, 22, fill=(26, 27, 33, 255), outline=(60, 62, 70, 255), width=1)
    text(draw, (960, 766), "github.com/hhz-or/dsh-hold-on", 27, (216, 220, 228), kind="latin",
         alpha=clamp((t - 24.4) / 0.4))
    text(draw, (960, 862), "MIT · DeepSeek Harness Web 插件", 21, (120, 124, 132),
         alpha=clamp((t - 24.6) / 0.4))
    text(draw, (960, 908), "设置 → 按住再说", 21, (120, 124, 132), alpha=clamp((t - 24.8) / 0.4))


SCENES = [
    (0.0, 3.2, scene_intro),
    (3.2, 9.6, scene_problem),
    (9.6, 14.4, scene_hold_enter),
    (14.4, 18.6, scene_click),
    (18.6, 23.6, scene_settings),
    (23.6, 28.6, scene_outro),
]

BOUNDARIES = [3.2, 9.6, 14.4, 18.6, 23.6, 28.6]


def frame_at(t: float) -> Image.Image:
    base = BACKGROUND.copy()
    for begin, end, draw_scene in SCENES:
        if begin <= t < end or (draw_scene is scene_outro and t >= begin):
            draw_scene(base, t)
            break

    fade = 0.0
    for boundary in BOUNDARIES:
        if abs(t - boundary) < 0.25:
            fade = max(fade, 1 - abs(t - boundary) / 0.25)
    if t > DURATION - 0.7:
        fade = max(fade, clamp((t - (DURATION - 0.7)) / 0.6))
    if fade > 0:
        overlay = Image.new("RGBA", base.size, (0, 0, 0, int(255 * fade)))
        base.alpha_composite(overlay)

    image = base.convert("RGB")
    if SS != 1:
        image = image.resize((W, H), Image.LANCZOS)
    return image


def _render_range(start: int, end: int) -> None:
    for index in range(start, end):
        frame_at(index / FPS).save(os.path.join(FRAME_DIR, f"{index:05d}.jpg"),
                                   quality=92, subsampling=0)


def render_frames() -> None:
    if os.path.isdir(FRAME_DIR):
        shutil.rmtree(FRAME_DIR)
    os.makedirs(FRAME_DIR)

    workers = min(12, max(1, os.cpu_count() or 4))
    chunk = math.ceil(FRAMES / workers)
    jobs = []
    for worker in range(workers):
        start = worker * chunk
        end = min(FRAMES, start + chunk)
        if start >= end:
            break
        jobs.append(subprocess.Popen(
            [sys.executable, os.path.abspath(__file__), "--worker", str(start), str(end)],
            stdout=subprocess.DEVNULL,
        ))
    codes = [job.wait() for job in jobs]
    if any(code != 0 for code in codes):
        raise SystemExit("frame worker failed")

def build_audio() -> str:
    path = os.path.join(HERE, "score.wav")
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", "sine=f=196:d=28.6",
            "-f", "lavfi", "-i", "sine=f=247:d=28.6",
            "-f", "lavfi", "-i", "sine=f=294:d=28.6",
            "-f", "lavfi", "-i", "sine=f=98:d=28.6",
            "-f", "lavfi", "-i", "sine=f=1180:d=0.06",
            "-filter_complex",
            "[0]volume=0.24,tremolo=f=0.12:d=0.55[a0];"
            "[1]volume=0.20,tremolo=f=0.11:d=0.55[a1];"
            "[2]volume=0.15,tremolo=f=0.11:d=0.55[a2];"
            "[3]volume=0.34,tremolo=f=0.10:d=0.45[a3];"
            "[4]asplit=5[c0][c1][c2][c3][c4];"
            "[c0]volume=1.40,afade=t=out:st=0.01:d=0.05,adelay=5500|5500[t0];"
            "[c1]volume=1.10,afade=t=out:st=0.01:d=0.05,adelay=8050|8050[t1];"
            "[c2]volume=1.10,afade=t=out:st=0.01:d=0.05,adelay=10650|10650[t2];"
            "[c3]volume=1.00,afade=t=out:st=0.01:d=0.05,adelay=15700|15700[t3];"
            "[c4]volume=0.90,afade=t=out:st=0.01:d=0.05,adelay=24000|24000[t4];"
            "[a0][a1][a2][a3][t0][t1][t2][t3][t4]amix=inputs=9:normalize=0,"
            "afade=t=in:st=0:d=2.4,afade=t=out:st=25.6:d=2.8,alimiter=limit=0.9[a]",
            "-map", "[a]", "-ar", "48000", "-ac", "2", path,
        ],
        check=True,
    )
    return path


def encode(audio: str) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-framerate", str(FPS), "-i", os.path.join(FRAME_DIR, "%05d.jpg"),
            "-i", audio,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-c:a", "aac", "-b:a", "128k", "-shortest",
            VIDEO_PATH,
        ],
        check=True,
    )


def main() -> None:
    if "--worker" in sys.argv:
        begin = int(sys.argv[sys.argv.index("--worker") + 1])
        end = int(sys.argv[sys.argv.index("--worker") + 2])
        init_assets()
        _render_range(begin, end)
        return
    init_assets()
    if "--poster" in sys.argv:
        frame_at(1.75).save(POSTER_PATH)
        print(f"poster: {POSTER_PATH}")
    if "--poster-only" in sys.argv:
        return
    if "--skip-frames" not in sys.argv:
        render_frames()
    audio = build_audio()
    encode(audio)
    print(f"video: {VIDEO_PATH}")


if __name__ == "__main__":
    main()
