import io
import math
import random
from dataclasses import dataclass

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from app.core.config import settings
from app.services.notifications.text import plural_uk

WIDTH, HEIGHT = 1200, 675
MAX_GIFTS = 6
GIFT_W, GIFT_H = 210, 150
GIFTS_X, GIFTS_Y = 480, 250

INK = (15, 23, 42)
WHITE = (248, 250, 252)
MUTED = (148, 163, 184)
GOLD = (250, 204, 21)
PALE_GOLD = (253, 230, 138)
TONES = {
    "deep": ((220, 38, 38), (153, 27, 27)),
    "mid": ((234, 88, 12), (154, 52, 18)),
    "light": ((202, 138, 4), (133, 77, 14)),
}
BAUBLES = [
    (160, 300, (248, 113, 113)),
    (255, 290, (96, 165, 250)),
    (130, 420, (250, 204, 21)),
    (230, 400, (192, 132, 252)),
    (305, 440, (52, 211, 153)),
    (95, 540, (96, 165, 250)),
    (190, 520, (248, 113, 113)),
    (285, 545, (250, 204, 21)),
    (345, 560, (244, 114, 182)),
]


@dataclass(frozen=True)
class CardGift:
    name: str
    count: int


def gift_tone(count: int) -> str:
    if count >= 4:
        return "deep"
    if count >= 2:
        return "mid"
    return "light"


def _font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(settings.FESTIVE_CARD_FONT, size)


def _fit(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, width: int) -> str:
    if draw.textlength(text, font=font) <= width:
        return text
    while text and draw.textlength(text + "…", font=font) > width:
        text = text[:-1]
    return text.rstrip() + "…"


def _background() -> Image.Image:
    image = Image.new("RGBA", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(image)
    top, bottom = (11, 16, 38), (30, 27, 75)
    for y in range(HEIGHT):
        t = y / (HEIGHT - 1)
        draw.line(
            [(0, y), (WIDTH, y)],
            fill=tuple(round(a + (b - a) * t) for a, b in zip(top, bottom, strict=True)),
        )

    glow = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    aurora = ImageDraw.Draw(glow)
    aurora.ellipse((520, -220, 1320, 220), fill=(34, 211, 238, 80))
    aurora.ellipse((-220, -180, 520, 220), fill=(167, 139, 250, 90))
    aurora.ellipse((760, 380, 1460, 900), fill=(52, 211, 153, 45))
    aurora.ellipse((140, 60, 280, 200), fill=(*GOLD, 120))
    return Image.alpha_composite(image, glow.filter(ImageFilter.GaussianBlur(80)))


def _snow(draw: ImageDraw.ImageDraw, rng: random.Random) -> None:
    for _ in range(150):
        x, y = rng.uniform(0, WIDTH), rng.uniform(0, HEIGHT - 60)
        r = rng.choice([1, 1.5, 2, 2.5, 3])
        draw.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, rng.randint(80, 230)))
    draw.ellipse((-200, 600, 1400, 900), fill=(224, 242, 254, 255))
    draw.ellipse((-100, 585, 520, 720), fill=(241, 245, 249, 255))


def _star(cx: float, cy: float, outer: float, inner: float) -> list[tuple[float, float]]:
    points = []
    for i in range(10):
        radius = outer if i % 2 == 0 else inner
        angle = -math.pi / 2 + i * math.pi / 5
        points.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    return points


def _tree(draw: ImageDraw.ImageDraw) -> None:
    cx = 220
    draw.rectangle((cx - 22, 575, cx + 22, 625), fill=(120, 53, 15))
    tiers = [(150, 330, 150), (240, 460, 178), (340, 590, 205)]
    for top, base, half in tiers:
        draw.polygon([(cx, top), (cx - half, base), (cx + half, base)], fill=(21, 128, 61))
        draw.polygon([(cx, top), (cx - half, base), (cx - half * 0.25, base)], fill=(22, 101, 52))
        draw.line(
            [(cx - half * 0.82, base - 14), (cx + half * 0.82, base - 30)],
            fill=(*PALE_GOLD, 220),
            width=4,
        )
    for x, y, colour in BAUBLES:
        draw.ellipse((x - 11, y - 11, x + 11, y + 11), fill=colour)
        draw.ellipse((x - 6, y - 7, x - 1, y - 2), fill=(255, 255, 255, 200))
    draw.polygon(_star(cx, 140, 36, 15), fill=GOLD)


def _gift(draw: ImageDraw.ImageDraw, x: int, y: int, gift: CardGift) -> None:
    main, dark = TONES[gift_tone(gift.count)]
    draw.rounded_rectangle(
        (x + 6, y + 40, x + GIFT_W + 6, y + GIFT_H + 8), 12, fill=(2, 6, 23, 110)
    )
    draw.rounded_rectangle((x, y + 32, x + GIFT_W, y + GIFT_H), 12, fill=main)
    draw.rounded_rectangle((x - 8, y + 12, x + GIFT_W + 8, y + 42), 8, fill=dark)
    ribbon = x + GIFT_W // 2
    draw.rectangle((ribbon - 10, y + 12, ribbon + 10, y + GIFT_H), fill=GOLD)
    draw.ellipse((ribbon - 34, y - 8, ribbon - 2, y + 16), outline=GOLD, width=6)
    draw.ellipse((ribbon + 2, y - 8, ribbon + 34, y + 16), outline=GOLD, width=6)

    draw.rounded_rectangle((x + 14, y + 56, x + GIFT_W - 14, y + GIFT_H - 12), 10, fill=WHITE)
    name_font, count_font = _font(22), _font(19)
    name = _fit(draw, gift.name, name_font, GIFT_W - 44)
    count = f"{gift.count} {plural_uk(gift.count, ('порушення', 'порушення', 'порушень'))}"
    draw.text((ribbon, y + 80), name, font=name_font, fill=INK, anchor="mm")
    draw.text((ribbon, y + 112), count, font=count_font, fill=dark, anchor="mm")


def render_card(gifts: list[CardGift], period: str, greeting: str) -> bytes:
    image = _background()
    draw = ImageDraw.Draw(image, "RGBA")
    _snow(draw, random.Random(2027))
    _tree(draw)

    title_font = _font(40)
    title = _fit(draw, "Порушення РРЦ за тиждень", title_font, WIDTH - GIFTS_X - 30)
    draw.text((GIFTS_X, 54), title, font=title_font, fill=WHITE)
    draw.text((GIFTS_X, 116), period, font=_font(26), fill=MUTED)
    draw.text((GIFTS_X, 158), greeting, font=_font(30), fill=PALE_GOLD)

    shown = gifts[:MAX_GIFTS]
    for i, gift in enumerate(shown):
        col, row = i % 3, i // 3
        _gift(draw, GIFTS_X + col * (GIFT_W + 25), GIFTS_Y + row * (GIFT_H + 30), gift)
    if len(gifts) > len(shown):
        rest = len(gifts) - len(shown)
        more = f"і ще {rest} {plural_uk(rest, ('партнер', 'партнери', 'партнерів'))}"
        draw.text((WIDTH - 40, 628), more, font=_font(22), fill=INK, anchor="rm")
    if not gifts:
        draw.text(
            (GIFTS_X, GIFTS_Y + 60),
            "Жодних порушень —\nДід Мороз задоволений!",
            font=_font(40),
            fill=WHITE,
            spacing=14,
        )
    draw.text((40, 640), "PricePulse", font=_font(22), fill=(71, 85, 105), anchor="lm")

    out = io.BytesIO()
    image.convert("RGB").save(out, format="PNG", optimize=True)
    return out.getvalue()
